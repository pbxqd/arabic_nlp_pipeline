"""
extractors/field_extractors.py
===============================
طبقة الاستخراج — Field Extractors

كل دالة مستقلة، تأخذ:
  - tokens     : قائمة نصوص الكلمات
  - text       : النص المعالَج الكامل
  - words_info : قائمة قواميس من Stanza (أو فارغة)
  - morph_list : قائمة تحليلات CAMeL (أو فارغة)

وتعيد القيمة المستخرجة أو None.
"""

from __future__ import annotations

import re
import logging
from typing import Optional

from ..core.lexicon import (
    NEGATION_PARTICLES, NEG_PAST, NEG_FUTURE, FUTURE_MARKERS,
    QUESTION_PARTICLES, MODALITY_MAP, CONDITION_MARKERS, REASON_MARKERS,
    PURPOSE_MARKERS, MANNER_WORDS, EMPHASIS_WORDS, CERTAINTY_MAP,
    EMOTION_MAP, DEMONSTRATIVES, QUANTITY_WORDS, ARABIC_NUMBERS,
    PRONOUN_MAP, LOC_PREPOSITIONS, DEST_PREPOSITIONS, SOURCE_PREPOSITIONS,
    TIME_NOUNS, DURATION_MARKERS, FREQUENCY_WORDS, ASPECT_MARKERS,
    VOCATIVE_PARTICLES, NOT_IMPERATIVE, URGENCY_WORDS,
)

logger = logging.getLogger(__name__)

NUMBER_RE = re.compile(r'^\d+$|^[٠-٩]+$')


# ══════════════════════════════════════════════════════════════════
#  Helper: parse Stanza feats string
# ══════════════════════════════════════════════════════════════════

def _parse_feats(feats_str: str) -> dict[str, str]:
    if not feats_str or feats_str == "_":
        return {}
    return {
        p.split("=")[0]: p.split("=")[1]
        for p in feats_str.split("|") if "=" in p
    }


# ══════════════════════════════════════════════════════════════════
#  Polarity & Mode
# ══════════════════════════════════════════════════════════════════

def extract_negation(tokens: list[str], **_) -> Optional[str]:
    for t in tokens:
        if t in NEGATION_PARTICLES:
            return t
    return None


def extract_question(tokens: list[str], text: str, **_) -> Optional[str]:
    if tokens and tokens[0] in QUESTION_PARTICLES:
        return tokens[0]
    if text.strip().endswith("?") or text.strip().endswith("؟"):
        return "؟"
    return None


def extract_sentence_type(tokens: list[str], text: str, **_) -> str:
    if not tokens:
        return "خبر"
    t0 = tokens[0]
    stripped = text.strip()

    if t0 in QUESTION_PARTICLES or stripped.endswith("?") or stripped.endswith("؟"):
        return "سؤال"
    if t0 in VOCATIVE_PARTICLES:
        return "نداء"
    if t0 == "لا" and len(tokens) > 1:
        return "نهي"
    if t0 not in NOT_IMPERATIVE:
        if re.match(r'^(اذ|اذه|اجل|اكت|اخر|اقر|اقب|افع|اكت|اجل)', t0):
            return "أمر"
    return "خبر"


def extract_modality(tokens: list[str], **_) -> Optional[str]:
    for t in tokens:
        if t in MODALITY_MAP:
            return MODALITY_MAP[t]
    return None


def extract_certainty(tokens: list[str], text: str, **_) -> Optional[str]:
    for phrase, val in CERTAINTY_MAP.items():
        if phrase in text:
            return val
    for t in tokens:
        if t in CERTAINTY_MAP:
            return CERTAINTY_MAP[t]
    return None


def extract_emphasis(tokens: list[str], **_) -> Optional[str]:
    for t in tokens:
        if t in EMPHASIS_WORDS:
            return t
    return None


# ══════════════════════════════════════════════════════════════════
#  Verb & Tense
# ══════════════════════════════════════════════════════════════════

def extract_tense(
    tokens: list[str],
    words_info: list[dict] = None,
    morph_list: list[dict] = None,
    **_
) -> str:
    # أولوية: أدوات النفي والمستقبل من السياق
    for t in tokens:
        if t in NEG_PAST:    return "ماضٍ (منفي)"
        if t in NEG_FUTURE:  return "مستقبل (منفي)"
        if t in FUTURE_MARKERS: return "مستقبل"

    # من Stanza feats
    if words_info:
        for w in words_info:
            if w.get("deprel") == "root" and w.get("upos") in ("VERB", "AUX"):
                feats = _parse_feats(w.get("feats", ""))
                tense = feats.get("Tense", "")
                asp   = feats.get("Aspect", "")
                mood  = feats.get("Mood", "")
                if tense == "Past"  or asp == "Perf":  return "ماضٍ"
                if tense == "Pres"  or asp == "Imp":
                    return "مستقبل" if mood == "Sub" else "حاضر"

    # من CAMeL morph
    if morph_list:
        for m in morph_list:
            if m and m.get("pos") == "verb":
                asp  = m.get("aspect", "")
                mood = m.get("mood", "")
                if asp == "P": return "ماضٍ"
                if asp == "I":
                    return "مستقبل" if mood == "S" else "حاضر"

    return "حاضر"


def extract_aspect(
    tokens: list[str],
    words_info: list[dict] = None,
    morph_list: list[dict] = None,
    **_
) -> Optional[str]:
    for t in tokens:
        if t in ASPECT_MARKERS:
            return ASPECT_MARKERS[t]

    if words_info:
        for w in words_info:
            if w.get("upos") in ("VERB", "AUX"):
                feats = _parse_feats(w.get("feats", ""))
                asp = feats.get("Aspect", "")
                if asp == "Perf": return "مكتمل"
                if asp == "Imp":  return "مستمر"

    if morph_list:
        for m in morph_list:
            if m and m.get("pos") == "verb":
                asp = m.get("aspect", "")
                if asp == "P": return "مكتمل"
                if asp == "I": return "مستمر"

    return None


# ══════════════════════════════════════════════════════════════════
#  Core Roles — Subject, Action, Object
# ══════════════════════════════════════════════════════════════════

def extract_subject(
    tokens: list[str],
    words_info: list[dict] = None,
    morph_list: list[dict] = None,
    **_
) -> Optional[str]:
    # 1. من Stanza dep=nsubj
    if words_info:
        word_by_id = {w["id"]: w for w in words_info}
        for w in words_info:
            if w.get("deprel") in ("nsubj", "nsubj:pass"):
                return w["text"]

    # 2. ضمير منفصل في القائمة
    for t in tokens:
        if t in PRONOUN_MAP:
            return t

    # 3. من ضمير الفعل المتصل (Stanza feats)
    if words_info:
        for w in words_info:
            if w.get("deprel") == "root" and w.get("upos") in ("VERB", "AUX"):
                feats = _parse_feats(w.get("feats", ""))
                per = feats.get("Person", "")
                num = feats.get("Number", "")
                gen = feats.get("Gender", "")
                if per == "1": return "أنا" if num == "Sing" else "نحن"
                if per == "2": return "أنت" if gen == "Masc" else "أنتِ"
                if per == "3": return "هو"  if gen == "Masc" else "هي"

    # 4. من CAMeL morph
    if morph_list:
        for m in morph_list:
            if m and m.get("pos") == "verb":
                per = m.get("per", "")
                num = m.get("num", "")
                gen = m.get("gen", "")
                if per == "1": return "أنا" if num == "s" else "نحن"
                if per == "2": return "أنت" if gen == "m" else "أنتِ"
                if per == "3": return "هو"  if gen == "m" else "هي"

    return None


def extract_action(
    tokens: list[str],
    words_info: list[dict] = None,
    morph_list: list[dict] = None,
    **_
) -> Optional[str]:
    # 1. من Stanza dep=root + VERB
    if words_info:
        for w in words_info:
            if w.get("deprel") == "root" and w.get("upos") in ("VERB", "AUX"):
                return w.get("lemma") or w["text"]

    # 2. من CAMeL morph — أول فعل
    if morph_list and tokens:
        for tok, m in zip(tokens, morph_list):
            if m and m.get("pos") == "verb":
                return m.get("lex") or tok

    # 3. أول كلمة تبدأ بيت/ت/أ/ن (فعل مضارع نمطي)
    for t in tokens:
        if (t.startswith(("ي", "ت", "أ", "ن")) and
                t not in PRONOUN_MAP and
                t not in NEGATION_PARTICLES and
                len(t) > 2):
            return t

    return None


def extract_objects(
    tokens: list[str],
    words_info: list[dict] = None,
    morph_list: list[dict] = None,
    **_
) -> tuple[Optional[str], Optional[str]]:
    """يعيد (object, second_object)"""
    obj_list: list[str] = []

    # من Stanza dep=obj / iobj
    if words_info:
        for w in words_info:
            dep = w.get("deprel", "")
            if dep == "obj":
                obj_list.insert(0, w["text"])
            elif dep in ("iobj", "obj:indirect"):
                obj_list.append(w["text"])

    obj      = obj_list[0] if len(obj_list) > 0 else None
    sec_obj  = obj_list[1] if len(obj_list) > 1 else None
    return obj, sec_obj


# ══════════════════════════════════════════════════════════════════
#  Location
# ══════════════════════════════════════════════════════════════════

def _extract_location_by_preps(
    tokens: list[str],
    prep_set: set[str],
    words_info: list[dict] = None,
) -> Optional[str]:
    """
    يستخرج الاسم الذي يلي حرف جر من prep_set.
    يستخدم Stanza dep=case أولاً، ثم linear scan.
    """
    # من Stanza
    if words_info:
        word_by_id = {w["id"]: w for w in words_info}
        added: set[int] = set()
        found: list[str] = []
        for w in words_info:
            if w.get("deprel") == "case" and w["text"] in prep_set:
                head = word_by_id.get(w["head"])
                if head and head["id"] not in added:
                    if head["text"] not in TIME_NOUNS:
                        found.append(head["text"])
                        added.add(head["id"])
        if found:
            return " ".join(found)

    # Linear scan كـ fallback
    parts: list[str] = []
    skip_next = False
    for i, t in enumerate(tokens):
        if skip_next:
            skip_next = False
            continue
        if t in prep_set:
            nxt = tokens[i + 1] if i + 1 < len(tokens) else None
            if nxt and nxt not in TIME_NOUNS and nxt not in NEGATION_PARTICLES:
                parts.append(nxt)
            skip_next = True
    return " ".join(parts) or None


def extract_location(tokens, words_info=None, **_) -> Optional[str]:
    return _extract_location_by_preps(tokens, LOC_PREPOSITIONS, words_info)


def extract_destination(tokens, words_info=None, **_) -> Optional[str]:
    return _extract_location_by_preps(tokens, DEST_PREPOSITIONS, words_info)


def extract_source_location(tokens, words_info=None, **_) -> Optional[str]:
    return _extract_location_by_preps(tokens, SOURCE_PREPOSITIONS, words_info)


# ══════════════════════════════════════════════════════════════════
#  Time / Duration / Frequency
# ══════════════════════════════════════════════════════════════════

def extract_time(tokens: list[str], **_) -> Optional[str]:
    found = [t for t in tokens if t in TIME_NOUNS]
    return " ".join(found) or None


def extract_duration(text: str, **_) -> Optional[str]:
    for marker in DURATION_MARKERS:
        if marker in text:
            idx = text.index(marker)
            return text[idx: idx + 30].strip()
    return None


def extract_frequency(tokens: list[str], **_) -> Optional[str]:
    found = [t for t in tokens if t in FREQUENCY_WORDS]
    return " ".join(found) or None


# ══════════════════════════════════════════════════════════════════
#  Clauses — Condition, Reason, Purpose
# ══════════════════════════════════════════════════════════════════

def _extract_clause(text: str, markers: list[str], max_len: int = 60) -> Optional[str]:
    for m in markers:
        if m in text:
            idx = text.index(m)
            return text[idx: idx + max_len].strip()
    return None


def extract_condition(text: str, **_) -> Optional[str]:
    return _extract_clause(text, CONDITION_MARKERS, 60)


def extract_reason(text: str, **_) -> Optional[str]:
    return _extract_clause(text, REASON_MARKERS, 70)


def extract_purpose(text: str, **_) -> Optional[str]:
    return _extract_clause(text, PURPOSE_MARKERS, 60)


# ══════════════════════════════════════════════════════════════════
#  Modifiers
# ══════════════════════════════════════════════════════════════════

def extract_manner(tokens: list[str], **_) -> Optional[str]:
    found = [t for t in tokens if t in MANNER_WORDS]
    return "، ".join(found) or None


def extract_emotion(tokens: list[str], **_) -> Optional[str]:
    return next((EMOTION_MAP[t] for t in tokens if t in EMOTION_MAP), None)


def extract_demonstrative(tokens: list[str], **_) -> Optional[str]:
    return next((t for t in tokens if t in DEMONSTRATIVES), None)


def extract_quantity(tokens: list[str], **_) -> Optional[str]:
    found = [t for t in tokens if t in QUANTITY_WORDS or NUMBER_RE.match(t)]
    return "، ".join(found) or None


def extract_number(tokens: list[str], **_) -> Optional[str]:
    found = [t for t in tokens
             if NUMBER_RE.match(t) or t in ARABIC_NUMBERS]
    return "، ".join(found) or None


def extract_modifier(tokens: list[str], **_) -> Optional[str]:
    from ..core.lexicon import MODALITY_MAP
    for t in tokens:
        if t in MODALITY_MAP:
            return t
    return None


# ══════════════════════════════════════════════════════════════════
#  Grammatical Features
# ══════════════════════════════════════════════════════════════════

def extract_person_gender_plurality(
    tokens: list[str],
    words_info: list[dict] = None,
    morph_list: list[dict] = None,
    **_
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """يعيد (person, gender, plurality)"""

    # 1. ضمير منفصل
    for t in tokens:
        if t in PRONOUN_MAP:
            p = PRONOUN_MAP[t]
            return p["person"], p["gender"], p["plurality"]

    # 2. من Stanza feats للفعل الجذر
    if words_info:
        for w in words_info:
            if w.get("deprel") == "root" and w.get("upos") in ("VERB", "AUX"):
                feats = _parse_feats(w.get("feats", ""))
                per_map = {"1": "متكلم", "2": "مخاطب", "3": "غائب"}
                gen_map = {"Masc": "مذكر", "Fem": "مؤنث"}
                num_map = {"Sing": "مفرد", "Dual": "مثنى", "Plur": "جمع"}
                per = per_map.get(feats.get("Person", ""), None)
                gen = gen_map.get(feats.get("Gender", ""), None)
                num = num_map.get(feats.get("Number", ""), None)
                return per, gen, num

    # 3. من CAMeL
    if morph_list:
        for m in morph_list:
            if m and m.get("pos") == "verb":
                per_map = {"1": "متكلم", "2": "مخاطب", "3": "غائب"}
                gen_map = {"m": "مذكر", "f": "مؤنث"}
                num_map = {"s": "مفرد", "d": "مثنى", "p": "جمع"}
                per = per_map.get(m.get("per", ""), None)
                gen = gen_map.get(m.get("gen", ""), None)
                num = num_map.get(m.get("num", ""), None)
                return per, gen, num

    return None, None, None


def extract_possession(
    tokens: list[str],
    morph_list: list[dict] = None,
    **_
) -> Optional[str]:
    """يستخرج الملكية من اللواحق الضمائرية"""
    if morph_list:
        for tok, m in zip(tokens, morph_list or []):
            if m:
                enc = m.get("enc0", "")  # ضمير متصل بالاسم
                if enc and enc not in ("0", "", "NONE"):
                    return f"{tok} (ملكية: {enc})"
    # Fallback: كشف لاحقة ه/ها/هم/هن/ي/ك بعد اسم
    poss_map = {"ه": "مذكر غائب", "ها": "مؤنث غائبة", "هم": "جمع",
                "ي":  "متكلم", "ك": "مخاطب"}
    for t in tokens:
        for suffix, label in poss_map.items():
            if t.endswith(suffix) and len(t) > len(suffix) + 1:
                return f"{t} (ضمير: {label})"
    return None


# ══════════════════════════════════════════════════════════════════
#  Topic
# ══════════════════════════════════════════════════════════════════

def extract_topic(
    subject: Optional[str],
    action:  Optional[str],
    obj:     Optional[str],
    **_
) -> Optional[str]:
    parts = [p for p in [subject, action, obj] if p]
    return " + ".join(parts) if parts else None
