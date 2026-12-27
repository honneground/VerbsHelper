# -*- coding: utf-8 -*-
"""
Practice metadata and grammar rules, loaded from data/grammar_rules.json.
"""

import json
import os

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT_DIR, "data")
GRAMMAR_RULES_FILE = os.path.join(DATA_DIR, "grammar_rules.json")


def load_grammar_rules():
    with open(GRAMMAR_RULES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


GRAMMAR_RULES = load_grammar_rules()

# Example words shown for each verb form
_VERB_EXAMPLES = {
    "dictionary": "食べる、行く",
    "polite_nonpast": "食べます、行きます",
    "polite_past": "食べました、行きました",
    "polite_negative": "食べません、行きません",
    "polite_past_negative": "食べませんでした、行きませんでした",
    "nai_form": "食べない、行かない",
    "ta_form": "食べた、行った",
    "nakatta_form": "食べなかった、行かなかった",
    "te_form": "食べて、行って",
    "potential": "食べられる、行ける",
    "passive": "食べられる、行かれる",
    "causative": "食べさせる、行かせる",
    "volitional": "食べよう、行こう",
    "conditional_ba": "食べれば、行けば",
    "conditional_tara": "食べたら、行ったら",
    "imperative": "食べろ、行け",
}

_MODE_BY_VERB_FORM = {
    "dictionary": "plain",
    "nai_form": "plain",
    "ta_form": "plain",
    "nakatta_form": "plain",
    "polite_nonpast": "polite",
    "polite_past": "polite",
    "polite_negative": "polite",
    "polite_past_negative": "polite",
}

FORMS_CATALOG = {
    key: {
        "key": key,
        "name": labels["zh"],
        "mode": _MODE_BY_VERB_FORM.get(key, "syntax"),
        "example": _VERB_EXAMPLES.get(key, ""),
    }
    for key, labels in GRAMMAR_RULES["verb_forms"].items()
}

ADJ_FORMS_CATALOG = {
    key: {
        "key": key,
        "name": labels["zh"],
    }
    for key, labels in GRAMMAR_RULES["adj_forms"].items()
}

NOUN_COPULA_FORMS_CATALOG = {
    key: {
        "key": key,
        "name": labels["zh"],
    }
    for key, labels in GRAMMAR_RULES["noun_copula_forms"].items()
}

PRACTICE_MODES = {
    mode_id: {
        "id": mode["id"],
        "name": mode["labels"]["zh"],
        "desc": mode["desc"]["zh"],
        "kind": mode["kind"],
        "forms": mode["forms"],
        "default_options_count": mode.get("default_options_count", 6),
    }
    for mode_id, mode in GRAMMAR_RULES["modes"].items()
}

QUESTION_BEHAVIORS = GRAMMAR_RULES["question_behaviors"]
