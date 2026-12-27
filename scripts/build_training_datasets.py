"""Materialize the training pools from pinned dictionaries and annotated corpora."""

import csv
import hashlib
import json
from pathlib import Path
import re
from shutil import copyfileobj
import sqlite3
from tempfile import TemporaryDirectory
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict

from build_from_external_dbs import (
    SOURCES_DIR, load_jawiktionary, load_wnja, resolve_meaning_ja, to_hiragana,
)
from fetch_external_sources import read_manifest, verify_source


SOURCE_PATH = Path(SOURCES_DIR)
DATA_PATH = SOURCE_PATH.parent
UNRATED = "ungraded"
WALLER = "waller-jlpt"
CONJUGATIONS = "japanese-language-data"
NINJAL_PAIRS = "ninjal-basic-verbs-2026.02"
NINJAL_PARTICLES = "ninjal-case-particles-2026.04"
WIKT_COUNTERS = "wiktionary-counters-68894268"
TOMOSHI = "tomoshi-open-2026-11-16"
# The site replaces this download in place, so an older snapshot cannot be fetched again.
ROLLING_SOURCE = "jawiktionary"
# JMdict part-of-speech tags for words that take the copula directly.
NOMINAL = {"n", "n-suf", "n-t", "num", "pn"}
# JMdict usage tags for senses that should not introduce a word to a learner.
MARKED_REGISTER = {"col", "derog", "euph", "id", "joc", "m-sl", "net-sl", "sens", "sl", "X"}
CASES = {
    "ga_case": ("が", "ガ格"), "wo_case": ("を", "ヲ格"), "o_case": ("を", "ヲ格"),
    "ni_case": ("に", "ニ格"), "de_case": ("で", "デ格"), "e_case": ("へ", "ヘ格"),
    "to_case": ("と", "ト格"), "kara_case": ("から", "カラ格"), "made_case": ("まで", "マデ格"),
}
# Topics and other phrases that the corpus marks as standing for a case.
CASE_EQUIVALENTS = {"ga_case_equivalent": "が", "ヲ格相当": "を"}
CJK = re.compile(r"[\u4e00-\u9fff]")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path, obj):
    new = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    if not path.exists() or path.read_text(encoding="utf-8") != new:
        temporary = path.with_suffix(".part")
        temporary.write_text(new, encoding="utf-8", newline="\n")
        temporary.replace(path)


def load_levels(paths):
    levels, rows = {}, {}
    for level in ("N5", "N4", "N3", "N2", "N1"):
        with paths[f"waller_{level.lower()}"].open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                entry_id = row["jmdict_seq"]
                if entry_id:
                    levels.setdefault(entry_id, level)
                    rows.setdefault(entry_id, row)
    return levels, rows


def load_jmdict(path):
    with zipfile.ZipFile(path) as archive, archive.open(archive.namelist()[0]) as file:
        return {word["id"]: word for word in json.load(file)["words"]}


def english_key(glosses):
    return tuple(gloss["text"] for gloss in glosses if gloss["lang"] == "eng")


def load_tomoshi(path, vocabulary_ids):
    import zstandard

    with TemporaryDirectory() as temporary:
        database = Path(temporary) / "tomoshi.db"
        with zstandard.open(path, "rb") as archive, database.open("wb") as stream:
            copyfileobj(archive, stream)
        conn = sqlite3.connect(database)
        try:
            candidates = conn.execute("""
                SELECT p.entry_id, p.counterpart_entry_id, p.source
                FROM verb_pairs p JOIN verb_pairs q ON
                    q.entry_id = p.counterpart_entry_id AND q.counterpart_entry_id = p.entry_id
                WHERE p.role = 'vt' AND q.role = 'vi' AND p.source IN ('author', 'authority')
                    AND q.source IN ('author', 'authority')
                ORDER BY p.entry_id, p.counterpart_entry_id
            """).fetchall()
            pairs = []
            for transitive, intransitive, origin in candidates:
                note_row = conn.execute("SELECT data FROM verb_pairs_note WHERE entry_id = ?",
                                        (transitive,)).fetchone()
                if not note_row:
                    continue
                spellings = {(note.get("vt_display"), note.get("vi_display"))
                             for note in json.loads(note_row[0])
                             if note.get("counterpart_entry_id") == intransitive}
                if len(spellings) == 1:
                    vt, vi = next(iter(spellings))
                    if vt and vi:
                        pairs.append((transitive, intransitive, origin, vt, vi))
            pair_ids = {entry for t, i, _, _, _ in pairs for entry in (t, i)}
            ids = sorted(vocabulary_ids | pair_ids)
            glosses = {}
            for offset in range(0, len(ids), 500):
                batch = ids[offset:offset + 500]
                placeholders = ",".join("?" for _ in batch)
                for entry_id, data in conn.execute(f"SELECT id, data FROM entries WHERE id IN ({placeholders})", batch):
                    senses = defaultdict(set)
                    for sense in json.loads(data)["senses"]:
                        senses[english_key(sense["glosses"])].update(
                            gloss["text"] for gloss in sense["glosses"]
                            if gloss["lang"] == "zho" and CJK.search(gloss["text"])
                        )
                    glosses[entry_id] = {key: next(iter(values)) for key, values in senses.items()
                                         if key and len(values) == 1}
        finally:
            conn.close()
    return glosses, pairs


def modern_senses(word, spelling, reading):
    for sense in word["sense"]:
        if set(sense["misc"]) & {"arch", "obs", "obsc", "rare", "vulg"}:
            continue
        kanji, kana = sense["appliesToKanji"], sense["appliesToKana"]
        if "*" in kanji or spelling in kanji:
            if "*" in kana or reading in kana:
                yield sense


def neutral_senses(senses):
    """Prefer senses without a slang, euphemistic or similar usage tag, in dictionary order."""
    return [s for s in senses if not set(s["misc"]) & MARKED_REGISTER] or senses


def english(senses):
    terms = dict.fromkeys(
        gloss["text"] for sense in senses for gloss in sense["gloss"]
        if gloss["lang"] == "eng" and not CJK.search(gloss["text"])
    )
    return ", ".join(list(terms)[:4])


class LexicalResources:
    """Japanese definitions and Chinese glosses from the pinned databases."""

    def __init__(self, chinese, verb_definitions, rolling, published):
        self.chinese = chinese
        self.verb_definitions = verb_definitions
        self.wordnet = load_wnja()
        self.wiktionary = self.definitions = None
        if rolling:
            self.wiktionary = load_jawiktionary()
            return
        # Without the rolling snapshot, keep what the published data already took from it.
        self.definitions = {}
        for row in published:
            if row.get("meaning_ja") and row.get("ja_source") == "jawiktionary":
                self.definitions[row["jmdict_id"], row.get("lemma", row["kanji"])] = row["meaning_ja"]

    def japanese(self, row, poses):
        spelling, reading = row.get("lemma", row["kanji"]), row["reading"]
        if "verb" in poses and (found := self.verb_definitions.get((spelling, to_hiragana(reading)))):
            return found
        empty = {}, {}, {}
        if self.wiktionary is None:
            published = self.definitions.get((row["jmdict_id"], spelling), "")
            if published and not names_another_word(published, spelling):
                return published, "jawiktionary", None
        meaning, source = resolve_meaning_ja(
            [spelling] if CJK.search(spelling) else [], [reading], not CJK.search(spelling),
            poses, *(self.wiktionary or empty), *self.wordnet
        )
        return ("", "", None) if names_another_word(meaning, spelling) else (meaning, source, None)


def names_another_word(meaning, spelling):
    """Kana pages of Wiktionary cover several words and open each part with "(spelling)"."""
    heading = re.match(r"[（(]([^）)]+)[）)][；。]", meaning)
    return bool(heading) and CJK.search(heading[1]) is not None and spelling not in re.split("[、,・]", heading[1])


def glosses_for(row, senses, word, poses, resources):
    senses = neutral_senses(senses)
    row["meaning_en"] = english(senses)
    matched = resources.chinese.get(word["id"], {})
    translations_zh = list(dict.fromkeys(matched[key] for sense in senses
                                         if (key := english_key(sense["gloss"])) in matched))
    if translations_zh:
        row["meaning_zh"] = "；".join(translations_zh[:2])
        row["zh_source"] = TOMOSHI
    meaning, source, reference = resources.japanese(row, poses)
    if meaning:
        row.update(meaning_ja=meaning, ja_source=source)
        if reference:
            row["ja_source_ref"] = reference
    return bool(row["meaning_en"])


def inflecting_vocabulary(conjugations, dictionary, levels, resources):
    results = {"verbs_jlpt.json": [], "adjectives_jlpt.json": []}
    for entry in conjugations["entries"]:
        entry_id, pos = entry["id"], entry["class"]
        word = dictionary.get(entry_id)
        if not word:
            continue
        spelling, reading = entry["dictionary_form"], entry["reading"]
        senses = [s for s in modern_senses(word, spelling, reading) if pos in s["partOfSpeech"]]
        if not senses:
            continue
        is_adjective = pos.startswith("adj-")
        name = "adjectives_jlpt.json" if is_adjective else "verbs_jlpt.json"
        level = levels.get(entry_id, UNRATED)
        forms = entry["display_forms"]
        row = {
            "id": entry_id, "jmdict_id": entry_id, "level": level, "class": pos,
            "kanji": forms["dictionary"], "reading": reading,
            "forms": forms, "kana_forms": entry["forms"], "training_source": CONJUGATIONS,
        }
        if level != UNRATED:
            row["level_source"] = WALLER
        if pos == "adj-na":
            row["lemma"] = spelling
        if glosses_for(row, senses, word,
                       ["adj", "noun"] if is_adjective else ["verb"], resources):
            results[name].append(row)
    return results


def noun_references(dictionary, waller):
    # Use the whole tagged study list plus the dictionary's published common-word set.
    for entry_id, word in dictionary.items():
        if not any(NOMINAL & set(sense["partOfSpeech"]) for sense in word["sense"]):
            continue
        reference = waller.get(entry_id)
        if reference:
            yield entry_id, reference["kanji"] or reference["kana"], reference["kana"]
            continue
        spellings = [form["text"] for form in word["kanji"] if form.get("common")]
        for kana in word["kana"]:
            if not kana.get("common"):
                continue
            allowed = kana["appliesToKanji"]
            spelling = next((form for form in spellings if "*" in allowed or form in allowed), kana["text"])
            yield entry_id, spelling, kana["text"]
            break


def copula_nouns(dictionary, levels, references, resources):
    for entry_id, spelling, reading in references:
        word = dictionary[entry_id]
        if not re.fullmatch(r"[\u3005\u3040-\u30ff\u3400-\u9fff]+", spelling):
            continue
        if not any(k["text"] == reading for k in word["kana"]):
            continue
        if spelling != reading and not any(k["text"] == spelling for k in word["kanji"]):
            continue
        senses = list(modern_senses(word, spelling, reading))
        # JMdict lists the main sense first. A word that is mainly an adverb or adjective is not a noun drill.
        if not senses or not NOMINAL & set(senses[0]["partOfSpeech"]):
            continue
        senses = [s for s in senses if NOMINAL & set(s["partOfSpeech"])]
        row = {
            "id": "noun_" + entry_id, "jmdict_id": entry_id, "kanji": spelling, "reading": reading,
            "class": "noun", "level": levels.get(entry_id, UNRATED), "training_source": "jmdict-noun",
        }
        if entry_id in levels:
            row["level_source"] = WALLER
        if glosses_for(row, senses, word, ["noun"], resources):
            yield row


def load_ninjal(path):
    # Member names are Shift-JIS without the UTF-8 flag.
    with zipfile.ZipFile(path, metadata_encoding="cp932") as archive:
        return {Path(member).stem: ET.fromstring(archive.read(member))
                for member in sorted(archive.namelist()) if member.endswith(".xml")}


def clean_xml_text(text):
    text = re.sub(r"〔[^〕]+〕|〓|</?readonly>", "", text or "")
    return " ".join(text.split())


def annotations(root):
    for sense in root.findall("sense") + root.findall("sense/subsense"):
        for example in sense.findall("example_section"):
            for item in example.findall("pattern_annotation/value"):
                example_text = item.findtext("example") or ""
                if not example_text or "\n" in example_text or "____" in example_text:
                    continue
                yield sense, example_text, item


def spans_for(example, annotation):
    for node in annotation.findall("annotation/*"):
        if node.tag not in CASES or node.get("argument") != "True":
            continue
        text = node.findtext("text") or ""
        particle, case = CASES[node.tag]
        if not text.endswith(particle) or len(text) <= len(particle):
            continue
        try:
            start = int(node.findtext("textRange/start", ""))
            end = int(node.findtext("textRange/end", ""))
        except ValueError:
            continue
        if start < 0 or example[start:end].replace(" ", "") != text.replace(" ", ""):
            continue
        yield start, end, text, particle, case, (node.findtext("thematicRole") or "").strip()


def fingerprint(*parts):
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()[:20]


def source_levels(verbs, levels):
    result = {}
    for row in verbs:
        key = row["kanji"], to_hiragana(row["reading"])
        result.setdefault(key, levels.get(row["jmdict_id"], UNRATED))
    return result


def case_frames(root):
    """Every case particle the corpus records with this verb, and the particles sharing a semantic role."""
    attested, by_role = set(), defaultdict(set)
    particles = {case: particle for particle, case in CASES.values()}
    for sense in root.findall("sense") + root.findall("sense/subsense"):
        for pattern in sense.findall("sentence_pattern"):
            for part in (pattern.text or "").split(";"):
                case, _, role = part.strip().partition("=")
                if case in particles:
                    attested.add(particles[case])
                    by_role[role.strip()].add(particles[case])
        for node in sense.iterfind("example_section/pattern_annotation/value/annotation/*"):
            if node.tag in CASES:
                attested.add(CASES[node.tag][0])
                by_role[(node.findtext("thematicRole") or "").strip()].add(CASES[node.tag][0])
    by_role.pop("", None)
    return attested, by_role


def voice_stems(verbs):
    """Potential and passive stems, whose object may be marked with either が or を."""
    stems = defaultdict(set)
    for row in verbs:
        for form in ("potential", "passive"):
            if stem := row["forms"].get(form, "")[:-1]:
                stems[row["kanji"], to_hiragana(row["reading"])].add(stem)
    return stems


SUBJECT_OBJECT = {"が", "を"}
DESIRE = re.compile(r"た(?:い|く|か|そう|が)")


def filled_cases(annotation):
    """Whether the sentence already states the verb's subject and object."""
    tags = {node.tag for node in annotation.findall("annotation/*")}
    return ({CASES[tag][0] for tag in tags & CASES.keys()}
            | {CASE_EQUIVALENTS[tag] for tag in tags & CASE_EQUIVALENTS.keys()}) & SUBJECT_OBJECT


def particle_options(particle, role, predicate, frames, filled, stems):
    """Particles that cannot also fill the blank, judged from the corpus records for the same verb."""
    attested, by_role = frames
    options = set(particle for particle, _ in CASES.values()) - {particle}
    options -= by_role.get(role, set())
    # Location, means, source and similar phrases are optional, so another recorded one may fit as well.
    options -= attested - SUBJECT_OBJECT
    # An unstated subject or object could be read into the blank.
    options -= ((attested & SUBJECT_OBJECT) | {"が"}) - filled
    if particle not in SUBJECT_OBJECT:
        options.discard("で")
    elif DESIRE.search(predicate) or any(stem in predicate for stem in stems):
        options -= SUBJECT_OBJECT
    # These substitutions often express the same relation in a bare sentence.
    for group in ({"に", "へ"}, {"と", "に"}, {"に", "まで"}, {"へ", "まで"}):
        if particle in group:
            options -= group
    return options


def particle_exercises(roots, graded, verb_stems):
    examples = {}
    for entry, root in roots.items():
        frames = case_frames(root)
        reading = to_hiragana(root.findtext("reading") or "")
        levels = {graded.get((word, reading), UNRATED) for word in (root.findtext("verb_element") or "").split("・")}
        level = min(levels - {UNRATED}, default=UNRATED, key=lambda value: -int(value[1]))
        stems = {stem for form in ninjal_forms(root) for stem in verb_stems.get(form, ())}
        for sense, example, annotation in annotations(root):
            if len(example) > 90 or not example.endswith(("。", "！", "？")):
                continue
            for start, end, _, particle, case, role in spans_for(example, annotation):
                sentence = example[:end - len(particle)] + "____" + example[end:]
                entry_key = sentence, particle
                if entry_key in examples:
                    continue
                predicate = clean_xml_text(annotation.findtext("annotation/verb_element/text")
                                           or root.findtext("verb_element"))
                options = particle_options(particle, role, predicate, frames, filled_cases(annotation), stems)
                examples[entry_key] = {
                    "id": "p_ninjal_" + fingerprint(sentence, particle), "level": level,
                    "training_source": NINJAL_PARTICLES, "sentence": sentence,
                    "level_source": WALLER if level != UNRATED else "",
                    "target_particle": particle, "distractors": sorted(options),
                    "meaning_en": "", "meaning_zh": "",
                    "source_example": example,
                    "grammar_source": {
                        "source": NINJAL_PARTICLES, "entry": entry, "sense": sense.get("id"), "case": case,
                        "argument": example[start:end - len(particle)].strip(),
                        "predicate": predicate,
                        "thematic_role": role,
                        "sense_description": clean_xml_text(sense.findtext("value")),
                    },
                }
    # A blank that the corpus itself attests with different answers cannot be scored.
    ambiguous = defaultdict(set)
    for sentence, particle in examples:
        ambiguous[sentence].add(particle)
    return [row for (sentence, _), row in examples.items()
            if len(ambiguous[sentence]) == 1 and len(row["distractors"]) >= 2]


def ninjal_forms(root):
    reading = to_hiragana(root.findtext("reading") or "")
    spellings = (root.findtext("verb_element") or "").split("・")
    return {(spelling, reading) for spelling in spellings if spelling and reading}


def relation_symbols(root):
    return {part.strip() for part in clean_xml_text(root.findtext("related_verbs")).split("・")}


def participant_examples(root, particle, spelling):
    matches = defaultdict(list)
    for sense, example, annotation in annotations(root):
        if len(example) > 66 or not example.endswith("。"):
            continue
        notation = clean_xml_text(sense.findtext("notation") or sense.findtext("sense_notation"))
        if notation and spelling not in notation:
            continue
        for _, _, text, case_particle, _, _ in spans_for(example, annotation):
            if case_particle == particle:
                participant = text[:-len(particle)].strip()
                if participant:
                    matches[participant].append((example, sense.get("id")))
    return matches


DEFINITION = re.compile(r"(?:「[^」]+」)+(?:は|とは)、?(.+?)、?という意味(?:です|を表します)。")


def verb_definitions(roots):
    """The first NINJAL definition recorded for each spelling and reading."""
    found = {}
    for entry, root in roots.items():
        for sense in (leaf for group in root.findall("sense") for leaf in group.findall("subsense") or [group]):
            notation = clean_xml_text(sense.findtext("notation") or sense.findtext("sense_notation"))
            text = clean_xml_text(sense.findtext("value"))
            if not text or "〜" in text:
                continue
            match = DEFINITION.match(text)
            for spelling, reading in ninjal_forms(root):
                if not notation or spelling in notation.split("・"):
                    found.setdefault((spelling, reading), (
                        match[1] + "。" if match else text, NINJAL_PAIRS, {"entry": entry, "sense": sense.get("id")},
                    ))
    return found


def source_pairs(roots, case_roots, dictionary, verbs):
    references = defaultdict(list)
    for entry, root in roots.items():
        for spelling, _ in sorted(ninjal_forms(root)):
            references[spelling].append(entry)
    forms = {(row["kanji"], to_hiragana(row["reading"])): row for row in verbs}
    used = set()
    for t_entry, root in roots.items():
        if t_entry not in case_roots:
            continue
        for t_word in sorted(ninjal_forms(root)):
            tv = forms.get(t_word)
            if not tv or not any("vt" in s["partOfSpeech"] for s in
                                 modern_senses(dictionary[tv["jmdict_id"]], tv["kanji"], tv["reading"])):
                continue
            for related in sorted(relation_symbols(root)):
                for i_entry in references.get(related, ()):
                    if i_entry == t_entry or i_entry not in case_roots or t_word[0] not in relation_symbols(roots[i_entry]):
                        continue
                    for i_word in sorted(ninjal_forms(roots[i_entry])):
                        iv = forms.get(i_word)
                        if not iv or i_word[0] != related or (t_word, i_word) in used:
                            continue
                        if not any("vi" in s["partOfSpeech"] for s in
                                   modern_senses(dictionary[iv["jmdict_id"]], iv["kanji"], iv["reading"])):
                            continue
                        t_examples = participant_examples(case_roots[t_entry], "を", t_word[0])
                        i_examples = participant_examples(case_roots[i_entry], "が", i_word[0])
                        shared = set(t_examples) & set(i_examples)
                        if not shared:
                            continue
                        left, right = min(
                            ((t, i) for noun in shared for t in t_examples[noun] for i in i_examples[noun]),
                            key=lambda pair: (len(pair[0][0]) + len(pair[1][0]), pair),
                        )
                        used.add((t_word, i_word))
                        pair_id = "pair_ninjal_" + fingerprint(*t_word, *i_word)
                        level = max((tv["level"], iv["level"]),
                                    key=lambda value: 99 if value == UNRATED else 5 - int(value[1]))
                        row = {
                            "id": pair_id,
                            "level": level, "training_source": NINJAL_PAIRS,
                            "level_source": WALLER if level != UNRATED else "",
                            "meaning_en": tv["meaning_en"],
                            "meaning_zh": tv.get("meaning_zh", ""),
                            "pair_source": {"transitive": t_entry, "intransitive": i_entry},
                        }
                        for side, lexical, evidence, entry in (
                            ("transitive", tv, left, t_entry), ("intransitive", iv, right, i_entry),
                        ):
                            row[side] = {
                                **{key: lexical.get(key, "") for key in
                                   ("kanji", "reading", "meaning_en", "meaning_zh", "meaning_ja", "ja_source", "jmdict_id")},
                                "polite": lexical["forms"]["polite_nonpast"], "example_ja": evidence[0],
                                "example_source": {"entry": entry, "sense": evidence[1], "source": NINJAL_PARTICLES},
                            }
                            for key in ("ja_source_ref", "jmdict_sense", "zh_source"):
                                if key in lexical:
                                    row[side][key] = lexical[key]
                        yield row


def dictionary_pair_side(entry_id, spelling, role, dictionary, conjugations, resources):
    word = dictionary.get(entry_id)
    if not word:
        return None
    readings = sorted(word["kana"], key=lambda item: not item.get("common"))
    for kana in readings:
        reading = kana["text"]
        if spelling != reading and not any(item["text"] == spelling for item in word["kanji"]):
            continue
        if "*" not in kana["appliesToKanji"] and spelling not in kana["appliesToKanji"]:
            continue
        senses = [s for s in modern_senses(word, spelling, reading) if role in s["partOfSpeech"]]
        if not senses or not english(senses):
            continue
        row = {"kanji": spelling, "reading": reading, "jmdict_id": entry_id}
        glosses_for(row, senses, word, ["verb"], resources)
        forms = conjugations.get(entry_id, {}).get("display_forms", {})
        if forms.get("dictionary") == spelling and forms.get("polite_nonpast"):
            row["polite"] = forms["polite_nonpast"]
        return row
    return None


def tomoshi_pair_rows(candidates, existing, dictionary, conjugations, levels, resources):
    used = {(row["transitive"]["jmdict_id"], row["intransitive"]["jmdict_id"]) for row in existing}
    for transitive, intransitive, origin, vt, vi in candidates:
        if (transitive, intransitive) in used:
            continue
        tv = dictionary_pair_side(transitive, vt, "vt", dictionary, conjugations, resources)
        iv = dictionary_pair_side(intransitive, vi, "vi", dictionary, conjugations, resources)
        if not tv or not iv or tv["kanji"] == iv["kanji"]:
            continue
        pair_levels = [levels.get(entry, UNRATED) for entry in (transitive, intransitive)]
        level = UNRATED if UNRATED in pair_levels else min(pair_levels, key=lambda value: int(value[1]))
        used.add((transitive, intransitive))
        yield {
            "id": f"pair_{transitive}_{intransitive}", "transitive": tv, "intransitive": iv,
            "level": level, "level_source": WALLER if level != UNRATED else "", "training_source": TOMOSHI,
            "meaning_en": tv["meaning_en"], "meaning_zh": tv.get("meaning_zh", ""),
            "pair_source": {"transitive_id": transitive, "intransitive_id": intransitive, "upstream_category": origin},
        }


COUNTER_CATEGORIES = {
    "階": ("floors", "楼层", "階"), "時間": ("hours", "小时", "時間"), "時": ("time of day", "时刻", "時刻"),
    "月": ("months", "月份", "月"), "人": ("people", "人数", "人数"), "日": ("days", "天数", "日数"),
    "回": ("occurrences", "次数", "回数"), "年": ("years", "年份", "年"),
    "分": ("minutes", "分钟", "分"), "台": ("machines and vehicles", "机器或车辆", "機械・車両"),
    "冊": ("books", "书册", "冊数"), "羽": ("birds", "鸟类", "鳥"),
    "頭": ("large animals", "大型动物", "大型動物"), "匹": ("small animals", "小动物", "小動物"),
    "枚": ("flat objects", "薄片状物品", "薄く平らな物"), "本": ("long objects", "细长物品", "細長い物"),
    "個": ("individual objects", "物品个数", "物の個数"), "つ": ("general objects", "一般物品", "一般的な物"),
    "杯": ("cups or bowls", "杯碗中的液体", "飲み物の杯数"),
    "歳": ("age in years", "年龄", "年齢"),
}
COUNTER_CHANGES = {"ｐ": dict(zip("はひふへほわ", "ぱぴぷぺぽぱ")), "ｂ": dict(zip("はひふへほわ", "ばびぶべぼば")),
                   "ｇ": dict(zip("かきくけこ", "がぎぐげご"))}
# Published readings for cases where the more general table lists regular forms.
COUNTER_READING_OVERRIDES = {
    ("日", "date", 24): ("にじゅうよっか", "https://www.kyozai.jpf.go.jp/kyozai/material/BTS00008/ja/render.do"),
    ("歳", "count", 20): ("はたち", "https://www.bunka.go.jp/kokugo_nihongo/sisaku/joho/joho/kijun/naikaku/kanji/joyokanjisakuin/"),
}


def parse_counter_table(text):
    for table in re.findall(r'\{\| class="wikitable"(.*?)\|\}', text, flags=re.S):
        yield from parse_counter_columns(table)


def parse_counter_columns(table):
    heading, _, *records = (
        [line.split("|")[-1].strip() for line in block.splitlines() if line.startswith("|")]
        for block in table.split("|-")[1:]
    )
    for index, header in enumerate(heading[1:], 1):
        match = re.fullmatch(r"(.+)（([ぁ-ゖ]+)）", header)
        if not match and header != "つ":
            continue
        spelling, suffix = match.groups() if match else ("つ", "つ")
        if not re.fullmatch(r"[\u3005\u3040-\u30ff\u3400-\u9fff]+", spelling):
            continue
        use = "date" if spelling == "日" and index == 6 else "count"
        values = {}
        for cells in records:
            if len(cells) != len(heading):
                continue
            number = cells[0].strip("'")
            if not number.isdecimal() or int(number) == 0:
                continue
            number = int(number)
            if (spelling == "月" and number > 12) or (spelling == "時" and number > 24) or (use == "date" and number > 31):
                continue
            raw = cells[index].strip()
            if not raw or "/" in raw or "、" in raw:
                continue
            if spelling == "つ" and number == 10:
                target = "とお"
            elif (spelling == "人" and number < 3) or (spelling == "日" and "(" in raw) or (use == "date" and number == 1):
                found = re.match(r"'''([ぁ-ゖ]+)'''", raw)
                if not found:
                    continue
                target = found[1]
            else:
                found = re.fullmatch(r"([ぁ-ゖ]+)([ｐｂｇ]?)", raw.strip("'"))
                if not found:
                    continue
                prefix, marker = found.groups()
                initial = COUNTER_CHANGES[marker].get(suffix[0]) if marker else suffix[0]
                if not initial:
                    continue
                counter = initial + suffix[1:]
                target = prefix + counter
            values[number] = target
        yield spelling, use, values


def counter_base(readings):
    """The counter's own reading, without the sound changes that some numerals cause."""
    endings = defaultdict(int)
    for reading in readings:
        for size in range(1, len(reading)):
            endings[reading[-size:]] += 1
    return max(endings, key=lambda ending: (endings[ending], len(ending)))


def counter_exercises(text):
    tables = defaultdict(lambda: defaultdict(set))
    for spelling, use, values in parse_counter_table(text):
        for number, target in values.items():
            tables[spelling, use][number].add(target)
    for (spelling, use, number), (target, _) in COUNTER_READING_OVERRIDES.items():
        tables[spelling, use][number] = {target}
    # Omit items for which the tables give conflicting readings under the same usage.
    readings = {key: {number: next(iter(targets)) for number, targets in items.items() if len(targets) == 1}
                for key, items in tables.items()}
    bases = {key: unvoiced(counter_base(values.values())) for key, values in readings.items() if values}
    for (spelling, use), values in readings.items():
        labels = ("calendar dates", "日期", "日付") if use == "date" else COUNTER_CATEGORIES.get(spelling)
        if labels is None:
            labels = (f"counter 「{spelling}」", f"量词「{spelling}」", f"助数詞「{spelling}」")
        for number, target in values.items():
            numeral = "十" if spelling == "つ" and number == 10 else f"{number}{spelling}"
            # Every option is a published reading: another quantity with this counter,
            # or this quantity with another familiar counter.
            same_counter = list(dict.fromkeys(values[n] for n in sorted(values, key=lambda n: (abs(number - n), n))
                                              if values[n] != target))[:3]
            if len(same_counter) < 3:
                continue
            valid_here = {reading for (other, _), items in tables.items() if other == spelling
                          for reading in items.get(number, ())}
            same_number = sorted(
                {items[number] for key, items in readings.items()
                 if key[0] in COUNTER_CATEGORIES and key[0] != spelling and number in items
                 and bases[key] != bases[spelling, use]} - valid_here - {target} - set(same_counter),
                key=lambda reading: fingerprint(spelling, use, str(number), reading),
            )[:3]
            codepoints = "_".join(f"{ord(character):x}" for character in spelling)
            item_id = f"cnt_wikt_{codepoints}_{use}_{number}"
            row = {
                "id": item_id, "level": UNRATED,
                "training_source": WIKT_COUNTERS, "numeral": numeral, "target": target,
                "distractors": same_counter + same_number,
                "category": "counter", "counter_use": use, "category_labels": dict(zip(("en", "zh", "ja"), labels)),
                "meaning_en": "", "meaning_zh": "",
                "rule_en": f"Read the numeral with the counter for {labels[0]}.",
                "rule_zh": f"按表示{labels[1]}的量词读出数字。",
                "rule_ja": f"{labels[2]}を表す助数詞の読み方。",
            }
            if override := COUNTER_READING_OVERRIDES.get((spelling, use, number)):
                row["reading_source"] = override[1]
            yield row


def unvoiced(kana):
    """Ignore voicing so that さんがい and さんかい count as readings of the same counter."""
    return "".join(unicodedata.normalize("NFD", character)[0] for character in kana)


def open_sources():
    """Check every pinned file. Only the rolling snapshot may be absent."""
    paths = {}
    for key, source in read_manifest().items():
        path = SOURCE_PATH / source["filename"]
        if key == ROLLING_SOURCE and not path.exists():
            continue
        verify_source(path, source)
        paths[key] = path
    return paths, ROLLING_SOURCE in paths


def published_entries():
    for name in ("verbs_jlpt.json", "adjectives_jlpt.json", "nouns_copula.json", "verb_pairs.json"):
        if (DATA_PATH / name).exists():
            for row in read_json(DATA_PATH / name):
                yield from ([row["transitive"], row["intransitive"]] if "transitive" in row else [row])


def main():
    paths, rolling = open_sources()
    if not rolling:
        print("The Japanese Wiktionary snapshot is absent; keeping its published definitions.")
    report = {}
    levels, waller = load_levels(paths)
    dictionary = load_jmdict(paths["jmdict_examples_eng"])
    conjugations = read_json(paths["study_conjugations"])
    conjugations_by_id = {row["id"]: row for row in conjugations["entries"]}
    nouns = list(noun_references(dictionary, waller))
    chinese, paired_verbs = load_tomoshi(paths["tomoshi_open"], {item[0] for item in nouns} | set(conjugations_by_id))
    case_roots = load_ninjal(paths["ninjal_case_particles"])
    verb_roots = load_ninjal(paths["ninjal_basic_verbs"])
    resources = LexicalResources(chinese, verb_definitions(verb_roots), rolling, published_entries())
    active = inflecting_vocabulary(conjugations, dictionary, levels, resources)
    active["nouns_copula.json"] = list(copula_nouns(dictionary, levels, nouns, resources))
    verbs = active["verbs_jlpt.json"]
    ninjal_pairs = list(source_pairs(verb_roots, case_roots, dictionary, verbs))
    pairs = ninjal_pairs + list(tomoshi_pair_rows(paired_verbs, ninjal_pairs, dictionary, conjugations_by_id, levels, resources))
    for i, row in enumerate(pairs, 1):
        row["number"] = i
    active["verb_pairs.json"] = pairs
    active["noun_particles.json"] = particle_exercises(case_roots, source_levels(verbs, levels), voice_stems(verbs))
    active["noun_counters.json"] = list(counter_exercises(paths["wikt_counters"].read_text(encoding="utf-8")))
    for name, rows in active.items():
        if not rows:
            raise ValueError(f"No eligible training entries for {name}")
        if len({row["id"] for row in rows}) != len(rows):
            raise ValueError(f"Duplicate ID in generated training entries for {name}")
    for name, rows in active.items():
        report[name] = {"active": len(rows), "ungraded": sum(row["level"] == UNRATED for row in rows)}
        print(f"{name}: {report[name]}")
        save_json(DATA_PATH / name, rows)
    save_json(SOURCE_PATH / "TRAINING_POOL_REPORT.json", report)


if __name__ == "__main__":
    main()
