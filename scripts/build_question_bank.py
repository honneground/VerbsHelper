"""Generate the canonical question bank and optional Web shards."""

import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from constants import GRAMMAR_RULES
from collections import Counter
from decoy_rules import decoy_key, decoy_patterns
from question_rules import explain_adjective_rule, explain_verb_rule

DATA = ROOT / "data"
BANK_PATH = DATA / "question_bank.json"
MAX_SHARD_BYTES = 4 * 1024 * 1024
FILES = {
    "verb": "verbs_jlpt.json",
    "adjective": "adjectives_jlpt.json",
    "pair": "verb_pairs.json",
    "noun_copula": "nouns_copula.json",
    "noun_particle": "noun_particles.json",
    "noun_counter": "noun_counters.json",
}
LANGUAGES = ("en", "zh", "ja")
BEHAVIOR_KEYS = {
    "auto_speak_prompt": "autoSpeakPrompt",
    "show_furigana": "showFurigana",
    "force_blur_rule_before_answer": "forceBlurRuleBeforeAnswer",
    "show_rule_bulb_icon": "showRuleBulbIcon",
    "show_category_subtitle": "showCategorySubtitle",
    "default_options_count": "defaultOptionsCount",
}


def read_rows():
    return {kind: json.loads((DATA / name).read_text(encoding="utf-8"))
            for kind, name in FILES.items()}


def source_digest():
    digest = hashlib.sha256()
    files = [Path(__file__), ROOT / "question_rules.py", ROOT / "decoy_rules.py", ROOT / "constants.py",
             DATA / "grammar_rules.json", DATA / "decoy_exclusions.json"]
    files.extend(DATA / name for name in FILES.values())
    for path in files:
        digest.update(hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).digest())
    return digest.hexdigest()


def option_order(values, key):
    options = list(dict.fromkeys(value for value in values if value))
    return sorted(options, key=lambda value: hashlib.sha256(f"{key}\0{value}".encode("utf-8")).digest())


def gloss(row):
    return {f"meaning_{lang}": row.get(f"meaning_{lang}") or "" for lang in LANGUAGES}


def gloss_or_rule(row, *keys):
    return next((row[key] for key in keys if row.get(key)), "")


MAX_QUOTED_CHARS = 12


def quoted_phrase(text):
    """Japanese has no word spaces; keep only the tail of long phrases, which is nearest the particle."""
    text = "".join(text.split())
    return text if len(text) <= MAX_QUOTED_CHARS else "…" + text[-MAX_QUOTED_CHARS:]


def particle_hint(source):
    argument, predicate = quoted_phrase(source["argument"]), quoted_phrase(source["predicate"])
    role = source["thematic_role"].split("｜")[-1]
    label = role.split("（直接受身）")[0].split("（単動詞）")[0].split("（自動詞）")[0].split("（～て")[0]
    en, zh = GRAMMAR_RULES["particle_roles"][label]
    return (
        f"In the situation described by 「{predicate}」, 「{argument}」 refers to {en}.",
        f"在「{predicate}」描述的情境中，「{argument}」是{zh}。",
        f"「{argument}」は「{predicate}」に対して「{role}」を表します。",
    )


# Verb pairs share one large option pool; a fixed sample per question keeps the download small.
MAX_PAIR_OPTIONS = 24


PAIR_DIRECTIONS = (
    ("to_transitive", "intransitive", "transitive", ("Transitive Form", "他动词", "他動詞")),
    ("to_intransitive", "transitive", "intransitive", ("Intransitive Form", "自动词", "自動詞")),
)


def pair_explanation(row):
    vi, vt = row["intransitive"], row["transitive"]
    return tuple(
        template.format(vi=vi["kanji"], vi_reading=vi["reading"], vt=vt["kanji"], vt_reading=vt["reading"])
        for template in (
            "{vi} ({vi_reading}) is intransitive; {vt} ({vt_reading}) is transitive.",
            "自动词「{vi}」（{vi_reading}）对应他动词「{vt}」（{vt_reading}）。",
            "自動詞「{vi}」（{vi_reading}）と他動詞「{vt}」（{vt_reading}）が対応します。",
        )
    )


def copula_template():
    """Nouns take the same nine endings, so clients attach them instead of downloading every form."""
    labels, rules = GRAMMAR_RULES["noun_copula_forms"], GRAMMAR_RULES["copula_rules"]
    triple = lambda values: [values[lang] for lang in LANGUAGES]
    return {
        "classLabel": triple(GRAMMAR_RULES["class_names"]["noun"]),
        "decoys": "noun",
        "variants": {key: {"suffix": suffix, "label": triple(labels[key]), "rule": ["", "", ""],
                           "explanation": triple(rules[key])}
                     for key, suffix in GRAMMAR_RULES["copula_suffixes"].items()},
    }


def custom_forms():
    """The start and target forms of the custom mode, for each type of word.

    Forms with one meaning, such as 高くない and 静かではない, are one choice. A noun by itself is only a start.
    """
    choices = GRAMMAR_RULES["custom_forms"]
    return {kind: {"from": ([["noun"]] if kind == "noun_copula" else []) + forms, "to": forms}
            for kind, forms in choices.items()}


def form_labels():
    """Names of the forms, so the clients can show them without loading any questions."""
    rules = GRAMMAR_RULES
    names = {f"{kind}/{key}": label
             for kind, section in (("verb", "verb_forms"), ("adjective", "adj_forms"), ("noun_copula", "noun_copula_forms"))
             for key, label in rules[section].items()}
    names["noun_copula/noun"] = rules["class_names"]["noun"]
    return {key: [label[lang] for lang in LANGUAGES] for key, label in names.items()} | {
        f"pair/{direction}": list(label) for direction, _, _, label in PAIR_DIRECTIONS}


def start_rules():
    """The rules describe the change from the dictionary form, so other starts need a word of context."""
    rules = GRAMMAR_RULES["start_rules"]
    return {name: [rules[key][lang] for lang in LANGUAGES]
            for name, key in (("fromDictionary", "from_dictionary"), ("toDictionary", "to_dictionary"))}


class QuestionCompiler:
    def __init__(self):
        self.texts = []
        self.text_indexes = {}
        self.excluded = json.loads((DATA / "decoy_exclusions.json").read_text(encoding="utf-8"))["excluded"]

    def text(self, values=("", "", "")):
        if isinstance(values, dict):
            values = tuple(values[lang] for lang in LANGUAGES)
        index = self.text_indexes.get(values)
        if index is None:
            index = len(self.texts)
            self.text_indexes[values] = index
            self.texts.append(values)
        return index

    def class_label(self, key):
        labels = GRAMMAR_RULES["class_names"]
        return self.text(labels.get(key, dict.fromkeys(LANGUAGES, key)))

    def conjugation(self, kind, row):
        labels = GRAMMAR_RULES[{"verb": "verb_forms", "adjective": "adj_forms"}[kind]]
        forms = {key: answer for key, answer in row["forms"].items() if answer and answer.strip()}
        selected = forms.keys()
        if kind == "adjective":
            selected = [key for key in forms if key in labels] or selected
        if not selected:
            raise ValueError(f"Missing usable forms for {kind} {row['id']}")
        variants = {}
        for key in selected:
            answer = forms[key]
            if kind == "verb":
                explanation = tuple(explain_verb_rule(row["class"], key, lang=lang) for lang in LANGUAGES)
            elif key == "dictionary":
                explanation = ("", "", "")  # Adjectives return to it from any form; see start_rules.
            else:
                explanation = tuple(explain_adjective_rule(row["class"], key, lang=lang) for lang in LANGUAGES)
            variants[key] = {
                "answer": answer,
                "label": self.text(labels.get(key, dict.fromkeys(LANGUAGES, key))),
                "rule": self.text(explanation),
            }
        item = {
            "lemma": row["kanji"], "reading": row["kana_forms"]["dictionary"],
            "classLabel": self.class_label(row["class"]),
            "variants": variants,
            "options": option_order(forms.values(), f"{kind}/{row['id']}"),
            "decoys": decoy_key(kind, row),
            **gloss(row),
        }
        if row["id"] in self.excluded:
            item["realForms"] = self.excluded[row["id"]]
        return item

    def pair(self, row, pair_options, pair_answers):
        variants = {}
        explanation = self.text(pair_explanation(row))
        for direction, source, target, label in PAIR_DIRECTIONS:
            prompt = row[source]
            answer = row[target]
            valid = pair_answers.get((source, prompt["kanji"]), set())
            distractors = option_order(
                [option for option in pair_options[target] if option not in valid and option != prompt["kanji"]],
                f"pair/{row['id']}/{direction}",
            )[:MAX_PAIR_OPTIONS - 1]
            variants[direction] = {
                "lemma": prompt["kanji"], "reading": prompt["reading"],
                "classLabel": self.class_label(source), "answer": answer["kanji"],
                "targetReading": answer["reading"],
                **gloss(prompt),
                "label": self.text(label), "rule": self.text(), "explanation": explanation,
                "options": option_order([answer["kanji"], *distractors], f"pair/{row['id']}/{direction}"),
            }
        return {"variants": variants}

    def exercise(self, kind, row):
        if kind == "noun_particle":
            lemma = row["sentence"]
            class_key = "particle"
            answer = row["target_particle"]
            label = ("Particle in Source Sentence", "填入原句助词", "原文の助詞")
            rules = particle_hint(row["grammar_source"])
            reading = ("", "", "")
        else:
            lemma = row["numeral"]
            class_key = "counter"
            answer = row["target"]
            label = ("Counter Reading", "量词读音", "助数詞の読み")
            rules = (
                gloss_or_rule(row, "rule_en", "rule_zh"),
                gloss_or_rule(row, "rule_zh", "rule"),
                gloss_or_rule(row, "rule_ja", "rule_en"),
            )
            categories = GRAMMAR_RULES["counter_categories"]
            reading = row.get("category_labels") or categories.get(row["category"], dict.fromkeys(LANGUAGES, row["category"]))
        options = option_order([answer, *row["distractors"]], f"{kind}/{row['id']}")
        variant = {"answer": answer, "label": self.text(label), "rule": self.text(rules)}
        return {
            "lemma": lemma, "readingText": self.text(reading),
            "classLabel": self.class_label(class_key), "options": options,
            "variants": {class_key: variant},
            **gloss(row),
        }

    def compile(self, rows, digest):
        pair_options = {side: [row[side]["kanji"] for row in rows["pair"]]
                        for side in ("transitive", "intransitive")}
        pair_answers = {}
        for row in rows["pair"]:
            for source, target in (("transitive", "intransitive"), ("intransitive", "transitive")):
                pair_answers.setdefault((source, row[source]["kanji"]), set()).add(row[target]["kanji"])
        items = {}
        for kind, entries in rows.items():
            compiled = items[kind] = {}
            for row in entries:
                if kind == "pair":
                    content = self.pair(row, pair_options, pair_answers)
                elif kind in ("noun_particle", "noun_counter"):
                    content = self.exercise(kind, row)
                elif kind == "noun_copula":
                    content = {"lemma": row["kanji"], "reading": row["reading"], **gloss(row)}
                else:
                    content = self.conjugation(kind, row)
                compiled[row["id"]] = {"level": row.get("level") or "N5", **content}
        modes = {key: {"kind": mode["kind"], "forms": mode["forms"]}
                 for key, mode in GRAMMAR_RULES["modes"].items()}
        behaviors = {kind: {output: behavior[key] for key, output in BEHAVIOR_KEYS.items()}
                     for kind, behavior in GRAMMAR_RULES["question_behaviors"].items()}
        return {"version": 3, "sourceDigest": digest, "modes": modes, "behaviors": behaviors,
                "templates": {"noun_copula": copula_template()},
                "customForms": custom_forms(), "formLabels": form_labels(), "startRules": start_rules(),
                "decoys": decoy_patterns(rows),
                "texts": self.texts, "items": items,
                "order": {kind: list(entries) for kind, entries in items.items()}}


def ensure_question_bank():
    digest = source_digest()
    if BANK_PATH.exists():
        try:
            bank = json.loads(BANK_PATH.read_text(encoding="utf-8"))
            if bank.get("version") == 3 and bank.get("sourceDigest") == digest:
                return bank
        except (ValueError, AttributeError):
            pass

    bank = QuestionCompiler().compile(read_rows(), digest)
    write_bank_file(BANK_PATH, encode_bank(bank) + b"\n")
    return bank


def encode_bank(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def write_bank_file(path, payload):
    if path.exists() and path.read_bytes() == payload:
        return
    file = tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.stem + ".", suffix=".part", delete=False)
    temporary = Path(file.name)
    try:
        with file:
            file.write(payload)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def make_shard(rows, bank_texts):
    texts, text_ids = [], {}

    def remap_texts(prompt):
        result = dict(prompt)
        for key in ("classLabel", "readingText", "label", "rule", "explanation"):
            if key in result:
                old = result[key]
                if old not in text_ids:
                    text_ids[old] = len(texts)
                    texts.append(bank_texts[old])
                result[key] = text_ids[old]
        return result

    items = {}
    for item_id, row in rows.items():
        items[item_id] = remap_texts(row)
        if "variants" in row:
            items[item_id]["variants"] = {key: remap_texts(variant) for key, variant in row["variants"].items()}
    return {"items": items, "texts": texts, "order": list(items)}


def shard_payloads(rows, bank_texts):
    payload = encode_bank(make_shard(dict(rows), bank_texts))
    if len(payload) <= MAX_SHARD_BYTES:
        yield payload
        return
    if len(rows) < 2:
        raise ValueError(f"Question {rows[0][0]} exceeds the web shard limit")
    middle = len(rows) // 2
    yield from shard_payloads(rows[:middle], bank_texts)
    yield from shard_payloads(rows[middle:], bank_texts)


def write_web_bank(bank):
    output = ROOT / "web" / "public" / "question-bank"
    output.mkdir(parents=True, exist_ok=True)
    index = {key: bank[key] for key in (
        "version", "modes", "behaviors", "templates", "customForms", "formLabels", "startRules", "decoys")}
    index.update(files={}, counts={})
    for kind, rows in bank["items"].items():
        names = []
        for payload in shard_payloads(list(rows.items()), bank["texts"]):
            name = f"{kind}-{hashlib.sha256(payload).hexdigest()[:16]}.json"
            write_bank_file(output / name, payload)
            names.append(name)
        index["files"][kind] = names
        index["counts"][kind] = Counter(rows[item_id]["level"] for item_id in bank["order"][kind])
    write_bank_file(DATA / "question_bank_index.json", encode_bank(index) + b"\n")

    # Only remove previous generated revisions, leaving other public assets in place.
    for old in output.glob("*.json"):
        kind, separator, fingerprint = old.stem.rpartition("-")
        if (separator and kind in index["files"] and len(fingerprint) == 16
                and all(character in "0123456789abcdef" for character in fingerprint)
                and old.name not in index["files"][kind]):
            old.unlink(missing_ok=True)


if __name__ == "__main__":
    bank = ensure_question_bank()
    print(f"{BANK_PATH.name}: {sum(len(rows) for rows in bank['items'].values()):,} items")
    if "--web" in sys.argv:
        write_web_bank(bank)
