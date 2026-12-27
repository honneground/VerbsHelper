# -*- coding: utf-8 -*-
"""CLI progress file. It uses the same format as the Web app's progress backup."""

from copy import deepcopy
from datetime import date
import json
import os
from pathlib import Path
import shutil
import tempfile
import time

STORAGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "user_data")
PROGRESS_FILE = os.path.join(STORAGE_DIR, "progress.json")

PROGRESS_FORMAT = json.loads((Path(__file__).parent / "data" / "progress_format.json").read_text(encoding="utf-8"))
GRADED_LEVELS = ["N5", "N4", "N3", "N2", "N1"]
QUESTION_TYPES = {"verb", "adjective", "pair", "noun_copula", "noun_particle", "noun_counter"}
RESOLVE_STREAK = 2
MAX_DAYS = 90

DEFAULT_PROGRESS = {
    "settings": {
        "language": "en",
        "currentLevel": "N5",
        "selectedLevels": ["N5"],
        "includeUngraded": True,
        "batchSize": 10,
        "activeMode": "polite",
        "referenceForm": "dict",
        # The custom mode practises one type of word, each with its own start and target forms.
        "customKind": "verb",
        "customForms": {
            "verb": {"from": ["dictionary"], "to": ["te_form", "ta_form", "nai_form"]},
            "adjective": {"from": ["dictionary"], "to": ["te_form", "past", "negative"]},
            "noun_copula": {"from": ["noun"], "to": ["plain_nonpast", "plain_past", "plain_negative"]},
        },
        "allowDecoys": False,
    },
    # Verb forms answered correctly twice in a row, and those answered correctly once.
    "masteryMatrix": {},
    "learning": {},
    "wrongRecords": {},
    # [correct, wrong] per "type/form" and per day.
    "stats": {"forms": {}, "days": {}},
}


def record_key(meta):
    """The key under which both clients file a mistake."""
    if meta["type"] == "pair":
        return f"pair_{meta.get('pairId') or meta['itemId']}_{meta.get('direction')}"
    start = f"_{meta['startKey']}" if meta.get("startKey") else ""
    return f"{meta['type']}_{meta['itemId']}_{meta.get('formKey') or ''}{start}"


class IncompatibleProgress(ValueError):
    """A different save version cannot be used with this question bank."""


def _count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _check(progress):
    for name in ("settings", "masteryMatrix", "wrongRecords"):
        if not isinstance(progress.get(name), dict):
            raise ValueError(f"Missing {name}")
    for name in ("masteryMatrix", "learning"):
        rows = progress.get(name)
        if not isinstance(rows, dict) or not all(
            isinstance(forms, list) and all(isinstance(form, str) for form in forms) for forms in rows.values()
        ):
            raise ValueError(f"Invalid {name}")
    for key, record in progress["wrongRecords"].items():
        meta = record.get("meta") if isinstance(record, dict) else None
        if (not isinstance(meta, dict) or meta.get("type") not in QUESTION_TYPES
                or not isinstance(meta.get("itemId"), str) or record.get("recKey") != key
                or not all(_count(record.get(name)) for name in ("wrongCount", "streakCorrect", "lastUpdated"))
                or not isinstance(record.get("isResolved"), bool)):
            raise ValueError(f"Invalid mistake record {key}")
    stats = progress.get("stats")
    if not isinstance(stats, dict) or not all(
        isinstance(stats.get(name), dict) and all(
            isinstance(pair, list) and len(pair) == 2 and all(map(_count, pair))
            for pair in stats[name].values()
        ) for name in ("forms", "days")
    ):
        raise ValueError("Invalid stats")


def _custom_forms(saved):
    """The saved start and target forms, with the defaults in place of anything invalid."""
    saved = saved if isinstance(saved, dict) else {}
    result = {}
    for kind, default in DEFAULT_PROGRESS["settings"]["customForms"].items():
        chosen = saved.get(kind) if isinstance(saved.get(kind), dict) else {}
        result[kind] = {
            side: list(dict.fromkeys(form for form in chosen[side] if isinstance(form, str)))
            if isinstance(chosen.get(side), list) else forms.copy()
            for side, forms in default.items()}
    return result


def parse_progress(text):
    """Only the current progress format is accepted by both clients."""
    file = json.loads(text)
    if not isinstance(file, dict):
        raise ValueError("Not a progress file")
    if any(file.get(key) != value for key, value in PROGRESS_FORMAT.items()):
        raise IncompatibleProgress("Incompatible progress version")
    progress = file.get("progress")
    if not isinstance(progress, dict):
        raise ValueError("Not a progress file")
    _check(progress)
    settings = progress["settings"] = {**DEFAULT_PROGRESS["settings"], **progress["settings"]}
    levels = settings["selectedLevels"]
    levels = [level for level in levels if level in GRADED_LEVELS] if isinstance(levels, list) else []
    settings["selectedLevels"] = levels or (
        [settings["currentLevel"]] if settings["currentLevel"] in GRADED_LEVELS else GRADED_LEVELS.copy())
    for name, valid in (("language", ("en", "zh", "ja")), ("referenceForm", ("dict", "masu")),
                        ("customKind", tuple(DEFAULT_PROGRESS["settings"]["customForms"]))):
        if settings[name] not in valid:
            settings[name] = DEFAULT_PROGRESS["settings"][name]
    settings["customForms"] = _custom_forms(settings["customForms"])
    if not isinstance(settings["allowDecoys"], bool):
        settings["allowDecoys"] = False
    if not _count(settings["batchSize"]) or not settings["batchSize"]:
        settings["batchSize"] = DEFAULT_PROGRESS["settings"]["batchSize"]
    return progress


class Storage:
    def __init__(self, filepath=PROGRESS_FILE):
        self.path = Path(filepath)
        self.backup_path = self.path.with_name(self.path.stem + ".backup.json")
        self.notice = ""
        self._backed_up = False
        self.data = self.load()

    def load(self):
        if not self.path.exists():
            return deepcopy(DEFAULT_PROGRESS)
        try:
            return parse_progress(self.path.read_text(encoding="utf-8"))
        except IncompatibleProgress:
            self.notice = "Incompatible progress version. Starting with empty progress."
            self._backed_up = True
            return deepcopy(DEFAULT_PROGRESS)
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
        # Never write over a file that could not be read.
        damaged = self.path.with_name(f"{self.path.stem}.damaged-{time.time_ns()}.json")
        os.replace(self.path, damaged)
        try:
            restored = parse_progress(self.backup_path.read_text(encoding="utf-8"))
            self.notice = f"progress.json was damaged. Restored the last backup; the damaged file is {damaged.name}."
            return restored
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            self.notice = f"progress.json was damaged and has been kept as {damaged.name}. Starting with empty progress."
            return deepcopy(DEFAULT_PROGRESS)

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self._backed_up and self.path.exists():
            shutil.copy2(self.path, self.backup_path)
        self._backed_up = True
        file = tempfile.NamedTemporaryFile(
            "w", dir=self.path.parent, prefix=self.path.stem + ".", suffix=".part", delete=False, encoding="utf-8")
        temporary = Path(file.name)
        try:
            with file:
                json.dump({**PROGRESS_FORMAT, "progress": self.data}, file,
                          ensure_ascii=False, indent=2)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, self.path)
        finally:
            temporary.unlink(missing_ok=True)

    def import_file(self, path):
        """Replace the progress with a Web backup or another CLI file; the current file becomes the backup."""
        self.data = parse_progress(Path(path).read_text(encoding="utf-8"))
        self._backed_up = False
        self.save()

    def export_file(self, path):
        # Exclusive creation: never replace a file the user already has.
        with open(path, "x", encoding="utf-8") as file:
            json.dump({**PROGRESS_FORMAT, "progress": self.data}, file,
                      ensure_ascii=False, indent=2)

    @property
    def settings(self):
        return self.data["settings"]

    def update_settings(self, **changes):
        self.settings.update(changes)
        self.save()

    def set_level(self, level):
        self.update_settings(currentLevel=level,
                             selectedLevels=GRADED_LEVELS.copy() if level == "ALL" else [level])

    def record_result(self, meta, is_correct, is_review=False):
        """Save one answer. Returns the mistake's current streak and whether it is now resolved."""
        if meta["type"] == "verb" and meta.get("formKey"):
            self._record_form(meta["itemId"], meta["formKey"], is_correct)
        self._record_stats(meta, is_correct)
        outcome = self._record_mistake(meta, is_correct, is_review)
        self.save()
        return outcome

    def _record_form(self, item_id, form_key, is_correct):
        mastered = self.data["masteryMatrix"].setdefault(item_id, [])
        learning = self.data["learning"].setdefault(item_id, [])
        if not is_correct:
            for forms in (mastered, learning):
                if form_key in forms:
                    forms.remove(form_key)
        elif form_key in learning:
            learning.remove(form_key)
            mastered.append(form_key)
        elif form_key not in mastered:
            learning.append(form_key)
        for name in ("masteryMatrix", "learning"):
            if not self.data[name][item_id]:
                del self.data[name][item_id]

    def _record_stats(self, meta, is_correct):
        stats = self.data["stats"]
        form = f"{meta['type']}/{meta.get('formKey') or meta.get('direction') or ''}"
        for rows, key in ((stats["forms"], form), (stats["days"], date.today().isoformat())):
            rows.setdefault(key, [0, 0])[0 if is_correct else 1] += 1
        for day in sorted(stats["days"])[:-MAX_DAYS]:
            del stats["days"][day]

    def _record_mistake(self, meta, is_correct, is_review):
        key = record_key(meta)
        records = self.data["wrongRecords"]
        if is_correct:
            record = records.get(key)
            if not is_review or not record:
                return 0, False
            record["streakCorrect"] += 1
            record["isResolved"] = record["streakCorrect"] >= RESOLVE_STREAK
        else:
            record = records.setdefault(key, {"recKey": key, "wrongCount": 0, "meta": dict(meta)})
            record["wrongCount"] += 1
            record.update(streakCorrect=0, isResolved=False)
        record["lastUpdated"] = int(time.time() * 1000)
        return record["streakCorrect"], record["isResolved"]

    def mastered_forms(self, item_id):
        return self.data["masteryMatrix"].get(str(item_id), [])

    def active_mistakes(self):
        return {key: record for key, record in self.data["wrongRecords"].items() if not record["isResolved"]}

    def accuracy(self):
        """Total answers and correct answers over the recorded days."""
        correct, wrong = (sum(day[i] for day in self.data["stats"]["days"].values()) for i in (0, 1))
        return correct + wrong, correct

    def reset_mastery(self):
        self.data["masteryMatrix"] = {}
        self.data["learning"] = {}
        self.data["stats"] = {"forms": {}, "days": {}}
        self.save()

    def clear_mistakes(self):
        self.data["wrongRecords"] = {}
        self.save()
