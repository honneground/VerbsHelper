"""Rule text and readings used to compile the shared question bank."""

from typing import Any, Dict

from constants import GRAMMAR_RULES


def _lang(lang: str) -> str:
    return lang if lang in ("en", "zh", "ja") else "en"


def _sentence(text: str) -> str:
    """Hints no longer follow a "Class: " prefix, so English starts with a capital."""
    return text[:1].upper() + text[1:]


def explain_verb_rule(verb_class: str, form_key: str, lang: str = "en") -> str:
    return _sentence(_verb_rule(verb_class, form_key, _lang(lang)))


def explain_adjective_rule(adj_class: str, form_key: str, lang: str = "en") -> str:
    return _sentence(_adjective_rule(adj_class, form_key, _lang(lang)))


def _verb_rule(verb_class: str, form_key: str, lang: str) -> str:
    """How the verb's ending changes for this form; never the suffix that follows.

    The word class is shown in its own line above the hint, so it is not repeated here.
    """
    rules = GRAMMAR_RULES["verb_rules"]

    group = "vs" if verb_class.startswith("vs") else verb_class
    if group in ("v1", "vs", "vk"):
        return rules[group].get(form_key, rules[group]["default"])[lang]
    if not verb_class.startswith("v5"):
        return rules["fallback"][lang]

    exception = rules["exceptions"].get(verb_class)
    if exception and form_key in exception["forms"]:
        return exception["text"][lang]
    if form_key in rules["onbin_forms"]:
        return rules["onbin"][verb_class][lang]
    row = rules["godan_form_rows"].get(form_key)
    if row is None:
        return rules["fallback"][lang]
    body = rules["godan_rows"][row][lang]
    if row == "a" and verb_class in ("v5u", "v5u-s"):
        body += rules["u_to_wa"][lang]
    return body


def _adjective_rule(adj_class: str, form_key: str, lang: str) -> str:
    """How the adjective's ending changes for this form; never the suffix that follows."""
    rules = GRAMMAR_RULES["adj_rules"]
    if adj_class == "adj-na":
        return rules["adj_na"][lang]
    change = rules["adj_i_forms"].get(form_key)
    if adj_class not in ("adj-i", "adj-ix") or change is None:
        return rules["fallback"][lang]
    body = rules["adj_i"][change][lang]
    if adj_class == "adj-ix":
        body = rules["ix_prefix"][lang] + body
    return body


def get_masu_reading(verb: Dict[str, Any]) -> str:
    kanji = verb["kanji"]
    reading = verb["reading"]
    masu = verb["forms"].get("polite_nonpast", "")
    if not masu:
        return reading
    if kanji == reading:
        return masu
    if kanji == "来る":
        return "きます"
    if kanji.endswith("来る"):
        return reading[:-2] + "きます"
    kana_suffix = masu[len(kanji) - 1 :]
    return reading[:-1] + kana_suffix
