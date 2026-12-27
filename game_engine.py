"""Load and select precompiled question cards for the Python client."""

from dataclasses import dataclass
import random

from scripts.build_question_bank import ensure_question_bank, read_rows

GRADED_LEVELS = {"N5", "N4", "N3", "N2", "N1"}


def includes_all_levels(levels):
    return "ALL" in levels or GRADED_LEVELS.issubset(levels)


def next_state(state):
    # The browser uses the same unsigned 32-bit generator and scaled index.
    return (1664525 * state + 1013904223) & 0xFFFFFFFF


def scaled(state, length):
    return (state * length) >> 32


def text_hash(text):
    value = 0x811C9DC5
    for character in text:
        value = ((value ^ ord(character)) * 0x01000193) & 0xFFFFFFFF
    return value


def draw_options(candidates, answer, count, state, decoys=()):
    """Pick distractors evenly, then put the answer at an equally likely position.

    Decoys take up to half of the wrong answers, rounded up, and are mixed in between the others.
    """
    pool = [option for option in candidates if option != answer]
    decoys = list(decoys)
    wrong = max(1, count - 1)
    options = []
    while decoys and len(options) < (wrong + 1) // 2:
        state = next_state(state)
        options.append(decoys.pop(scaled(state, len(decoys))))
    mixed = bool(options)
    while pool and len(options) < wrong:
        state = next_state(state)
        option = pool.pop(scaled(state, len(pool)))
        if mixed:
            state = next_state(state)
        options.insert(scaled(state, len(options) + 1) if mixed else len(options), option)
    state = next_state(state)
    options.insert(scaled(state, len(options) + 1), answer)
    return options


@dataclass
class QuizQuestion:
    payload: dict
    review_key: str = ""

    @property
    def target_word(self):
        return self.payload["correctAnswer"]

    @property
    def display_cards(self):
        return self.payload["options"]

    @property
    def rule_text(self):
        return self.payload["ruleExplanation"]

    def check_answer(self, raw_input):
        raw = raw_input.strip()
        if raw.isdecimal():
            index = int(raw) - 1
            if 0 <= index < len(self.display_cards):
                return self.display_cards[index] == self.target_word
        return bool(raw) and raw in (self.target_word, self.payload.get("targetReading"))


class PracticeSession:
    def __init__(self, engine, mode, levels, language, reference_form, options_count, seed, include_ungraded,
                 allow_decoys=False):
        self.engine = engine
        self.allow_decoys = allow_decoys
        self.language = language
        self.reference_form = reference_form
        self.options_count = options_count
        self.state = seed
        self.kind = mode["kind"]
        self.pool = engine.item_pool(self.kind, levels, include_ungraded)
        self.remaining = self.pool.copy()
        self.forms = mode["forms"]
        self.excluded = prompt_form(self.kind, reference_form)

    def index(self, length):
        self.state = next_state(self.state)
        return scaled(self.state, length)

    def next_question(self):
        if not self.pool:
            raise ValueError("No questions match the practice settings")
        if not self.remaining:
            self.remaining = self.pool.copy()
        index = self.index(len(self.remaining))
        item_id = self.remaining[index]
        self.remaining[index] = self.remaining[-1]
        self.remaining.pop()
        variants = self.engine.variants(self.kind, item_id)
        keys = [key for key in self.forms or variants if key in variants and key != self.excluded] or list(variants)
        key = keys[self.index(len(keys))]
        return self.engine.get_question(self.kind, item_id, key, self.language,
                                        self.reference_form, self.options_count, self.state, self.allow_decoys)


class CustomSession:
    """Asks the chosen targets equally often, whatever the number of words that have them."""

    def __init__(self, engine, selection, levels, language, reference_form, options_count, seed, include_ungraded,
                 allow_decoys=False):
        self.engine = engine
        self.arguments = language, reference_form, options_count
        self.allow_decoys = allow_decoys
        self.state = seed
        self.kind = selection["kind"]
        choices = engine.bank["customForms"][self.kind]
        self.starts = [form for forms in choices["from"] if forms[0] in selection["from"] for form in forms]
        targets = [{"forms": forms, "pool": []} for forms in choices["to"] if forms[0] in selection["to"]]
        for item_id in engine.item_pool(self.kind, levels, include_ungraded) if self.starts and targets else ():
            variants = engine.variants(self.kind, item_id)
            for target in targets:
                if self.usable_starts(item_id, variants, target["forms"]):
                    target["pool"].append(item_id)
        self.targets = [{**target, "remaining": target["pool"].copy()} for target in targets if target["pool"]]
        self.pool = [item_id for target in self.targets for item_id in target["pool"]]

    def usable_starts(self, item_id, variants, forms):
        """The chosen starts that lead to the target without already showing it."""
        key = next((form for form in forms if form in variants), None)
        return [start for start in self.starts if key and self.engine.can_start(self.kind, item_id, variants, key, start)]

    def index(self, length):
        self.state = next_state(self.state)
        return scaled(self.state, length)

    def next_question(self):
        if not self.targets:
            raise ValueError("No questions match the practice settings")
        target = self.targets[self.index(len(self.targets))]
        remaining = target["remaining"]
        if not remaining:
            remaining.extend(target["pool"])
        index = self.index(len(remaining))
        item_id = remaining[index]
        remaining[index] = remaining[-1]
        remaining.pop()
        variants = self.engine.variants(self.kind, item_id)
        starts = self.usable_starts(item_id, variants, target["forms"])
        start = starts[self.index(len(starts))]
        key = next(form for form in target["forms"] if form in variants)
        return self.engine.get_question(self.kind, item_id, key, *self.arguments, self.state, self.allow_decoys, start)


def askable_targets(choices, selection):
    """The chosen targets that differ from at least one chosen start."""
    starts = [forms[0] for forms in choices["from"] if forms[0] in selection["from"]]
    return [forms[0] for forms in choices["to"]
            if forms[0] in selection["to"] and any(start != forms[0] for start in starts)]


def prompt_form(kind, reference_form):
    """The form that the fixed modes show, and therefore never ask for."""
    return "polite_nonpast" if kind == "verb" and is_masu(reference_form) else "dictionary"


def start_form(kind, variants, key, reference_form):
    """The form on a card without a chosen start: the preferred one, unless that is the answer."""
    if kind == "noun_copula":
        return "noun"
    if kind not in ("verb", "adjective"):
        return None
    preferred = prompt_form(kind, reference_form)
    if key != preferred:
        return preferred
    if key != "dictionary":
        return "dictionary"
    # The い-adjectives have no polite form of their own.
    return "polite_nonpast" if "polite_nonpast" in variants else "past"


def word_form(item, variants, form):
    """The word in one of its forms and the reading, or None when the word lacks the form."""
    lemma, reading = item["lemma"], item["reading"]
    if form in ("dictionary", "noun"):
        return lemma, reading
    if form not in variants:
        return None
    text = variants[form]["answer"]
    # The kana that the lemma shares with the end of its reading are the part that inflects.
    shared = 0
    while shared < min(len(lemma), len(reading)) and lemma[-1 - shared] == reading[-1 - shared]:
        shared += 1
    stem = lemma[:len(lemma) - shared]
    if not text.startswith(stem):
        return text, text
    return text, reading[:len(reading) - shared] + text[len(stem):]


def is_masu(reference_form):
    return reference_form in ("masu", "polite_nonpast")


class GameEngine:
    def __init__(self):
        self.bank = ensure_question_bank()
        rows = read_rows()
        for name, items in (
            ("verbs", rows["verb"]), ("adjectives", rows["adjective"]), ("pairs", rows["pair"]),
            ("nouns_copula", rows["noun_copula"]), ("noun_particles", rows["noun_particle"]),
            ("noun_counters", rows["noun_counter"]),
        ):
            setattr(self, name, items)
            setattr(self, name + "_map", {item["id"]: item for item in items})

    def item_pool(self, kind, levels, include_ungraded):
        rows, order = self.bank["items"][kind], self.bank["order"][kind]
        levels = [levels] if isinstance(levels, str) else levels
        full_pool = includes_all_levels(levels)
        eligible = order if include_ungraded else [key for key in order if rows[key]["level"] != "ungraded"]
        return [key for key in eligible if full_pool or rows[key]["level"] in levels] or eligible

    def decoys(self, kind, item, variant_key):
        """Made-up forms of a word for one target form."""
        key = item.get("decoys") or self.bank["templates"].get(kind, {}).get("decoys")
        patterns = self.bank["decoys"].get(kind, {}).get(key, {}).get(variant_key, [])
        texts = [item["lemma"][:len(item["lemma"]) - cut] + ending for cut, ending in patterns]
        return [text for text in texts if text not in item.get("realForms", ())]

    def variants(self, kind, item_id):
        item = self.bank["items"][kind][item_id]
        if "variants" in item:
            return item["variants"]
        template = self.bank["templates"][kind]
        forms = {key: item["lemma"] + form["suffix"] for key, form in template["variants"].items()}
        options = list(forms.values())
        return {key: {**form, "classLabel": template["classLabel"], "answer": forms[key], "options": options}
                for key, form in template["variants"].items()}

    def form_label(self, kind, form, lang):
        return self.bank["formLabels"][f"{kind}/{form}"][{"en": 0, "zh": 1, "ja": 2}.get(lang, 0)]

    def can_start(self, kind, item_id, variants, key, start):
        """Whether a card can show the start form and ask for the target without giving it away."""
        shown = word_form(self.bank["items"][kind][item_id], variants, start)
        return start != key and shown is not None and shown[0] != variants[key]["answer"]

    def get_question(self, kind, item_id, variant_key=None, lang="en", reference_form="dict", options_count=None,
                     seed=0, allow_decoys=False, chosen_start=None):
        item = self.bank["items"][kind][item_id]
        variants = self.variants(kind, item_id)
        if not variant_key:
            variant_key = next(iter(variants))
        variant = variants[variant_key]
        language_index = {"en": 0, "zh": 1, "ja": 2}.get(lang, 0)
        texts = self.bank["texts"]

        def localized(value):
            return (texts[value] if isinstance(value, int) else value)[language_index]

        data = item | variant
        # A review keeps its original target even if the learner changed the prompt setting.
        start = chosen_start or start_form(kind, variants, variant_key, reference_form)
        if start:
            lemma, reading = word_form(item, variants, start)
        else:
            lemma = data["lemma"]
            reading = localized(data["readingText"]) if "readingText" in data else data["reading"]
        start_label = self.form_label(kind, start, lang) if start else ""
        behavior = self.bank["behaviors"][kind]
        count = behavior["defaultOptionsCount"] if options_count is None else options_count
        answer = variant["answer"]
        card_id = "/".join(filter(None, (kind, item_id, variant_key, start)))
        candidates = [option for option in data["options"] if option != lemma]
        decoys = self.decoys(kind, item, variant_key) if allow_decoys else []
        options = draw_options(candidates, answer, count, text_hash(card_id) ^ seed, decoys)

        meta = {"itemId": item_id}
        if kind == "pair":
            meta.update(pairId=item_id, direction=variant_key)
        elif kind in ("verb", "adjective", "noun_copula"):
            meta["formKey"] = variant_key
        if chosen_start:
            meta["startKey"] = chosen_start

        hint = localized(variant["rule"])
        explanation = localized(variant["explanation"]) if "explanation" in variant else hint
        if kind in ("verb", "adjective") and start != "dictionary":
            rules = self.bank["startRules"]
            if variant_key != "dictionary":
                hint = explanation = rules["fromDictionary"][language_index].format(word=item["lemma"], rule=hint)
            elif kind == "adjective" or not start.startswith("polite"):
                # The rule of the start names the ending of the answer, so it is not a hint.
                hint, explanation = "", rules["toDictionary"][language_index].format(
                    start=start_label, rule=localized(variants[start]["rule"]))
        return QuizQuestion({
            "id": card_id, "type": kind, "lemma": lemma, "reading": reading,
            "startForm": start, "startFormLabel": start_label,
            "level": item["level"], "classLabel": localized(data["classLabel"]),
            "meaning_en": data["meaning_en"], "meaning_zh": data["meaning_zh"], "meaning_ja": data["meaning_ja"],
            "promptFormLabel": localized(variant["label"]), "options": options, "correctAnswer": answer,
            "decoys": [option for option in options if option in decoys],
            "targetReading": variant.get("targetReading", ""),
            "hint": hint,
            "ruleExplanation": explanation,
            "behavior": behavior, "meta": meta,
        })

    def create_verb_question(self, verb, form_key, lang="en", reference_form="dict", options_count=None):
        return self.get_question("verb", verb["id"], form_key, lang, reference_form, options_count)

    def create_adjective_question(self, adj, lang="en", options_count=None):
        return self.get_question("adjective", adj["id"], lang=lang, options_count=options_count)

    def create_pair_question(self, pair, lang="en", options_count=None):
        return self.get_question("pair", pair["id"], lang=lang, options_count=options_count)

    def create_noun_copula_question(self, noun, form_key=None, lang="en", options_count=None):
        return self.get_question("noun_copula", noun["id"], form_key, lang, options_count=options_count)

    def create_noun_particle_question(self, item, lang="en", options_count=None):
        return self.get_question("noun_particle", item["id"], lang=lang, options_count=options_count)

    def create_noun_counter_question(self, item, lang="en", options_count=None):
        return self.get_question("noun_counter", item["id"], lang=lang, options_count=options_count)

    def create_session(self, mode_id, levels, lang="en", reference_form="dict", options_count=None, seed=None,
                       include_ungraded=True, allow_decoys=False, custom=None):
        modes = self.bank["modes"]
        seed = random.getrandbits(32) if seed is None else seed
        if mode_id == "custom":
            return CustomSession(self, custom, levels, lang, reference_form, options_count, seed,
                                 include_ungraded, allow_decoys)
        return PracticeSession(self, modes.get(mode_id, modes["polite"]), levels, lang,
                               reference_form, options_count, seed, include_ungraded, allow_decoys)

    def draw_practice_batch(self, mode_id, level, batch_size, reference_form="dict", lang="en",
                            options_count=None, seed=None, include_ungraded=True, allow_decoys=False,
                            custom=None):
        session = self.create_session(mode_id, level, lang, reference_form, options_count, seed, include_ungraded,
                                      allow_decoys, custom)
        return [session.next_question() for _ in range(min(batch_size, len(session.pool)))]

    def redraw(self, question, lang="en", reference_form="dict", options_count=None, seed=None, allow_decoys=False):
        """The same question with freshly drawn options."""
        meta = question.payload["meta"]
        seed = random.getrandbits(32) if seed is None else seed
        again = self.get_question(question.payload["type"], meta["itemId"], meta.get("direction") or meta.get("formKey"),
                                  lang, reference_form, options_count, seed, allow_decoys, meta.get("startKey"))
        again.review_key = question.review_key
        return again

    def create_wrong_book_batch(self, records, lang="en", reference_form="dict", options_count=None, seed=None,
                                allow_decoys=False):
        seed = random.getrandbits(32) if seed is None else seed
        questions = []
        for key, record in records.items():
            meta = record.get("meta")
            if record.get("isResolved") or not meta or meta["type"] not in self.bank["items"]:
                continue
            kind, item_id = meta["type"], meta["itemId"]
            if item_id not in self.bank["items"][kind]:
                continue
            form = meta.get("direction") if kind == "pair" else meta.get("formKey")
            if form and form not in self.variants(kind, item_id):
                continue
            start = meta.get("startKey")
            if start and not (form and self.can_start(kind, item_id, self.variants(kind, item_id), form, start)):
                start = None
            question = self.get_question(kind, item_id, form, lang, reference_form, options_count, seed, allow_decoys,
                                         start)
            question.review_key = key
            questions.append(question)
        return questions
