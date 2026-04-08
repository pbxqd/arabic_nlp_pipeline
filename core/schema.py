"""
core/schema.py
==============
الإطار الدلالي الداخلي — Internal Representation Schema

كل حقل Optional[str] بدلاً من bool لأن الـ JSON النهائي يحتاج قيماً نصية
قابلة للتفسير مباشرةً من نظام لغة الإشارة.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class InternalRepresentation:
    """
    الإطار الدلالي الكامل لجملة عربية واحدة.
    يُخرَج كـ JSON لنظام لغة الإشارة.
    """

    # ── Meta ─────────────────────────────────────────────────
    text_raw:        str            = ""   # النص الأصلي كما أُدخل
    text_normalized: str            = ""   # نص منظَّف بدون تشكيل

    # ── Core Roles ───────────────────────────────────────────
    subject:         Optional[str]  = None  # الفاعل
    action:          Optional[str]  = None  # الفعل (lemma)
    object:          Optional[str]  = None  # المفعول به الأول
    second_object:   Optional[str]  = None  # المفعول به الثاني / غير المباشر

    # ── Location ─────────────────────────────────────────────
    location:        Optional[str]  = None  # المكان العام
    source_location: Optional[str]  = None  # من أين (من / مِن)
    destination:     Optional[str]  = None  # إلى أين (إلى / نحو)

    # ── Time ─────────────────────────────────────────────────
    time:            Optional[str]  = None  # الوقت (اليوم / أمس ...)
    duration:        Optional[str]  = None  # المدة (لمدة / طوال ...)
    frequency:       Optional[str]  = None  # التكرار (دائماً / أحياناً ...)

    # ── Verbal Features ──────────────────────────────────────
    tense:           Optional[str]  = None  # الزمن: ماضٍ / حاضر / مستقبل
    aspect:          Optional[str]  = None  # الجانب: مكتمل / مستمر / متكرر

    # ── Polarity & Mode ──────────────────────────────────────
    negation:        Optional[str]  = None  # أداة النفي إن وُجدت
    question:        Optional[str]  = None  # أداة الاستفهام إن وُجدت
    sentence_type:   Optional[str]  = None  # خبر/سؤال/أمر/نهي/نداء/منع
    modality:        Optional[str]  = None  # قدرة/رغبة/وجوب/إمكانية/إذن
    certainty:       Optional[str]  = None  # ربما/يقيناً/على الأرجح
    emphasis:        Optional[str]  = None  # أداة التوكيد إن وُجدت

    # ── Modifiers ────────────────────────────────────────────
    modifier:        Optional[str]  = None  # معدِّل الحدث
    manner:          Optional[str]  = None  # طريقة الحدث (بسرعة ...)
    condition:       Optional[str]  = None  # الشرط (إذا / لو ...)
    reason:          Optional[str]  = None  # السبب (لأن / بسبب ...)
    purpose:         Optional[str]  = None  # الغرض (لكي / من أجل ...)

    # ── Grammatical Features ─────────────────────────────────
    person:          Optional[str]  = None  # الشخص: متكلم/مخاطب/غائب
    gender:          Optional[str]  = None  # الجنس: مذكر/مؤنث
    plurality:       Optional[str]  = None  # العدد: مفرد/مثنى/جمع
    possession:      Optional[str]  = None  # الملكية (كتابه / بيتها ...)

    # ── Reference & Discourse ────────────────────────────────
    demonstrative:   Optional[str]  = None  # اسم الإشارة (هذا / تلك ...)
    quantity:        Optional[str]  = None  # الكمية أو العدد
    number:          Optional[str]  = None  # الرقم الصريح
    topic:           Optional[str]  = None  # موضوع الجملة

    # ── Pragmatics ───────────────────────────────────────────
    emotion:         Optional[str]  = None  # العاطفة (خوف/سعادة/غضب)

    # ── Pipeline Meta ────────────────────────────────────────
    tools_used:      list           = field(default_factory=list)
    warnings:        list           = field(default_factory=list)

    # ─────────────────────────────────────────────────────────

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)

    def to_sign_language_dict(self) -> dict:
        """
        يُخرج فقط الحقول الدلالية (بدون meta) للاستخدام في نظام لغة الإشارة.
        """
        exclude = {"text_raw", "text_normalized", "tools_used", "warnings"}
        return {k: v for k, v in asdict(self).items()
                if k not in exclude and v is not None}
