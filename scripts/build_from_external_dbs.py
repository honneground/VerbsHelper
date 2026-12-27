# -*- coding: utf-8 -*-
"""Read Japanese definitions from the pinned Wiktionary and WordNet archives."""

import gzip
import json
import os
import re
import tarfile
import xml.etree.ElementTree as ET


ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(ROOT_DIR, "data")
SOURCES_DIR = os.path.join(DATA_DIR, "sources")

WNJA_XZ = os.path.join(SOURCES_DIR, "wnja-2.1.tar.xz")
JAWIKT_GZ = os.path.join(SOURCES_DIR, "jawiktionary-raw-wiktextract-data.jsonl.gz")

BAD_GLOSS_RE = re.compile(
    r"(の漢字表記|の仮名表記|の平仮名表記|の片仮名表記|に同じ|の旧字体|の古称|の異体字|の誤記)[。]?$"
)
REDIRECT_TARGET_RE = re.compile(
    r"^(?:[「『]?([^」』\s]+)[」』]?(?:の(?:表記ゆれ|異表記|略称?|略|略語|別表記|こと)|を参照))[。]?$"
)


def to_hiragana(text: str) -> str:
    out = []
    for ch in text:
        code = ord(ch)
        if 0x30A1 <= code <= 0x30F6:
            out.append(chr(code - 0x60))
        else:
            out.append(ch)
    return "".join(out)


def clean_ja_gloss(glosses, max_items: int = 2, max_len: int = 85) -> str:
    picked = []
    for g in glosses:
        g = re.sub(r"\s+", " ", g).strip().rstrip("。")
        if not g or g == "no-gloss":
            continue
        if BAD_GLOSS_RE.search(g) or REDIRECT_TARGET_RE.match(g):
            continue
        if g not in picked:
            picked.append(g)
        if len(picked) >= max_items or len("；".join(picked)) >= 52:
            break
    if not picked:
        return ""
    res = "；".join(picked)
    if len(res) > max_len:
        res = res[: max_len - 1].rstrip("；、 ") + "…"
    return res if res.endswith("…") else res + "。"


def load_jawiktionary():
    print("3/4 Loading Japanese Wiktionary (Wiktextract)...")
    by_pos = {}      # (word, pos) -> [gloss]
    by_word = {}     # word -> [(pos, [gloss])]
    redirects = {}   # word -> target_word

    with gzip.open(JAWIKT_GZ, "rt", encoding="utf-8") as f:
        for line in f:
            obj = json.loads(line)
            if obj.get("lang_code") != "ja":
                continue
            w = (obj.get("word") or "").strip()
            pos = (obj.get("pos") or "").strip()
            if not w or pos in ("character", "hanzi", "kanji", "symbol", "letter", "punctuation"):
                continue

            glosses = []
            for s in obj.get("senses", []):
                tags = s.get("tags", [])
                if "no-gloss" in tags:
                    continue
                for g in s.get("glosses", []):
                    g = re.sub(r"\s+", " ", g).strip()
                    if not g or g == "no-gloss" or BAD_GLOSS_RE.search(g):
                        continue
                    m = REDIRECT_TARGET_RE.match(g)
                    if m:
                        redirects.setdefault(w, m.group(1))
                        continue
                    if "form-of" in tags or "alt-of" in tags:
                        continue
                    glosses.append(g)

            if glosses:
                by_pos.setdefault((w, pos), []).extend(glosses)
                by_word.setdefault(w, []).append((pos, glosses))
                # Index explicit kanji / canonical forms declared in Wiktionary's forms table
                # so kana-headword entries like たべる(食べる) and いる(炒る) map directly by kanji!
                for fm in obj.get("forms") or []:
                    ftags = set(fm.get("tags") or [])
                    fstr = (fm.get("form") or "").strip()
                    if fstr and ("kanji" in ftags or "canonical" in ftags):
                        by_pos.setdefault((fstr, pos), []).extend(glosses)
                        by_word.setdefault(fstr, []).append((pos, glosses))

    print(f"    Loaded {len(by_word):,} unique Japanese Wiktionary entries (+{len(redirects):,} redirects).")
    return by_pos, by_word, redirects


def load_wnja():
    print("4/4 Loading Japanese WordNet 2.1...")
    synset_def = {}
    word_synsets = {}
    with tarfile.open(WNJA_XZ, "r:xz") as tf:
        f = tf.extractfile("wnja/wnja-2.1.xml")
        for _, elem in ET.iterparse(f, events=("end",)):
            if elem.tag == "Synset":
                sid = elem.attrib.get("id")
                for child in elem:
                    if child.tag == "Definition" and child.text and child.text.strip():
                        synset_def[sid] = child.text.strip()
                elem.clear()
            elif elem.tag == "LexicalEntry":
                lemma_el = elem.find("Lemma")
                written = lemma_el.attrib.get("writtenForm", "") if lemma_el is not None else ""
                forms = [written] + [fe.attrib.get("writtenForm", "") for fe in elem.findall("Form")]
                senses = [se.attrib.get("synset") for se in elem.findall("Sense")]
                for fm in forms:
                    if fm:
                        word_synsets.setdefault(fm, []).extend(senses)
                elem.clear()
    print(f"    Loaded {len(synset_def):,} WNJA synset definitions.")
    return synset_def, word_synsets


def _expand_redirect_keys(keys, redirects):
    out = []
    for k in keys:
        if not k:
            continue
        if k not in out:
            out.append(k)
        hk = to_hiragana(k)
        if hk not in out:
            out.append(hk)
        for src_k in (k, hk):
            if src_k in redirects and redirects[src_k] not in out:
                out.append(redirects[src_k])
    return out


def _lookup_wikt(keys, preferred_poses, wikt_pos, wikt_any):
    for pos in preferred_poses:
        for k in keys:
            if (k, pos) in wikt_pos:
                txt = clean_ja_gloss(wikt_pos[(k, pos)])
                if txt:
                    return txt, "jawiktionary"
    for k in keys:
        if k in wikt_any:
            _, glosses = wikt_any[k][0]
            txt = clean_ja_gloss(glosses)
            if txt:
                return txt, "jawiktionary"
    return "", ""


def _lookup_wn(keys, wn_defs, wn_words):
    for k in keys:
        for sid in wn_words.get(k, []):
            if sid in wn_defs:
                txt = clean_ja_gloss([wn_defs[sid]])
                if txt:
                    return txt, "wnja-2.1"
    return "", ""


def resolve_meaning_ja(
    kanji_keys,
    kana_keys,
    prefer_kana_first,
    preferred_poses,
    wikt_pos,
    wikt_any,
    wikt_redirects,
    wn_defs,
    wn_words,
):
    kj_exp = _expand_redirect_keys(kanji_keys, wikt_redirects)
    kn_exp = _expand_redirect_keys(kana_keys, wikt_redirects)

    if prefer_kana_first:
        search_stages = [
            ("wikt", kn_exp + kj_exp),
            ("wn", kn_exp + kj_exp),
        ]
    else:
        # Strict kanji-first across BOTH Wiktionary and WordNet before falling back to ambiguous kana readings!
        search_stages = [
            ("wikt", kj_exp),
            ("wn", kj_exp),
            ("wikt", kn_exp),
            ("wn", kn_exp),
        ]

    for stage_kind, keys in search_stages:
        if not keys:
            continue
        if stage_kind == "wikt":
            txt, src = _lookup_wikt(keys, preferred_poses, wikt_pos, wikt_any)
            if txt:
                return txt, src
        else:
            txt, src = _lookup_wn(keys, wn_defs, wn_words)
            if txt:
                return txt, src
    return "", ""
