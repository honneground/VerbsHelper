"""Made-up conjugations, offered as answers only when the learner turns them on.

Every decoy comes from a rule that models a common mistake. The endings are read from the
conjugation tables, so no word is reviewed by hand. scripts/build_decoy_exclusions.py lists
the results that happen to be real Japanese.
"""

from collections import Counter, defaultdict

from constants import GRAMMAR_RULES

VERB_RULES = GRAMMAR_RULES["verb_rules"]
ONBIN_FORMS = VERB_RULES["onbin_forms"]
FORM_ROWS = VERB_RULES["godan_form_rows"]
# These classes differ only by variants that some speakers accept, so they never correct each other.
FAMILIES = {"v5aru": "v5r", "v5r-i": "v5r", "v5u-s": "v5u", "vs-i": "vs"}
# A form in each row of the kana table, to read the row's kana from.
ROW_SOURCES = {"a": "nai_form", "i": "polite_nonpast", "u": "dictionary", "o": "volitional"}
# Row changes that give older or regional Japanese: 書かば, 書かう, 書かる, 書くる.
ACCEPTED_ROWS = {"conditional_ba": "a", "volitional": "a", "potential": "au"}
# い-adjective forms and the な-adjective forms with the same meaning.
NA_FORMS = {forms[0]: forms[1] for forms in GRAMMAR_RULES["custom_forms"]["adjective"] if len(forms) == 2}


def family(verb_class):
    return FAMILIES.get(verb_class, verb_class)


def cut_length(kind, word_class):
    return 2 if word_class in ("vs-i", "vk", "adj-ix") else 1


def form_endings(rows, kind):
    """{class: {form: ending}}, where the ending replaces the last cut_length kana of the dictionary form."""
    seen = defaultdict(Counter)
    for row in rows:
        cut = cut_length(kind, row["class"])
        stem = row["forms"]["dictionary"][:-cut]
        for form, text in row["forms"].items():
            if text and text.startswith(stem):
                seen[row["class"], form][text[len(stem):]] += 1
    endings = defaultdict(dict)
    for (word_class, form), counts in seen.items():
        endings[word_class][form] = counts.most_common(1)[0][0]
    return dict(endings)


def _verb_decoys(verb_class, endings, form):
    own, ichidan = endings[verb_class], endings["v1"]
    godan = verb_class.startswith("v5")
    suru, kuru = verb_class == "vs-i", verb_class == "vk"
    head = {"vs-i": "す", "vk": "く"}.get(verb_class, "")
    rows = {row: own[source][0] for row, source in ROW_SOURCES.items() if source in own}
    if kuru:
        rows["u"] = head  # Not 来, which is read き or こ in 来ます and 来ない.

    if form == "dictionary":
        if godan or suru:
            yield 1 if godan else 2, own["polite_nonpast"][0] + "る"  # 書きる
        return
    # The endings of another class: 帰ない, 食べって, 書んで.
    others = ["v1", "v5r"]
    if form in ONBIN_FORMS and not (suru or kuru):
        others += [name for name in endings if name.startswith("v5") and name != "v5u-s"]
    for other in others:
        ending = endings[other].get(form)
        if not ending or family(other) == family(verb_class) or (kuru and other == "v1"):
            continue
        # 食べれる and 食べれ are common in speech.
        if verb_class in ("v1", "vk") and other == "v5r" and form in ("potential", "imperative"):
            continue
        yield (2 if head else 1), head + ending
    # The dictionary form kept whole: 書くない. 書くよう is a real phrase.
    if form != "volitional":
        yield (2 if head else 1), (head + "る" if head else own["dictionary"]) + ichidan[form]
    if godan and form in ONBIN_FORMS and "polite_nonpast" in own:
        yield 1, rows["i"] + ichidan[form]  # 書きて
    # The wrong row of the kana table: 書きない.
    row = FORM_ROWS.get(form)
    if godan and row and form != "imperative" and form in own:
        for other, kana in rows.items():
            if other != row and other not in ACCEPTED_ROWS.get(form, ""):
                yield 1, kana + own[form][1:]
    if kuru and form not in ("conditional_ba", "imperative"):
        for kana in rows.values():
            yield 2, kana + own[form][1:]


def _adjective_decoys(key, endings, form):
    regular, verb = endings["adj-i"], endings["v1"]
    if key.startswith("adj-na"):
        cut = 2 if key == "adj-na/i" else 1  # 嫌いだ also loses its い: 嫌くない
        i_form = next((i for i, na in NA_FORMS.items() if na == form), form)
        if form == "attributive":
            if key == "adj-na":
                yield 1, "い"
        elif i_form in regular:
            yield cut, regular[i_form]
        if key == "adj-na" and form in ("polite_nonpast", "polite_past"):
            yield 1, "い" + endings["adj-na"][form]
        if form not in ("ta_form", "te_form", "attributive"):
            yield 0, endings["adj-na"][form]  # 静かだです
        return
    yield 0, regular[form]  # 高いくない
    if key == "adj-ix":
        yield 1, regular[form]  # いくない
    if form in ("negative", "past_negative"):
        yield 0, verb[NA_FORMS[form]]  # 高いない. 〜ないではない is a real phrase.
    elif form in ("past", "te_form"):
        yield 0, endings["adj-na"][NA_FORMS.get(form, form)]  # 高いだった
    verb_form = {"past": "ta_form"}.get(form, form)
    if verb_form in ("ta_form", "conditional_ba", "conditional_tara"):
        yield 1, regular["adverbial"] + verb[verb_form]  # 高くた


def decoy_key(kind, row):
    """The key of a word's patterns."""
    if row["class"] == "adj-na" and row["kanji"][:-1].endswith("い"):
        return "adj-na/i"
    return row["class"]


def decoy_patterns(rows):
    """{kind: {key: {form: [[characters to cut from the dictionary form, ending], ...]}}}"""
    patterns = {}
    endings = form_endings(rows["verb"], "verb") | form_endings(rows["adjective"], "adjective")
    for kind, generate in (("verb", _verb_decoys), ("adjective", _adjective_decoys)):
        patterns[kind] = {}
        for key in sorted({decoy_key(kind, row) for row in rows[kind]}):
            word_class = key.split("/")[0]
            cut = cut_length(kind, word_class)
            forms = patterns[kind][key] = {}
            for form, ending in endings[word_class].items():
                if kind == "adjective" and form == "dictionary":
                    continue
                found = dict.fromkeys(generate(key if kind == "adjective" else word_class, endings, form))
                forms[form] = [list(pair) for pair in found if pair != (cut, ending)]
    # Nouns only take the copula: 学生だです.
    suffixes = GRAMMAR_RULES["copula_suffixes"]
    patterns["noun_copula"] = {"noun": {
        form: [[0, suffixes["plain_nonpast"] + suffix]]
        for form, suffix in suffixes.items() if form not in ("plain_nonpast", "plain_past", "te_form")
    }}
    return patterns


def apply_pattern(word, pattern):
    cut, ending = pattern
    return word[:len(word) - cut] + ending
