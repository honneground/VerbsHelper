# -*- coding: utf-8 -*-
"""
Japanese Verb, Adjective & Noun Inflection Practice (VerbsHelper) - Interactive CLI
Supports English (default), Simplified Chinese (zh), and Japanese (ja).
"""

import os
import sys
import time
import argparse
from typing import Dict, Any

from constants import PRACTICE_MODES
from storage import Storage
from game_engine import GameEngine, askable_targets, includes_all_levels
from i18n import t

# Enable ANSI escape color sequences on Windows
if sys.platform == "win32":
    os.system("")


class Color:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def print_header(title: str):
    clear_screen()
    width = 72
    print(f"{Color.CYAN}{'=' * width}{Color.RESET}")
    print(f"{Color.BOLD}{Color.WHITE}{title.center(width)}{Color.RESET}")
    print(f"{Color.CYAN}{'=' * width}{Color.RESET}\n")


def _loc(lang: str, en_text: str, zh_text: str, ja_text: str) -> str:
    if lang == "zh":
        return zh_text
    if lang == "ja":
        return ja_text
    return en_text


# Other questions shown before an open mistake comes back in the same review.
REVIEW_GAP = 3


class VerbsHelperCLI:
    def __init__(self, cli_lang: str = None, seed=None, levels=None, reference_form=None, options_count=None):
        self.storage = Storage()
        self.engine = GameEngine()
        self.seed = seed
        self.levels = levels
        self.reference_form = reference_form
        self.options_count = options_count

        if cli_lang:
            self.storage.update_settings(language=cli_lang)

    @property
    def lang(self) -> str:
        return self.storage.settings.get("language", "en")

    @property
    def active_reference_form(self):
        return self.reference_form or self.storage.settings["referenceForm"]

    @property
    def active_levels(self):
        return self.levels or self.storage.settings["selectedLevels"]

    def run(self):
        if self.storage.notice:
            print(f"{Color.YELLOW}{self.storage.notice}{Color.RESET}")
            input(t("press_enter_menu", self.lang))
        mode_shortcuts = {
            "1": "polite",
            "2": "plain",
            "3": "syntax",
            "4": "transitive_intransitive",
            "5": "adjective",
            "6": "mixed",
            "7": "noun_copula",
            "8": "noun_particles",
            "9": "noun_counters",
        }

        while True:
            lang = self.lang
            print_header(t("title", lang))

            settings = self.storage.settings
            levels = self.active_levels
            full_pool = includes_all_levels(levels)
            cur_lvl = "ALL" if full_pool else "+".join(levels)
            include_ungraded = settings["includeUngraded"]

            def matches_level(row):
                level = row["level"]
                return (full_pool or level in levels) and (include_ungraded or level != "ungraded")

            lvl_verbs = [v for v in self.engine.verbs if matches_level(v)]
            lvl_adjs = [a for a in self.engine.adjectives if matches_level(a)]
            lvl_nouns = [n for n in self.engine.nouns_copula if matches_level(n)]

            active_wrongs = self.storage.active_mistakes()

            lbl_lvl = t("cur_level", lang)
            lbl_v = t("verbs", lang)
            lbl_adj = t("adjs", lang)
            lbl_noun = t("nouns", lang)
            lbl_batch = t("batch", lang)
            lbl_per_session = t("per_session", lang)
            lbl_active_wrongs = t("active_wrongs", lang)
            lbl_pending = t("pending", lang)

            print(
                f"  {Color.BOLD}🎯 {lbl_lvl}{Color.RESET}: {Color.CYAN}{cur_lvl}{Color.RESET} "
                f"({len(lvl_verbs)} {lbl_v} · {len(lvl_adjs)} {lbl_adj} · {len(lvl_nouns)} {lbl_noun}) | "
                f"{Color.BOLD}{lbl_batch}{Color.RESET}: {settings['batchSize']} {lbl_per_session}"
            )
            print(
                f"  {Color.BOLD}📌 {lbl_active_wrongs}{Color.RESET}: "
                f"{Color.YELLOW if active_wrongs else Color.DIM}{len(active_wrongs)} {lbl_pending}{Color.RESET}\n"
            )

            print(f"  {Color.BOLD}【{t('sec_modes', lang)}】{Color.RESET}")
            print(f"  {Color.CYAN}[1]{Color.RESET} {t('mode_polite', lang)}")
            print(f"  {Color.CYAN}[2]{Color.RESET} {t('mode_plain', lang)}")
            print(f"  {Color.CYAN}[3]{Color.RESET} {t('mode_syntax', lang)}")
            print(f"  {Color.CYAN}[4]{Color.RESET} {t('mode_pairs', lang)}")
            print(f"  {Color.CYAN}[5]{Color.RESET} {t('mode_adj', lang)}")
            print(f"  {Color.CYAN}[6]{Color.RESET} {t('mode_mixed', lang)}")
            print(f"  {Color.CYAN}[7]{Color.RESET} {t('mode_noun_copula', lang)}")
            print(f"  {Color.CYAN}[8]{Color.RESET} {t('mode_noun_particles', lang)}")
            print(f"  {Color.CYAN}[9]{Color.RESET} {t('mode_noun_counters', lang)}")
            print(f"  {Color.CYAN}[C]{Color.RESET} {t('mode_custom', lang)}\n")

            print(f"  {Color.BOLD}【{t('sec_mgmt', lang)}】{Color.RESET}")
            wrong_note = f"({len(active_wrongs)} {lbl_pending})"
            print(f"  {Color.CYAN}[W]{Color.RESET} {t('opt_wrong', lang)} {Color.YELLOW if active_wrongs else Color.DIM}{wrong_note}{Color.RESET}")
            print(f"  {Color.CYAN}[D]{Color.RESET} {t('opt_stats', lang)}")
            print(f"  {Color.CYAN}[S]{Color.RESET} {t('opt_settings', lang)}")
            print(f"  {Color.CYAN}[L]{Color.RESET} {t('quick_level_title', lang).split(':')[0]}")
            print(f"  {Color.CYAN}[0]{Color.RESET} {t('opt_exit', lang)}\n")

            choice = input(f"{Color.BOLD}{t('prompt_action', lang)}{Color.RESET}").strip().lower()

            if choice == "l":
                self.handle_quick_level_switch()
            elif choice in mode_shortcuts:
                self.start_practice(mode_id=mode_shortcuts[choice])
            elif choice == "c":
                self.show_custom_screen()
            elif choice == "w":
                self.start_wrong_book_session()
            elif choice == "d":
                self.show_progress_screen()
            elif choice == "s":
                self.show_settings_screen()
            elif choice == "0":
                print(f"\n{Color.GREEN}{t('bye', lang)}{Color.RESET}\n")
                break

    def handle_quick_level_switch(self):
        lang = self.lang
        print(f"\n  {Color.CYAN}{t('quick_level_title', lang)}{Color.RESET}", end="")
        lv_opt = input().strip()
        lvl_map = {"1": "N5", "2": "N4", "3": "N3", "4": "N2", "5": "N1", "6": "ALL"}
        if lv_opt in lvl_map:
            new_lvl = lvl_map[lv_opt]
            self.storage.set_level(new_lvl)
            print(f"  {Color.GREEN}✔ {t('level_switched', lang)}: {new_lvl}!{Color.RESET}")
            time.sleep(0.8)

    def show_custom_screen(self):
        """Choose a type of word with its start and target forms, then practise them."""
        kinds = dict(zip("van", self.engine.bank["customForms"]))
        warning = ""
        while True:
            lang = self.lang
            settings = self.storage.settings
            kind, selected = settings["customKind"], settings["customForms"]
            choices = self.engine.bank["customForms"][kind]
            print_header(t("mode_custom", lang))
            names = {
                "verb": _loc(lang, "Verbs", "动词", "動詞"),
                "adjective": _loc(lang, "Adjectives", "形容词", "形容詞"),
                "noun_copula": _loc(lang, "Nouns", "名词", "名詞"),
            }
            print("  " + "   ".join(
                f"{f'{Color.GREEN}✔{Color.RESET}' if name == kind else ' '} "
                f"{Color.CYAN}[{key.upper()}]{Color.RESET} {names[name]}" for key, name in kinds.items()) + "\n")
            rows = []
            for side, title in (
                ("from", _loc(lang, "From (the form shown)", "起点（题目中给出的形）", "元の形（問題に表示する形）")),
                ("to", _loc(lang, "To (the form to choose)", "目标（需要选出的形）", "目標の形（答えとして選ぶ形）")),
            ):
                print(f"  {Color.BOLD}【{title}】{Color.RESET}")
                for forms in choices[side]:
                    rows.append((side, forms[0]))
                    mark = f"{Color.GREEN}✔{Color.RESET}" if forms[0] in selected[kind][side] else " "
                    name = self.engine.form_label(kind, forms[0], lang)
                    print(f"  {mark} {Color.CYAN}[{len(rows)}]{Color.RESET} {name}")
            if warning:
                print(f"\n{Color.YELLOW}{warning}{Color.RESET}")
                warning = ""
            prompt = _loc(
                lang,
                "Numbers to switch forms on or off (e.g. 1 3 5), V/A/N for the word type, Enter to start, 0 to go back: ",
                "输入编号切换变形（如 1 3 5），V/A/N 切换词类，回车开始练习，0 返回: ",
                "番号で活用形を切り替え（例: 1 3 5）、V/A/N で品詞を選択、Enter で開始、0 で戻る: ",
            )
            reply = input(f"\n{Color.BOLD}{prompt}{Color.RESET}").lower().replace(",", " ").split()
            if reply == ["0"]:
                return
            if not reply:
                if askable_targets(choices, selected[kind]):
                    self.start_practice("custom")
                    return
                warning = _loc(
                    lang,
                    "Choose a starting form and a target that differs from it.",
                    "请选择起点，以及与起点不同的目标。",
                    "元の形と、それと異なる目標の形を選んでください。",
                )
                continue
            if len(reply) == 1 and reply[0] in kinds:
                self.storage.update_settings(customKind=kinds[reply[0]])
                continue
            switched = {rows[int(number) - 1] for number in reply if number.isdecimal() and 0 < int(number) <= len(rows)}
            self.storage.update_settings(customForms={**selected, kind: {
                side: [form for row_side, form in rows
                       if row_side == side and (form in selected[kind][side]) != ((side, form) in switched)]
                for side in ("from", "to")}})

    def start_practice(self, mode_id: str):
        lang = self.lang
        settings = self.storage.settings
        self.storage.update_settings(activeMode=mode_id)

        mode_meta = PRACTICE_MODES.get(mode_id, {})
        mode_titles = {
            "polite": t("mode_polite", lang),
            "plain": t("mode_plain", lang),
            "syntax": t("mode_syntax", lang),
            "transitive_intransitive": t("mode_pairs", lang),
            "adjective": t("mode_adj", lang),
            "mixed": t("mode_mixed", lang),
            "noun_copula": t("mode_noun_copula", lang),
            "noun_particles": t("mode_noun_particles", lang),
            "noun_counters": t("mode_noun_counters", lang),
            "custom": t("mode_custom", lang),
        }
        mode_title = mode_titles.get(mode_id, mode_meta.get("name", mode_id))

        questions = self.engine.draw_practice_batch(
            mode_id=mode_id,
            level=self.active_levels,
            batch_size=settings["batchSize"],
            reference_form=self.active_reference_form,
            lang=lang,
            options_count=self.options_count,
            seed=self.seed,
            include_ungraded=settings["includeUngraded"],
            allow_decoys=settings["allowDecoys"],
            custom={"kind": settings["customKind"], **settings["customForms"][settings["customKind"]]},
        )

        if not questions:
            empty_msg = _loc(
                lang,
                "No questions match your practice settings. Check the levels and the ungraded option.",
                "当前设置下没有可练习的题目。请检查练习等级和未分级开关。",
                "設定に該当する問題がありません。レベルと未設定の項目を含める設定を確認してください。",
            )
            print(f"\n{Color.YELLOW}{empty_msg}{Color.RESET}")
            input(f"\n{t('press_enter_menu', lang)}")
            return

        self._execute_quiz_flow(questions, mode_title=mode_title, is_wrong_mode=False)

    def start_wrong_book_session(self):
        lang = self.lang
        wrongs = self.storage.active_mistakes()
        if not wrongs:
            no_wrong_msg = _loc(
                lang,
                "✨ Awesome! No active mistakes pending review!",
                "✨ 太棒了！当前没有任何未消错题！",
                "✨ 素晴らしい！復習待ちの誤答はありません！",
            )
            print(f"\n{Color.GREEN}{no_wrong_msg}{Color.RESET}")
            input(f"\n{t('press_enter_menu', lang)}")
            return

        ref_form = self.active_reference_form
        questions = self.engine.create_wrong_book_batch(
            wrongs, lang, ref_form, self.options_count, allow_decoys=self.storage.settings["allowDecoys"])

        if not questions:
            cleared_msg = _loc(
                lang,
                "[Notice] Mistake records are empty.",
                "[提示] 错题数据已清空。",
                "[お知らせ] 誤答記録が空です。",
            )
            print(f"\n{Color.YELLOW}{cleared_msg}{Color.RESET}")
            input(f"\n{t('press_enter_menu', lang)}")
            return

        title_wrong = _loc(
            lang,
            f"📝 {t('opt_wrong', lang)} (2 streaks to resolve)",
            f"📝 {t('opt_wrong', lang)} (连续对2次彻底消题)",
            f"📝 {t('opt_wrong', lang)} (2回連続正解で解除)",
        )
        self._execute_quiz_flow(questions, mode_title=title_wrong, is_wrong_mode=True)

    def _print_meaning_lines(self, item: Dict[str, Any], lang: str):
        if lang == "zh":
            zh_m = item.get("meaning_zh", "")
            en_m = item.get("meaning_en", "")
            main_m = zh_m or en_m
            if main_m:
                print(f"  {Color.BOLD}{t('meaning', lang)}{Color.RESET}:  {Color.WHITE}{main_m}{Color.RESET}")
            if zh_m and en_m:
                print(f"         {Color.DIM}{en_m}{Color.RESET}")
        elif lang == "ja":
            # Japanese mode strictly displays meaning_ja if present; never falls back to Chinese
            ja_m = item.get("meaning_ja", "")
            if ja_m:
                print(f"  {Color.BOLD}{t('meaning', lang)}{Color.RESET}:  {Color.WHITE}{ja_m}{Color.RESET}")
        else:
            en_m = item.get("meaning_en", "")
            if en_m:
                print(f"  {Color.BOLD}{t('meaning', lang)}{Color.RESET}:  {Color.WHITE}{en_m}{Color.RESET}")

    def _execute_quiz_flow(self, questions, mode_title: str, is_wrong_mode: bool):
        lang = self.lang
        queue = list(questions)
        correct_count = 0
        idx = 0

        while queue:
            q = queue.pop(0)
            idx += 1
            total_q = idx + len(queue)
            counter_label = _loc(lang, f"[{idx}/{total_q}]", f"【第 {idx}/{total_q} 题】", f"[{idx}/{total_q}]")
            print_header(f"{mode_title} {counter_label}")

            card = q.payload
            kind = card["type"]
            meta = {"type": kind, **card["meta"]}
            is_pair = kind == "pair"
            label = _loc(lang, "Source Verb", "原动词", "元の動詞") if is_pair else t("base_word", lang)
            if card["startFormLabel"] and (is_wrong_mode or meta.get("startKey")):
                label = card["startFormLabel"]
            reading = card["reading"]
            reading_part = (
                f" 【{reading}】"
                if card["behavior"]["showFurigana"] and reading and reading != card["lemma"]
                else ""
            )
            level = card["level"]
            if level == "ungraded":
                level = _loc(lang, "Ungraded", "未分级", "級未設定")
            print(f"  {Color.BOLD}{label}{Color.RESET}:  {Color.CYAN}{card['lemma']}{Color.RESET}{reading_part} ({level})")
            if card["behavior"]["showCategorySubtitle"] and reading:
                print(f"  {Color.DIM}{reading}{Color.RESET}")
            if card["classLabel"]:
                print(f"  {Color.BOLD}{t('type_pos', lang)}{Color.RESET}:  {Color.DIM}{card['classLabel']}{Color.RESET}")
            self._print_meaning_lines(card, lang)
            print(f"\n  🎯 {Color.BOLD}{t('target_prompt', lang)}{Color.RESET}:  {Color.YELLOW}{Color.BOLD}▶ {card['promptFormLabel']} ◀{Color.RESET}\n")

            cards = q.display_cards
            for r_start in range(0, len(cards), 2):
                c1 = f"  {Color.CYAN}[{r_start + 1}]{Color.RESET} {Color.BOLD}{cards[r_start]:<18}{Color.RESET}"
                c2 = f"  {Color.CYAN}[{r_start + 2}]{Color.RESET} {Color.BOLD}{cards[r_start + 1]:<18}{Color.RESET}" if r_start + 1 < len(cards) else ""
                print(f"{c1}    {c2}")
            print()

            tip_str = _loc(
                lang,
                "(Tip: 'q' to skip/view rule)",
                "(提示: 输入 'q' 跳过查看解析)",
                "(ヒント: 'q' でスキップして解説を見る)",
            )
            print(f"  {Color.DIM}{tip_str}{Color.RESET}")
            if kind == "noun_particle":
                hint_tip = _loc(lang, "Enter '?' for a hint.", "输入 '?' 查看提示。", "'?' でヒントを表示。")
                print(f"  {Color.DIM}{hint_tip}{Color.RESET}")

            while True:
                user_raw = input(f"  {Color.GREEN}➤ {t('your_answer', lang)}: {Color.RESET}").strip()
                if kind == "noun_particle" and user_raw == "?":
                    print(f"  💡 {card['hint']}")
                    continue
                if user_raw.lower() == "q":
                    skip_msg = _loc(lang, "⏭️  Question skipped.", "⏭️  已跳过本题。", "⏭️  スキップしました。")
                    print(f"\n  {Color.RED}{skip_msg}{Color.RESET}")
                    is_correct = False
                    break

                if not user_raw:
                    empty_warn = _loc(
                        lang,
                        "Input cannot be empty. Please enter card number or text.",
                        "输入不能为空，请输入卡片编号或答案。",
                        "入力が空です。番号または活用形を入力してください。",
                    )
                    print(f"  ⚠️  {Color.YELLOW}{empty_warn}{Color.RESET}")
                    continue

                is_correct = q.check_answer(user_raw)
                break

            streak, resolved = self.storage.record_result(meta, is_correct, is_wrong_mode)
            if is_wrong_mode and not resolved:
                # Ask an open mistake again after a few other questions, until it is resolved.
                queue.insert(REVIEW_GAP, self.engine.redraw(
                    q, lang, self.active_reference_form, self.options_count,
                    allow_decoys=self.storage.settings["allowDecoys"]))

            answer = q.target_word
            if card["targetReading"]:
                answer += f" 【{card['targetReading']}】"
            if is_correct:
                correct_count += 1
                print(f"\n  {Color.GREEN}{Color.BOLD}🎉 {t('pair_correct' if is_pair else 'correct', lang)}: {answer}{Color.RESET}")

                if is_wrong_mode:
                    if resolved:
                        print(f"  🔥 {Color.CYAN}{t('resolved_notice', lang)}{Color.RESET}")
                    else:
                        streak_tip = _loc(
                            lang,
                            "(1 more streak needed to resolve)",
                            "(再答对 1 次即消题)",
                            "(あと1回連続正解で解除)",
                        )
                        print(f"  ✨ {t('streak_status', lang)}: {Color.YELLOW}{streak}/2{Color.RESET} {streak_tip}")
            else:
                print(f"\n  {Color.RED}{Color.BOLD}❌ {t('mistake', lang)}{Color.RESET}")
                print(f"  📖 {Color.BOLD}{t('pair_target' if is_pair else 'correct_form', lang)}: {Color.GREEN}{Color.BOLD}{answer}{Color.RESET}")

            if q.rule_text:
                rule_label = (_loc(lang, "Particle usage", "助词用法", "助詞の用法")
                              if kind == "noun_particle" else t("rule_analysis", lang))
                print(f"  💡 {Color.BOLD}{rule_label}: {Color.WHITE}{q.rule_text}{Color.RESET}")
            if card["decoys"]:
                decoy_label = _loc(lang, "Not real forms", "不存在的变形", "実在しない形")
                print(f"  🚫 {Color.DIM}{decoy_label}: {_loc(lang, ', ', '、', '、').join(card['decoys'])}{Color.RESET}")
            if not is_correct:
                print(f"  📌 {Color.YELLOW}{t('recorded_mistake', lang)}{Color.RESET}")

            if queue:
                stop_tip = _loc(lang, " (0 = stop)", "（输入 0 结束）", "（0 で終了）") if is_wrong_mode else ""
                reply = input(f"\n{Color.DIM}{t('press_enter_next', lang)}{stop_tip}{Color.RESET}")
                if is_wrong_mode and reply.strip() == "0":
                    break

        print_header(f"🏁 {t('summary_title', lang)}")
        acc = int((correct_count / idx) * 100) if idx else 0
        print(f"  {Color.BOLD}{t('total_questions', lang)}{Color.RESET}: {idx}")
        print(f"  {Color.BOLD}{t('accuracy', lang)}{Color.RESET}: {Color.GREEN if acc >= 80 else Color.YELLOW}{acc}%{Color.RESET} ({correct_count}/{idx})")
        saved_msg = _loc(
            lang,
            "Progress & mistakes saved automatically to local storage.",
            "进度与错题档案已自动保存到本地。",
            "進捗と誤答記録はローカルに自動保存されました。",
        )
        print(f"  {Color.BOLD}{saved_msg}{Color.RESET}\n")
        input(t("press_enter_menu", lang))

    def show_progress_screen(self):
        lang = self.lang
        print_header(f"📈 {t('dashboard_title', lang)}")
        active_levels = self.active_levels

        levels = ["N5", "N4", "N3", "N2", "N1"]
        print(f"  {t('col_level', lang):<8} {t('col_verbs', lang):<10} {t('col_adjs', lang):<12} {t('col_nouns', lang):<10} {t('col_total', lang)}")
        print(f"  {'-' * 58}")

        for lvl in levels:
            v_cnt = len([v for v in self.engine.verbs if v["level"] == lvl])
            a_cnt = len([a for a in self.engine.adjectives if a["level"] == lvl])
            n_cnt = len([n for n in self.engine.nouns_copula if n["level"] == lvl])
            active_tag = _loc(lang, "ACTIVE", "当前", "選択中")
            curr_mark = f"{Color.GREEN}◀ {Color.BOLD}{active_tag}{Color.RESET}" if lvl in active_levels else ""
            print(f"  {lvl:<8} {v_cnt:<10} {a_cnt:<12} {n_cnt:<10} {v_cnt + a_cnt + n_cnt:<8} {curr_mark}")

        print(f"\n  🔄 {t('pair_lib_summary', lang)}: {len(self.engine.pairs)} pairs")
        print(
            f"  📛 {t('noun_lib_summary', lang)}: "
            f"Copula {len(self.engine.nouns_copula)} · Particles {len(self.engine.noun_particles)} · Counters {len(self.engine.noun_counters)}"
        )
        total_vocab = (
            len(self.engine.verbs)
            + len(self.engine.adjectives)
            + len(self.engine.nouns_copula)
            + len(self.engine.noun_particles)
            + len(self.engine.noun_counters)
        )
        print(f"  📚 {t('total_lib_summary', lang)}: {total_vocab} items")

        answered, correct = self.storage.accuracy()
        if answered:
            print(f"  🎯 {t('accuracy', lang)}: {round(100 * correct / answered)}% ({correct}/{answered})")
        mastered = sum(map(len, self.storage.data["masteryMatrix"].values()))
        print(f"  ✅ {_loc(lang, 'Verb forms mastered', '已掌握动词形态', '習得した動詞活用形')}: {mastered}")
        wrongs = self.storage.active_mistakes()
        print(f"  📌 {t('active_wrongs', lang)}: {len(wrongs)} {t('pending', lang)}\n")

        print(f"  {Color.CYAN}[1]{Color.RESET} {t('reset_mastery_btn', lang)}")
        print(f"  {Color.CYAN}[2]{Color.RESET} {t('clear_wrongs_btn', lang)}")
        print(f"  {Color.CYAN}[0]{Color.RESET} {t('back_menu_btn', lang)}\n")

        prompt_sub = _loc(lang, "Select action: ", "请选择操作: ", "操作を選択: ")
        sub = input(f"{Color.BOLD}{prompt_sub}{Color.RESET}").strip()
        if sub == "1":
            confirm_q = _loc(lang, "Reset all mastery progress? (y/N): ", "确定要重置所有掌握度进度吗？(y/N): ", "習得度データをリセットしますか？(y/N): ")
            if input(f"{Color.RED}{confirm_q}{Color.RESET}").lower() == "y":
                self.storage.reset_mastery()
                print(f"{Color.GREEN}{_loc(lang, 'Mastery progress reset.', '掌握度已重置。', 'リセットしました。')}{Color.RESET}")
                time.sleep(1)
        elif sub == "2":
            confirm_q = _loc(lang, "Clear all active mistake records? (y/N): ", "确定要清空全部错题集吗？(y/N): ", "誤答記録をすべて消去しますか？(y/N): ")
            if input(f"{Color.RED}{confirm_q}{Color.RESET}").lower() == "y":
                self.storage.clear_mistakes()
                print(f"{Color.GREEN}{_loc(lang, 'Mistake records cleared.', '错题集已清空。', '誤答記録を消去しました。')}{Color.RESET}")
                time.sleep(1)

    def show_settings_screen(self):
        while True:
            lang = self.lang
            print_header(f"⚙️  {t('settings_title', lang)}")
            settings = self.storage.settings

            lang_labels = {"en": "English (en)", "zh": "简体中文 (zh)", "ja": "日本語 (ja)"}
            lang_desc = lang_labels.get(settings.get("language", "en"), "English (en)")
            ungraded_label = _loc(lang, "Include ungraded items", "练习包含未分级条目", "級未設定の項目を含める")
            ungraded_state = (_loc(lang, "On", "开启", "オン") if settings["includeUngraded"]
                              else _loc(lang, "Off", "关闭", "オフ"))

            print(f"  {Color.BOLD}{t('set_level', lang)}{Color.RESET}: {Color.CYAN}{'+'.join(settings['selectedLevels'])}{Color.RESET}")
            print(f"  {Color.BOLD}{t('set_batch', lang)}{Color.RESET}: {Color.CYAN}{settings['batchSize']}{Color.RESET}")
            print(f"  {Color.BOLD}{t('set_lang', lang)}{Color.RESET}: {Color.CYAN}{lang_desc}{Color.RESET}")
            decoys_label = _loc(lang, "Allow made-up answers", "允许出现误导选项", "実在しない形を選択肢に含める")
            decoys_state = (_loc(lang, "On", "开启", "オン") if settings["allowDecoys"]
                            else _loc(lang, "Off", "关闭", "オフ"))
            print(f"  {Color.BOLD}{ungraded_label}{Color.RESET}: {Color.CYAN}{ungraded_state}{Color.RESET}")
            print(f"  {Color.BOLD}{decoys_label}{Color.RESET}: {Color.CYAN}{decoys_state}{Color.RESET}\n")

            print(f"  {Color.CYAN}[1]{Color.RESET} {t('opt_switch_lvl', lang)}")
            print(f"  {Color.CYAN}[2]{Color.RESET} {t('opt_switch_batch', lang)}")
            print(f"  {Color.CYAN}[3]{Color.RESET} {t('opt_switch_lang', lang)}")
            print(f"  {Color.CYAN}[4]{Color.RESET} {ungraded_label}")
            print(f"  {Color.CYAN}[5]{Color.RESET} {decoys_label}")
            print(f"  {Color.CYAN}[0]{Color.RESET} {t('back_menu_btn', lang)}\n")

            choice = input(f"{Color.BOLD}Select [0-5]: {Color.RESET}").strip()
            if choice == "1":
                prompt_lvl = _loc(
                    lang,
                    "Select level: [1] N5  [2] N4  [3] N3  [4] N2  [5] N1  [6] ALL: ",
                    "可选等级: [1] N5  [2] N4  [3] N3  [4] N2  [5] N1  [6] 全部(ALL): ",
                    "レベル選択: [1] N5  [2] N4  [3] N3  [4] N2  [5] N1  [6] すべて(ALL): ",
                )
                lv_opt = input(prompt_lvl).strip()
                lvl_map = {"1": "N5", "2": "N4", "3": "N3", "4": "N2", "5": "N1", "6": "ALL"}
                if lv_opt in lvl_map:
                    self.storage.set_level(lvl_map[lv_opt])
                    print(f"{Color.GREEN}✔ Level set to {lvl_map[lv_opt]}!{Color.RESET}")
                    time.sleep(0.8)
            elif choice == "2":
                prompt_batch = _loc(
                    lang,
                    "Select batch size: [1] 5  [2] 10  [3] 20  [4] 30: ",
                    "可选题量: [1] 5 题  [2] 10 题  [3] 20 题  [4] 30 题: ",
                    "問題数: [1] 5問  [2] 10問  [3] 20問  [4] 30問: ",
                )
                sz_opt = input(prompt_batch).strip()
                sz_map = {"1": 5, "2": 10, "3": 20, "4": 30}
                if sz_opt in sz_map:
                    self.storage.update_settings(batchSize=sz_map[sz_opt])
                    print(f"{Color.GREEN}✔ Batch size set to {sz_map[sz_opt]}!{Color.RESET}")
                    time.sleep(0.8)
            elif choice == "3":
                prompt_lang = "Select language: [1] English  [2] 简体中文  [3] 日本語: "
                l_opt = input(prompt_lang).strip()
                if l_opt == "1":
                    self.storage.update_settings(language="en")
                    print(f"{Color.GREEN}✔ UI Language set to English.{Color.RESET}")
                elif l_opt == "2":
                    self.storage.update_settings(language="zh")
                    print(f"{Color.GREEN}✔ 界面语言已切换为简体中文。{Color.RESET}")
                elif l_opt == "3":
                    self.storage.update_settings(language="ja")
                    print(f"{Color.GREEN}✔ 表示言語を日本語に設定しました。{Color.RESET}")
                time.sleep(0.8)
            elif choice == "4":
                self.storage.update_settings(includeUngraded=not settings["includeUngraded"])
            elif choice == "5":
                self.storage.update_settings(allowDecoys=not settings["allowDecoys"])
            elif choice == "0":
                break


def parse_args():
    parser = argparse.ArgumentParser(
        description="Japanese Verb, Adjective & Noun Inflection Practice CLI (VerbsHelper)"
    )
    parser.add_argument(
        "-l", "--lang",
        choices=["en", "zh", "ja"],
        default=None,
        help="Interface language: 'en' (English), 'zh' (Simplified Chinese), 'ja' (Japanese)"
    )
    parser.add_argument("--seed", type=int, help="Replay a practice sequence with the same unsigned 32-bit seed")
    parser.add_argument("--levels", nargs="+", choices=["N5", "N4", "N3", "N2", "N1", "ALL"],
                        help="Override the practice levels for this run")
    parser.add_argument("--reference-form", choices=["dict", "masu"], help="Override the practice prompt form")
    parser.add_argument("--options-count", type=int, help="Override the default number of answer choices")
    parser.add_argument("--import-progress", metavar="FILE",
                        help="Replace the CLI progress with a Web backup or another CLI progress file, then exit")
    parser.add_argument("--export-progress", metavar="FILE",
                        help="Write the CLI progress to a file that the Web app can import, then exit")
    args = parser.parse_args()
    if args.seed is not None and not 0 <= args.seed <= 0xFFFFFFFF:
        parser.error("--seed must be between 0 and 4294967295")
    if args.options_count is not None and args.options_count < 2:
        parser.error("--options-count must be at least 2")
    return args


if __name__ == "__main__":
    args = parse_args()
    if args.import_progress or args.export_progress:
        storage = Storage()
        try:
            if args.import_progress:
                storage.import_file(args.import_progress)
                print("Progress imported.")
            if args.export_progress:
                storage.export_file(args.export_progress)
                print("Progress exported.")
        except (OSError, ValueError) as error:
            sys.exit(f"Progress transfer failed: {error}")
        sys.exit()
    app = VerbsHelperCLI(args.lang, args.seed, args.levels, args.reference_form, args.options_count)
    try:
        app.run()
    except KeyboardInterrupt:
        print("\n\nProgram exited.")
