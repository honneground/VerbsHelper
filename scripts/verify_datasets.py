# -*- coding: utf-8 -*-
"""
Comprehensive Data & Schema Integrity Verification Script (SSOT: data/)
Validates completeness, consistency, multilingual hygiene, and schema integrity across all 7 JSON files:
1. data/grammar_rules.json
2. data/verbs_jlpt.json
3. data/adjectives_jlpt.json
4. data/verb_pairs.json
5. data/nouns_copula.json
6. data/noun_particles.json
7. data/noun_counters.json
"""

import json
import os
import re
import sys

from build_decoy_exclusions import input_digest

VALID_LEVELS = {"N5", "N4", "N3", "N2", "N1", "ungraded"}
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def load_data(data_dir: str, filename: str):
    path = os.path.join(data_dir, filename)
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Missing required SSOT file: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def assert_clean_bilingual(item: dict, item_label: str, *, native_example=False):
    men = item.get("meaning_en", "")
    mzh = item.get("meaning_zh", "")
    if not isinstance(men, str) or (not men.strip() and not native_example):
        raise AssertionError(f"{item_label} has empty meaning_en")
    if CJK_RE.search(men):
        raise AssertionError(f"{item_label} meaning_en contains CJK characters: {men!r}")
    if not isinstance(mzh, str) or (not mzh.strip() and not (native_example or item.get("training_source"))):
        raise AssertionError(f"{item_label} has empty meaning_zh")
    if mzh and not CJK_RE.search(mzh):
        raise AssertionError(f"{item_label} meaning_zh contains no Chinese characters: {mzh!r}")


def verify_lexical_provenance(row: dict, label: str):
    if row.get("ja_source") == "ninjal-basic-verbs-2026.02":
        ref = row.get("ja_source_ref", {})
        if not (ref.get("entry") and ref.get("sense")):
            raise AssertionError(f"{label} missing NINJAL sense reference")


def verify_grammar_rules(data_dir: str):
    rules = load_data(data_dir, "grammar_rules.json")
    required_top = [
        "modes",
        "question_behaviors",
        "verb_forms",
        "adj_forms",
        "noun_copula_forms",
        "particle_roles",
        "class_names",
        "counter_categories",
        "verb_rules",
        "adj_rules",
        "copula_rules",
        "copula_suffixes",
    ]
    for k in required_top:
        if k not in rules:
            raise AssertionError(f"grammar_rules.json missing key: {k}")

    forms = set(rules["noun_copula_forms"])
    if set(rules["copula_suffixes"]) != forms or not forms <= set(rules["copula_rules"]):
        raise AssertionError("Every copula form needs a suffix and an explanation")

    for mode_id, mode in rules["modes"].items():
        for lang in ("en", "zh", "ja"):
            if not mode.get("labels", {}).get(lang):
                raise AssertionError(f"Mode {mode_id} missing label for {lang}")
            if not mode.get("desc", {}).get(lang):
                raise AssertionError(f"Mode {mode_id} missing desc for {lang}")

    print(f"✓ grammar_rules.json validated ({len(rules['modes'])} modes, 6 question behaviors)")
    return rules


def verify_verbs(data_dir: str, rules: dict):
    verbs = load_data(data_dir, "verbs_jlpt.json")
    seen_ids = set()
    required_forms = set(rules["verb_forms"].keys())
    for i, v in enumerate(verbs):
        vid = v.get("id")
        if not vid or vid in seen_ids:
            raise AssertionError(f"Duplicate/empty verb id at #{i}: {vid}")
        seen_ids.add(vid)
        if v.get("level") not in VALID_LEVELS:
            raise AssertionError(f"Verb {vid} invalid level: {v.get('level')}")
        if v.get("class") not in rules["class_names"]:
            raise AssertionError(f"Verb {vid} unknown class: {v.get('class')}")
        assert_clean_bilingual(v, f"Verb {vid} ({v.get('kanji')})")
        verify_lexical_provenance(v, f"Verb {vid}")
        missing_forms = required_forms - set(v.get("forms", {}).keys())
        if missing_forms:
            raise AssertionError(f"Verb {vid} missing forms: {missing_forms}")
        if not v.get("jmdict_id"):
            raise AssertionError(f"Verb {vid} missing jmdict_id")
    ja_count = sum(1 for v in verbs if v.get("meaning_ja"))
    print(f"✓ verbs_jlpt.json validated ({len(verbs)} verbs, {ja_count} with meaning_ja)")


def verify_adjectives(data_dir: str, rules: dict):
    adjs = load_data(data_dir, "adjectives_jlpt.json")
    seen_ids = set()
    for i, a in enumerate(adjs):
        aid = a.get("id")
        if not aid or aid in seen_ids:
            raise AssertionError(f"Duplicate/empty adj id at #{i}: {aid}")
        seen_ids.add(aid)
        if a.get("level") not in VALID_LEVELS:
            raise AssertionError(f"Adj {aid} invalid level: {a.get('level')}")
        if a.get("class") not in rules["class_names"]:
            raise AssertionError(f"Adj {aid} unknown class: {a.get('class')}")
        assert_clean_bilingual(a, f"Adj {aid} ({a.get('kanji')})")
        verify_lexical_provenance(a, f"Adjective {aid}")
        if not a.get("forms"):
            raise AssertionError(f"Adj {aid} has empty forms")
        if not a.get("jmdict_id"):
            raise AssertionError(f"Adj {aid} missing jmdict_id")
    ja_count = sum(1 for a in adjs if a.get("meaning_ja"))
    print(f"✓ adjectives_jlpt.json validated ({len(adjs)} adjectives, {ja_count} with meaning_ja)")


def verify_verb_pairs(data_dir: str):
    pairs = load_data(data_dir, "verb_pairs.json")
    required_top = ["id", "number", "level", "meaning_en", "meaning_zh", "transitive", "intransitive"]
    required_verb = ["kanji", "reading", "meaning_en", "meaning_zh", "example_ja", "example_en", "example_zh", "polite"]
    seen_ids = set()
    seen_numbers = set()
    level_counts = {}

    for i, p in enumerate(pairs):
        generated = bool(p.get("training_source"))
        for f in required_top:
            if generated and f == "meaning_zh":
                continue
            if f not in p or p[f] is None or (isinstance(p[f], str) and not p[f].strip()):
                raise AssertionError(f"Pair #{i+1} missing/empty field: {f}")
        assert_clean_bilingual(p, f"Pair {p['id']}")
        if p["id"] in seen_ids:
            raise AssertionError(f"Duplicate pair id '{p['id']}'")
        seen_ids.add(p["id"])
        if p["number"] in seen_numbers:
            raise AssertionError(f"Duplicate pair number '{p['number']}'")
        seen_numbers.add(p["number"])
        lvl = p["level"]
        if lvl not in VALID_LEVELS:
            raise AssertionError(f"Pair {p['id']} invalid level: {lvl}")
        level_counts[lvl] = level_counts.get(lvl, 0) + 1
        for side in ("transitive", "intransitive"):
            v = p[side]
            for f in required_verb:
                if generated and f in ("meaning_zh", "example_ja", "example_en", "example_zh", "polite"):
                    continue
                if f not in v or not isinstance(v[f], str) or not v[f].strip():
                    raise AssertionError(f"Pair {p['id']}.{side} missing/empty field: {f}")
            assert_clean_bilingual({**v, "training_source": p.get("training_source")}, f"Pair {p['id']}.{side}")
            verify_lexical_provenance(v, f"Pair {p['id']}.{side}")

    sides = [p[side] for p in pairs for side in ("transitive", "intransitive")]
    if sum(bool(v.get("jmdict_id")) for v in sides) < len(sides) * 0.99:
        raise AssertionError("verb_pairs.json JMdict ID coverage is below 99%")

    print(f"✓ verb_pairs.json validated ({len(pairs)} pairs, distribution={level_counts})")


def verify_nouns_copula(data_dir: str, rules: dict):
    nouns = load_data(data_dir, "nouns_copula.json")
    seen_ids = set()
    for i, n in enumerate(nouns):
        nid = n.get("id")
        if not nid or nid in seen_ids:
            raise AssertionError(f"Duplicate/empty noun id at #{i}: {nid}")
        seen_ids.add(nid)
        if n.get("level") not in VALID_LEVELS:
            raise AssertionError(f"Noun {nid} invalid level: {n.get('level')}")
        if " " in n.get("kanji", ""):
            raise AssertionError(f"Noun {nid} kanji contains unexpected whitespace: {n.get('kanji')!r}")
        assert_clean_bilingual(n, f"Noun {nid} ({n.get('kanji')})")
        verify_lexical_provenance(n, f"Noun {nid}")
        if not n.get("jmdict_id"):
            raise AssertionError(f"Noun {nid} missing jmdict_id")
    ja_count = sum(1 for n in nouns if n.get("meaning_ja"))
    print(f"✓ nouns_copula.json validated ({len(nouns)} nouns, {ja_count} with meaning_ja)")


def verify_noun_particles(data_dir: str):
    particles = load_data(data_dir, "noun_particles.json")
    if len(particles) < 100:
        raise AssertionError(f"noun_particles length {len(particles)} < 100 required!")
    seen_ids = set()
    level_counts = {}
    for i, p in enumerate(particles):
        pid = p.get("id")
        if not pid or pid in seen_ids:
            raise AssertionError(f"Duplicate/empty particle id at #{i}: {pid}")
        seen_ids.add(pid)
        lvl = p.get("level")
        if lvl not in VALID_LEVELS:
            raise AssertionError(f"Particle {pid} invalid level: {lvl}")
        level_counts[lvl] = level_counts.get(lvl, 0) + 1
        assert_clean_bilingual(p, f"Particle {pid}", native_example=bool(p.get("training_source")))
        target = p.get("target_particle")
        if not target:
            raise AssertionError(f"Particle {pid} missing target_particle")
        distractors = p.get("distractors", [])
        if len(distractors) < 2 or target in distractors:
            raise AssertionError(f"Particle {pid} invalid distractors: {distractors}")
        if "____" not in p.get("sentence", ""):
            raise AssertionError(f"Particle {pid} sentence missing blank '____': {p.get('sentence')}")
        if p["sentence"].replace("____", target) != p.get("source_example"):
            raise AssertionError(f"Particle {pid} does not restore the source example")
        source = p.get("grammar_source", {})
        for field in ("entry", "sense", "case", "argument", "predicate", "thematic_role"):
            if not source.get(field):
                raise AssertionError(f"Particle {pid} missing source annotation {field}")
        if not p["sentence"].split("____", 1)[0].endswith(source["argument"]):
            raise AssertionError(f"Particle {pid} argument does not end at the blank")
    print(f"✓ noun_particles.json validated ({len(particles)} items, distribution={level_counts})")


def verify_noun_counters(data_dir: str, rules: dict):
    counters = load_data(data_dir, "noun_counters.json")
    attested = {c["target"] for c in counters}
    seen_ids = set()
    valid_cats = set(rules["counter_categories"].keys())
    for i, c in enumerate(counters):
        cid = c.get("id")
        if not cid or cid in seen_ids:
            raise AssertionError(f"Duplicate/empty counter id at #{i}: {cid}")
        seen_ids.add(cid)
        if c.get("level") not in VALID_LEVELS:
            raise AssertionError(f"Counter {cid} invalid level: {c.get('level')}")
        if c.get("category") not in valid_cats and set(c.get("category_labels", {})) != {"en", "zh", "ja"}:
            raise AssertionError(f"Counter {cid} non-canonical category: {c.get('category')!r} (expected one of {valid_cats})")
        assert_clean_bilingual(c, f"Counter {cid}", native_example=bool(c.get("training_source")))
        target = c.get("target")
        distractors = c.get("distractors", [])
        if not target or target in distractors or len(distractors) < 3:
            raise AssertionError(f"Counter {cid} invalid target/distractors")
        if not attested.issuperset(distractors):
            raise AssertionError(f"Counter {cid} offers a reading that no source entry has: {distractors}")
        for r_field in ("rule_zh", "rule_en", "rule_ja"):
            if not c.get(r_field, "").strip():
                raise AssertionError(f"Counter {cid} missing {r_field}")
            if "➔" in c.get(r_field, ""):
                raise AssertionError(f"Counter {cid} {r_field} contains spoiler arrow '➔'")
    print(f"✓ noun_counters.json validated ({len(counters)} items)")


def main():
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    data_dir = os.path.join(root_dir, "data")
    web_dup_dir = os.path.join(root_dir, "web", "src", "data")

    if os.path.exists(web_dup_dir) and any(f.endswith(".json") for f in os.listdir(web_dup_dir)):
        raise AssertionError(
            f"Duplicate JSON files found in {web_dup_dir}! Web must import from @data/* (root data/) as SSOT."
        )

    print(f"SSOT Data Dir: {data_dir}")
    rules = verify_grammar_rules(data_dir)
    verify_verbs(data_dir, rules)
    verify_adjectives(data_dir, rules)
    verify_verb_pairs(data_dir)
    verify_nouns_copula(data_dir, rules)
    verify_noun_particles(data_dir)
    verify_noun_counters(data_dir, rules)
    verify_training_pools(data_dir)
    if load_data(data_dir, "decoy_exclusions.json")["input"] != input_digest():
        raise AssertionError("decoy_exclusions.json is out of date. Run scripts/build_decoy_exclusions.py.")
    print("\n==========================================")
    print("  ALL 7 SSOT DATASETS PASSED VERIFICATION ")
    print("==========================================")


def verify_training_pools(data_dir):
    report = load_data(data_dir, "sources/TRAINING_POOL_REPORT.json")
    for name, expected in report.items():
        rows = load_data(data_dir, name)
        actual = {"active": len(rows), "ungraded": sum(row["level"] == "ungraded" for row in rows)}
        if actual != expected:
            raise AssertionError(f"{name} differs from the generated training report: {actual} != {expected}")
        for row in rows:
            if not row.get("training_source"):
                raise AssertionError(f"{name}/{row['id']} missing training source")
            if row["level"] != "ungraded" and row.get("level_source") != "waller-jlpt":
                raise AssertionError(f"{name}/{row['id']} has an undocumented level")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ VERIFICATION FAILED: {e}", file=sys.stderr)
        sys.exit(1)
