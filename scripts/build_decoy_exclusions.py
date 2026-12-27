"""List the made-up conjugations that are real Japanese after all.

A form is excluded when it is a JMdict word, a standard inflection of one, or part of a JMdict example sentence.

Run after changing the verb or adjective data or decoy_rules.py. Needs the pinned JMdict archive.
"""

from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from decoy_rules import apply_pattern, cut_length, decoy_key, decoy_patterns, form_endings
from scripts.fetch_external_sources import SOURCES_DIR, read_manifest, verify_source

DATA = ROOT / "data"
OUTPUT = DATA / "decoy_exclusions.json"
INPUTS = (ROOT / "decoy_rules.py", DATA / "grammar_rules.json", DATA / "verbs_jlpt.json", DATA / "adjectives_jlpt.json")


def input_digest():
    digest = hashlib.sha256()
    for path in INPUTS:
        digest.update(hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).digest())
    return digest.hexdigest()


def read_rows():
    return {kind: json.loads((DATA / name).read_text(encoding="utf-8"))
            for kind, name in (("verb", "verbs_jlpt.json"), ("adjective", "adjectives_jlpt.json"))}


def example_sentences(words):
    return {sentence["text"] for word in words for sense in word["sense"] for example in sense["examples"]
            for sentence in example["sentences"] if sentence["lang"] == "jpn"}


def is_kanji(character):
    return "\u4e00" <= character <= "\u9fff"


def attested(decoys, sentences):
    """The decoys that occur in the sentences, even across a word boundary."""
    lengths = sorted(set(map(len, decoys)))
    found = set()
    for sentence in sentences:
        for start, character in enumerate(sentence):
            # 証明書って does not contain 書って.
            if start and is_kanji(character) and is_kanji(sentence[start - 1]):
                continue
            found.update(text for length in lengths if (text := sentence[start:start + length]) in decoys)
    return found


def own_decoys(rows, patterns):
    """(row, form, decoy) for every verb and adjective, before any exclusion."""
    for kind, entries in rows.items():
        for row in entries:
            forms = patterns[kind][decoy_key(kind, row)]
            for form, text in row["forms"].items():
                for pattern in forms.get(form, []) if text else []:
                    yield row, form, apply_pattern(row["forms"]["dictionary"], pattern)


class RealForms:
    """Whether a text is a dictionary word or a standard inflection of one."""

    def __init__(self, rows, words):
        verbs, adjectives = form_endings(rows["verb"], "verb"), form_endings(rows["adjective"], "adjective")
        self.adjective_endings = {"い", *adjectives["adj-i"].values()}
        self.words = set()
        self.forms = set()
        for word in words:
            texts = [entry["text"] for entry in word["kanji"] + word["kana"]]
            self.words.update(texts)
            classes = {tag for sense in word["sense"] for tag in sense["partOfSpeech"]}
            for text in texts:
                for tag in classes:
                    if tag in verbs:
                        self._verb(text, tag, verbs)
                    elif tag in ("adj-i", "adj-ix"):
                        self._adjective(text, tag, adjectives)

    def _verb(self, text, tag, verbs, derived=True):
        stem = text[:-cut_length("verb", tag)]
        forms = {form: stem + ending for form, ending in verbs[tag].items()}
        self.forms.update(forms.values())
        if tag == "vk":  # The data writes きます, but 来ます is just as right.
            self.forms.update(stem + "来" + ending[1:] for ending in verbs[tag].values())
        if "nai_form" in forms:  # 行けない is also listed as an adjective: 行けないで, 行けなければ.
            self.forms.add(forms["nai_form"] + "で")
            self.forms.update(forms["nai_form"][:-1] + ending for ending in self.adjective_endings)
        if "polite_nonpast" in forms:
            stem = forms["polite_nonpast"].removesuffix("ます")
            self.forms.add(stem)
            self.forms.update(stem + "た" + ending for ending in self.adjective_endings)
        for form in ("potential", "passive", "causative") if derived else ():
            if form in forms:
                self._verb(forms[form], "v1", verbs, derived=False)
        if derived and "causative" in forms:
            self._verb(forms["causative"][:-2] + "す", "v5s", verbs, derived=False)

    def _adjective(self, text, tag, adjectives):
        stem = text[:-cut_length("adjective", tag)]
        self.forms.update(stem + ending for ending in adjectives[tag].values())
        self.forms.add(text + "です")

    def __contains__(self, text):
        # 話し合いで and 匂いだ are nouns with the copula. 高いで is not.
        noun = text[-1] in "でだ" and text[:-1] in self.words and text[:-1] + "です" not in self.forms
        return noun or text in self.words or text in self.forms


def build():
    rows = read_rows()
    source = read_manifest()["jmdict_examples_eng"]
    path = SOURCES_DIR / source["filename"]
    verify_source(path, source)
    with zipfile.ZipFile(path) as archive, archive.open(archive.namelist()[0]) as file:
        words = json.load(file)["words"]
    real = RealForms(rows, words)
    for entries in rows.values():
        for row in entries:
            real.forms.update(filter(None, row["forms"].values()))
            real.forms.update(filter(None, row["kana_forms"].values()) if "kana_forms" in row else ())
    decoys = list(own_decoys(rows, decoy_patterns(rows)))
    seen = attested({decoy for _, _, decoy in decoys}, example_sentences(words))
    excluded = defaultdict(set)
    for row, _, decoy in decoys:
        if decoy in real or decoy in seen:
            excluded[row["id"]].add(decoy)
    return {"input": input_digest(), "excluded": {key: sorted(texts) for key, texts in sorted(excluded.items())}}


if __name__ == "__main__":
    result = build()
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{OUTPUT.name}: {sum(map(len, result['excluded'].values()))} real forms of {len(result['excluded'])} words")
