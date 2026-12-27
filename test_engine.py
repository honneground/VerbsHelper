# -*- coding: utf-8 -*-
"""
Engine tests for every practice mode, language, shared rule and option count.
"""
import json
from collections import Counter

import pytest

from game_engine import GameEngine, askable_targets, word_form
from constants import FORMS_CATALOG, GRAMMAR_RULES, PRACTICE_MODES
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from main import VerbsHelperCLI
from question_rules import explain_adjective_rule, explain_verb_rule
from storage import DEFAULT_PROGRESS, PROGRESS_FORMAT, Storage, parse_progress


def test_cards():
    engine = GameEngine()
    print(f"Total verbs loaded: {len(engine.verbs)}")
    print(f"Total adjectives loaded: {len(engine.adjectives)}")
    print(f"Total pairs loaded: {len(engine.pairs)}")
    print(f"Total copula nouns loaded: {len(engine.nouns_copula)}")
    print(f"Total particles loaded: {len(engine.noun_particles)}")
    print(f"Total counters loaded: {len(engine.noun_counters)}")

    report_file = Path(__file__).with_name("data") / "sources" / "TRAINING_POOL_REPORT.json"
    report = json.loads(report_file.read_text(encoding="utf-8"))
    for dataset, rows in (
        ("verbs_jlpt.json", engine.verbs), ("adjectives_jlpt.json", engine.adjectives),
        ("verb_pairs.json", engine.pairs), ("nouns_copula.json", engine.nouns_copula),
        ("noun_particles.json", engine.noun_particles), ("noun_counters.json", engine.noun_counters),
    ):
        assert len(rows) == report[dataset]["active"]

    # 1. Test verb cards across all 3 languages & reference forms
    for v in engine.verbs[:30]:
        for f_key in FORMS_CATALOG:
            if not v["forms"].get(f_key):
                continue
            for lang in ("en", "zh", "ja"):
                q = engine.create_verb_question(v, f_key, lang=lang)
                assert q.target_word in q.display_cards, f"Target {q.target_word} missing for {v['kanji']} ({f_key})"
                assert q.rule_text, f"Empty rule_text for {v['class']} {f_key} ({lang})"
                correct_idx = q.display_cards.index(q.target_word) + 1
                assert q.check_answer(str(correct_idx))
                assert q.check_answer(q.target_word)

    # 2. Test parameterized options_count
    q4 = engine.create_verb_question(engine.verbs[0], "te_form", lang="en", options_count=4)
    assert len(q4.display_cards) == 4

    # 3. Test adjective questions across languages
    for adj in engine.adjectives[:20]:
        for lang in ("en", "zh", "ja"):
            q = engine.create_adjective_question(adj, lang=lang)
            assert q.target_word in q.display_cards
            assert q.payload["lemma"] not in q.display_cards
            assert q.rule_text
            correct_idx = q.display_cards.index(q.target_word) + 1
            assert q.check_answer(str(correct_idx))

    # 4. Test pair questions
    for pair in engine.pairs[:20]:
        q = engine.create_pair_question(pair, lang="ja")
        assert q.target_word in q.display_cards
        assert "contextExample" not in q.payload
        correct_idx = q.display_cards.index(q.target_word) + 1
        assert q.check_answer(str(correct_idx))

    # 5. Test noun_copula, noun_particles, noun_counters across all 3 languages
    for noun in engine.nouns_copula[:20]:
        q = engine.create_noun_copula_question(noun, lang="en")
        assert q.target_word in q.display_cards
        assert len(q.display_cards) == 6

    for part in engine.noun_particles:
        for lang in ("en", "zh", "ja"):
            q = engine.create_noun_particle_question(part, lang=lang)
            assert q.target_word in q.display_cards
            assert len(q.display_cards) == min(4, len(part["distractors"]) + 1)
            assert q.rule_text, f"Missing hint for particle {part['id']} ({lang})"

    for cnt in engine.noun_counters:
        for lang in ("en", "zh", "ja"):
            q = engine.create_noun_counter_question(cnt, lang=lang)
            assert q.target_word in q.display_cards
            assert len(q.display_cards) == 4
            assert q.rule_text, f"Missing rule_text for counter {cnt['id']} ({lang})"
            assert q.payload["behavior"]["autoSpeakPrompt"] is False
            assert q.payload["behavior"]["forceBlurRuleBeforeAnswer"] is True

    # 6. Test draw_practice_batch for all 9 modes
    for mode_id in PRACTICE_MODES.keys():
        for ref_form in ("dictionary", "masu"):
            batch = engine.draw_practice_batch(mode_id, "N5", batch_size=5, reference_form=ref_form, lang="en")
            assert len(batch) > 0, f"Empty batch for mode {mode_id}"

    noun = next(row for row in engine.nouns_copula if row["level"] == "ungraded")
    assert noun["jmdict_id"]
    assert engine.create_noun_copula_question(noun, "polite_nonpast").target_word == noun["kanji"] + "です"
    example = engine.noun_particles_map["p_ninjal_47222a13ec09baed6fc7"]
    card = engine.create_noun_particle_question(example, lang="zh").payload
    assert card["correctAnswer"] == example["target_particle"]
    assert card["hint"] == card["ruleExplanation"]
    assert card["hint"] == "在「折れている」描述的情境中，「本のページの角」是发生变化的事物。"

    for numeral, usage, reading in (("24日", "date", "にじゅうよっか"), ("20歳", "count", "はたち")):
        row = next(r for r in engine.noun_counters if r["numeral"] == numeral and r["counter_use"] == usage)
        assert engine.create_noun_counter_question(row).target_word == reading
        assert row["reading_source"]

    print("✅ All 9 modes, 3 languages, SSOT rules, and external DB enrichment tests passed!")


def test_conjugation_hints_skip_the_class_label():
    # The card already shows the word class above the hint.
    assert explain_verb_rule("v5s", "nai_form", "zh") == "词尾由う段变为同行的あ段"
    assert explain_verb_rule("v5s", "te_form", "zh") == "词尾す变为し"
    assert explain_verb_rule("vs-i", "passive", "zh") == "する变为さ"
    assert explain_adjective_rule("adj-i", "past", "zh") == "去掉词尾い，变为かっ"
    assert explain_verb_rule("v5s", "te_form", "en") == "Final す becomes し"


def test_cli_renders_shared_card():
    with TemporaryDirectory() as tmp:
        storage = Storage(str(Path(tmp) / "progress.json"))
        storage.update_settings(batchSize=1, language="en")
        with patch("main.Storage", return_value=storage):
            cli = VerbsHelperCLI(seed=0)
        card = cli.engine.draw_practice_batch("polite", "N5", 1, seed=0)[0].payload
        response = str(card["options"].index(card["correctAnswer"]) + 1)
        output = StringIO()
        with patch("main.print_header"), patch("builtins.input", return_value=response), redirect_stdout(output):
            cli.start_practice("polite")
        for key in ("lemma", "promptFormLabel", "meaning_en", "ruleExplanation"):
            assert card[key] in output.getvalue(), key
        positions = [output.getvalue().index(f"\x1b[1m{option:<18}\x1b[0m") for option in card["options"]]
        assert positions == sorted(positions)
        assert card["meta"]["formKey"] in storage.data["learning"].get(card["meta"]["itemId"], [])
        particle = cli.engine.draw_practice_batch("noun_particles", "N5", 1, seed=0)[0].payload
        response = str(particle["options"].index(particle["correctAnswer"]) + 1)
        output = StringIO()
        with patch("main.print_header"), patch("builtins.input", side_effect=["?", response, ""]), redirect_stdout(output):
            cli.start_practice("noun_particles")
        printed = output.getvalue()
        before, after = printed.split("🎉", 1)
        assert particle["ruleExplanation"] in before and particle["ruleExplanation"] in after
        assert particle["lemma"].replace("____", particle["correctAnswer"]) not in printed
    print("✅ CLI displayed the shared card and accepted its correct option.")


def test_ungraded_practice_setting():
    with TemporaryDirectory() as tmp:
        path = str(Path(tmp) / "progress.json")
        storage = Storage(path)
        with patch("main.Storage", return_value=storage):
            cli = VerbsHelperCLI(seed=0, levels=["ALL"])
        with patch("main.print_header"), patch("builtins.input", side_effect=["4", "0"]), redirect_stdout(StringIO()):
            cli.show_settings_screen()
        assert Storage(path).settings["includeUngraded"] is False
        with patch("builtins.input", return_value=""), patch.object(cli, "_execute_quiz_flow") as quiz, redirect_stdout(StringIO()):
            cli.start_practice("noun_counters")
            quiz.assert_not_called()
            cli.start_practice("noun_copula")
            assert all(card.payload["level"] != "ungraded" for card in quiz.call_args.args[0])


@pytest.fixture(scope="module")
def engine():
    return GameEngine()


@pytest.mark.parametrize("mode", PRACTICE_MODES)
def test_answers_are_spread_evenly_over_the_option_positions(engine, mode):
    session = engine.create_session(mode, "ALL", seed=7)
    positions, sizes = Counter(), Counter()
    for _ in range(3000):
        card = session.next_question().payload
        positions[card["options"].index(card["correctAnswer"]) / len(card["options"])] += 1
        sizes[len(card["options"])] += 1
    # Compare the first and last positions with an even split over the option counts seen.
    even = sum(count / size for size, count in sizes.items())
    last = sum(count for position, count in positions.items() if position in {(n - 1) / n for n in sizes})
    assert 0.8 * even < positions[0] < 1.2 * even
    assert 0.8 * even < last < 1.2 * even


def test_every_option_is_a_real_form(engine):
    readings = {row["target"] for row in engine.noun_counters}
    pair_verbs = {row[side]["kanji"] for row in engine.pairs for side in ("transitive", "intransitive")}
    particles = {"が", "を", "に", "で", "へ", "と", "から", "まで"}
    for row in engine.noun_counters:
        assert set(row["distractors"]) <= readings
        assert row["target"] not in row["distractors"]
    for row in engine.noun_particles:
        assert set(row["distractors"]) <= particles - {row["target_particle"]}
    for item in engine.bank["items"]["pair"].values():
        for variant in item["variants"].values():
            assert set(variant["options"]) <= pair_verbs
    for kind, rows in (("verb", engine.verbs), ("adjective", engine.adjectives)):
        for row in rows:
            for variant in engine.variants(kind, row["id"]).values():
                assert set(variant.get("options", engine.bank["items"][kind][row["id"]]["options"])) \
                    <= set(row["forms"].values())


def test_decoys_are_never_real_forms(engine):
    """The learner is told these do not exist, so no word of the bank may have them."""
    items = engine.bank["items"]
    real = {form for rows in (engine.verbs, engine.adjectives) for row in rows
            for form in (*row["forms"].values(), *row.get("kana_forms", {}).values())}
    for kind in ("verb", "adjective"):
        with_decoys = total = 0
        for item_id, item in items[kind].items():
            # Adjectives have no made-up dictionary forms.
            forms = [form for form in engine.variants(kind, item_id) if (kind, form) != ("adjective", "dictionary")]
            total += len(forms)
            for form in forms:
                decoys = engine.decoys(kind, item, form)
                assert not real.intersection(decoys), (item_id, form)
                with_decoys += bool(decoys)
        assert with_decoys > 0.9 * total
    kuru = next(row for row in engine.verbs if row["class"] == "vk")
    texts = {text for form in kuru["forms"] for text in engine.decoys("verb", items["verb"][kuru["id"]], form)}
    assert texts and not any(text.startswith("来") for text in texts)


@pytest.mark.parametrize("word,form,expected", [
    ("書く", "te_form", {"書って", "書いで", "書きて"}),
    ("帰る", "nai_form", {"帰ない", "帰りない"}),
    ("食べる", "polite_nonpast", {"食べります"}),
    ("高い", "past", {"高いだった", "高いかった"}),
])
def test_decoys_follow_common_mistakes(engine, word, form, expected):
    kind = "adjective" if word == "高い" else "verb"
    item = next(item for item in engine.bank["items"][kind].values() if item["lemma"] == word)
    assert expected <= set(engine.decoys(kind, item, form))


def test_decoys_appear_only_when_allowed(engine):
    positions = Counter()
    for allowed in (False, True):
        session = engine.create_session("mixed", "ALL", seed=3, allow_decoys=allowed)
        for _ in range(2000):
            card = session.next_question().payload
            assert len(set(card["options"])) == len(card["options"])
            assert card["correctAnswer"] not in card["decoys"] and set(card["decoys"]) <= set(card["options"])
            assert len(card["decoys"]) <= (3 if allowed else 0)
            if len(card["options"]) == 6:
                positions.update(card["options"].index(text) for text in card["decoys"])
    assert min(positions[i] for i in range(6)) > 0.8 * sum(positions.values()) / 6


def test_custom_mode_asks_the_chosen_targets_equally_often(engine):
    chosen = {"kind": "adjective", "from": ["past", "polite_nonpast"], "to": ["dictionary", "negative", "unknown"]}
    session = engine.create_session("custom", ["N5"], seed=5, custom=chosen)
    asked, shown = Counter(), Counter()
    for _ in range(1500):
        card = session.next_question().payload
        assert card["level"] == "N5" and card["lemma"] not in card["options"]
        assert card["startForm"] == card["meta"]["startKey"]
        asked[card["meta"]["formKey"]] += 1
        shown[card["startForm"]] += 1
    # The な-adjective forms with the same meaning belong to the same choice.
    assert set(asked) == {"dictionary", "negative", "nai_form"} and 650 < asked["dictionary"] < 850
    # Only the な-adjectives have the polite form, and they start from either choice equally often.
    assert set(shown) == {"past", "ta_form", "polite_nonpast"}
    assert 0.35 < shown["polite_nonpast"] / (shown["polite_nonpast"] + shown["ta_form"]) < 0.65
    for sides in ({"from": [], "to": ["past"]}, {"from": ["past"], "to": []}, {"from": ["past"], "to": ["past"]}):
        assert engine.draw_practice_batch("custom", "N5", 5, custom={"kind": "adjective", **sides}) == []
        assert not askable_targets(engine.bank["customForms"]["adjective"], sides)
    labels = {"verb": "verb_forms", "adjective": "adj_forms", "noun_copula": "noun_copula_forms"}
    for kind, sides in engine.bank["customForms"].items():
        targets = [form for forms in sides["to"] for form in forms]
        assert sorted(targets) == sorted(GRAMMAR_RULES[labels[kind]])
        starts = [form for forms in sides["from"] for form in forms]
        assert starts == (["noun"] if kind == "noun_copula" else []) + targets


def test_every_start_form_shows_the_reading_from_the_dataset(engine):
    checked = 0
    for kind, rows in (("verb", engine.verbs), ("adjective", engine.adjectives)):
        for row in rows:
            item, variants = engine.bank["items"][kind][row["id"]], engine.variants(kind, row["id"])
            for form in variants:
                assert word_form(item, variants, form) == (row["forms"][form], row["kana_forms"][form])
                checked += 1
    assert checked > 40000


def test_custom_cards_never_show_their_answer(engine):
    """食べられる is both the potential and the passive, so neither can ask for the other."""
    for kind, sides in engine.bank["customForms"].items():
        starts = [form for forms in sides["from"] for form in forms]
        for item_id in list(engine.bank["items"][kind])[::7]:
            variants = engine.variants(kind, item_id)
            for key in variants:
                for start in starts:
                    if engine.can_start(kind, item_id, variants, key, start):
                        card = engine.get_question(kind, item_id, key, chosen_start=start).payload
                        assert card["lemma"] not in card["options"] and card["correctAnswer"] in card["options"]
    taberu = next(verb["id"] for verb in engine.verbs if verb["kanji"] == "食べる")
    assert not engine.can_start("verb", taberu, engine.variants("verb", taberu), "passive", "potential")


def test_explanations_start_from_the_form_on_the_card(engine):
    word = {row["kanji"]: row["id"] for row in engine.verbs + engine.adjectives}
    card = engine.get_question("verb", word["書く"], "nai_form", "zh", chosen_start="te_form").payload
    assert card["lemma"] == "書いて" and card["startFormLabel"] == "て形"
    assert card["hint"].startswith("辞书形：書く。") and "同行的あ段" in card["ruleExplanation"]
    card = engine.get_question("verb", word["書く"], "dictionary", "zh", chosen_start="te_form").payload
    assert card["hint"] == "" and card["ruleExplanation"].startswith("辞书形 → て形：")
    card = engine.get_question("adjective", word["高い"], "dictionary", "en", chosen_start="past").payload
    assert (card["lemma"], card["reading"], card["correctAnswer"]) == ("高かった", "たかかった", "高い")
    assert card["ruleExplanation"].startswith("Dictionary form → Plain past: ")


def test_a_custom_mistake_keeps_its_start_in_review(engine, tmp_path):
    question = engine.draw_practice_batch(
        "custom", "N5", 1, seed=1, custom={"kind": "verb", "from": ["te_form"], "to": ["nai_form"]})[0]
    storage = Storage(tmp_path / "progress.json")
    storage.record_result({"type": "verb", **question.payload["meta"]}, False)
    (key, record), = storage.active_mistakes().items()
    assert key == f"verb_{question.payload['meta']['itemId']}_nai_form_te_form"
    review, = engine.create_wrong_book_batch({key: record})
    for card in (review, engine.redraw(review)):
        assert card.payload["lemma"] == question.payload["lemma"] and card.review_key == key
    # A start that cannot be used falls back to the usual prompt.
    record["meta"]["startKey"] = "nai_form"
    review, = engine.create_wrong_book_batch({key: record})
    assert review.payload["startForm"] == "dictionary"


def test_cli_custom_mode_and_decoy_setting(tmp_path):
    storage = Storage(tmp_path / "progress.json")
    with patch("main.Storage", return_value=storage):
        cli = VerbsHelperCLI(seed=0)
    with patch("main.print_header"), redirect_stdout(StringIO()):
        with patch("builtins.input", side_effect=["5", "0"]):
            cli.show_settings_screen()
        with patch("builtins.input", side_effect=["1 20", "", "a", "1 2 15 16", ""]), patch.object(cli, "_execute_quiz_flow") as quiz:
            cli.show_custom_screen()
    saved = Storage(tmp_path / "progress.json").settings
    assert saved["allowDecoys"] is True and saved["customKind"] == "adjective"
    # Without a start the screen stays open, whatever the targets.
    assert saved["customForms"]["verb"] == {"from": [], "to": ["te_form", "ta_form"]}
    assert saved["customForms"]["adjective"]["from"] == ["negative"]
    cards = [question.payload for question in quiz.call_args.args[0]]
    assert {card["type"] for card in cards} == {"adjective"} and any(card["decoys"] for card in cards)
    assert all(card["startForm"] in ("negative", "nai_form") for card in cards)
    decoy = next(question for question in quiz.call_args.args[0] if question.payload["decoys"])
    output = StringIO()
    with patch("main.print_header"), patch("builtins.input", return_value="q"), redirect_stdout(output):
        cli._execute_quiz_flow([decoy], "", False)
    assert "Not real forms: " + ", ".join(decoy.payload["decoys"]) in output.getvalue()


def test_counter_options_need_more_than_the_numeral(engine):
    """Another counter's reading of the same number is offered as well."""
    row = next(row for row in engine.noun_counters if row["numeral"] == "1階")
    assert {"にかい", "さんがい", "よんかい"} < set(row["distractors"])
    assert any(reading.startswith("い") for reading in row["distractors"])


def test_main_sense_comes_first(engine):
    glosses = {row["jmdict_id"]: row["meaning_en"] for row in engine.nouns_copula}
    assert glosses["1000320"].startswith("there, over there")
    for row in engine.nouns_copula:
        assert "forms" not in row


def test_copula_and_pair_cards_explain_the_answer_only_afterwards(engine):
    noun = engine.create_noun_copula_question(engine.nouns_copula[0], "plain_negative", "zh").payload
    pair = engine.create_pair_question(engine.pairs[0], "zh").payload
    for card in (noun, pair):
        assert card["hint"] == ""
        assert card["ruleExplanation"]
    assert "ではない" in noun["ruleExplanation"]


def test_pair_cards_gloss_the_verb_they_show(engine):
    for row in engine.pairs:
        for direction, side in (("to_transitive", "intransitive"), ("to_intransitive", "transitive")):
            card = engine.get_question("pair", row["id"], direction).payload
            assert card["lemma"] == row[side]["kanji"]
            assert card["meaning_en"] == row[side]["meaning_en"]
            assert card["meaning_zh"] == (row[side].get("meaning_zh") or "")


VERB = {"type": "verb", "itemId": "1", "formKey": "te_form"}


def test_a_damaged_progress_file_is_kept_and_the_backup_restored(tmp_path):
    path = tmp_path / "progress.json"
    Storage(path).record_result(VERB, False)
    Storage(path).update_settings(language="zh")  # the first save of a session backs up the previous file
    damaged = path.read_text(encoding="utf-8")[:200]
    path.write_text(damaged, encoding="utf-8")

    storage = Storage(path)
    assert storage.notice and list(storage.active_mistakes()) == ["verb_1_te_form"]
    storage.update_settings(language="ja")
    kept = list(tmp_path.glob("progress.damaged-*.json"))
    assert [file.read_text(encoding="utf-8") for file in kept] == [damaged]
    assert list(Storage(path).active_mistakes()) == ["verb_1_te_form"]
    assert not list(tmp_path.glob("*.part"))


def test_mastery_needs_two_correct_answers_and_is_lost_on_a_mistake(tmp_path):
    storage = Storage(tmp_path / "progress.json")
    storage.record_result(VERB, True)
    assert storage.mastered_forms("1") == []
    storage.record_result(VERB, True)
    assert storage.mastered_forms("1") == ["te_form"]
    storage.record_result(VERB, False)
    assert storage.mastered_forms("1") == [] and storage.data["learning"] == {}
    assert storage.data["stats"]["forms"] == {"verb/te_form": [2, 1]}
    assert storage.accuracy() == (3, 2)


@pytest.mark.parametrize("old", [
    {"settings": {"language": "ja"}, "mastery_matrix": {"1": ["te_form"]}, "wrong_records": {}},
    {**PROGRESS_FORMAT, "version": 1, "progress": {**DEFAULT_PROGRESS, "settings": {"language": "ja"}}},
])
def test_incompatible_progress_starts_fresh_and_cannot_be_imported(tmp_path, old):
    path = tmp_path / "progress.json"
    path.write_text(json.dumps(old), encoding="utf-8")
    storage = Storage(path)
    assert storage.data == DEFAULT_PROGRESS
    assert "Incompatible" in storage.notice
    with pytest.raises(ValueError, match="Incompatible"):
        storage.import_file(path)
    storage.update_settings(language="zh")
    assert Storage(path).settings["language"] == "zh"


def test_web_backup_round_trip_keeps_web_settings(tmp_path):
    backup = {**PROGRESS_FORMAT, "progress": {**DEFAULT_PROGRESS,
        "settings": {"language": "ja", "selectedLevels": ["N5", "N4"], "currentLevel": "N5", "theme": "dark"},
        "masteryMatrix": {}, "wrongRecords": {}}}
    source, target = tmp_path / "web.json", tmp_path / "out.json"
    source.write_text(json.dumps(backup), encoding="utf-8")
    storage = Storage(tmp_path / "progress.json")
    storage.import_file(source)
    storage.export_file(target)
    saved = parse_progress(target.read_text(encoding="utf-8"))
    assert saved["settings"]["theme"] == "dark" and saved["settings"]["selectedLevels"] == ["N5", "N4"]
    with pytest.raises(FileExistsError):
        storage.export_file(target)
    source.write_text('{"format": "something-else"}', encoding="utf-8")
    with pytest.raises(ValueError):
        storage.import_file(source)


def test_invalid_custom_settings_are_repaired():
    def load(**settings):
        saved = {**DEFAULT_PROGRESS, "settings": settings}
        return parse_progress(json.dumps({**PROGRESS_FORMAT, "progress": saved}))["settings"]

    defaults = DEFAULT_PROGRESS["settings"]["customForms"]
    assert load(customForms=["verb/te_form"], customKind="pair") == DEFAULT_PROGRESS["settings"]
    chosen = load(customKind="adjective", customForms={"verb": {"from": ["te_form", 3, "te_form"], "to": "all"}, "x": {}})
    assert chosen["customKind"] == "adjective"
    assert chosen["customForms"] == {**defaults, "verb": {"from": ["te_form"], "to": defaults["verb"]["to"]}}


@pytest.mark.parametrize("target,preferred,actual", [
    ("polite_nonpast", "masu", "dictionary"),
    ("dictionary", "dict", "polite_nonpast"),
    ("te_form", "masu", "polite_nonpast"),
])
def test_verb_review_and_redraw_keep_target_without_showing_answer(engine, target, preferred, actual):
    verb = engine.verbs[0]
    meta = {"type": "verb", "itemId": verb["id"], "formKey": target}
    question, = engine.create_wrong_book_batch({"mistake": {"meta": meta}}, reference_form=preferred)
    for q in (question, engine.redraw(question, reference_form=preferred)):
        assert q.review_key == "mistake" and q.payload["meta"]["formKey"] == target
        assert q.payload["startForm"] == actual
        assert q.payload["lemma"] == verb["forms"][actual]
        assert q.payload["lemma"] not in q.display_cards
        assert q.target_word == verb["forms"][target] and q.display_cards.count(q.target_word) == 1


def test_cli_review_repeats_a_mistake_until_it_is_resolved(tmp_path):
    storage = Storage(tmp_path / "progress.json")
    with patch("main.Storage", return_value=storage):
        cli = VerbsHelperCLI(seed=0)
    card = cli.engine.draw_practice_batch("polite", "N5", 1, seed=0)[0].payload
    storage.record_result(card["meta"] | {"type": "verb"}, False)
    with patch("main.print_header"), patch("builtins.input", return_value=card["correctAnswer"]), \
            redirect_stdout(StringIO()):
        cli.start_wrong_book_session()
    assert storage.active_mistakes() == {}


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
