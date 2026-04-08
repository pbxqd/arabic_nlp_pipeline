"""
core/pipeline.py
================
الأنبوب الرئيسي — Main Pipeline Orchestrator

يُنسِّق بين:
  1. ArabicNormalizer   — تنظيف وتوحيد النص
  2. ToolRegistry       — Stanza + CAMeL
  3. field_extractors   — استخراج كل الحقول
  4. InternalRepresentation — تجميع المخرجات
"""

from __future__ import annotations

import logging
import time
from typing import Optional

from .schema     import InternalRepresentation
from .normalizer import ArabicNormalizer
from ..tools.tool_registry import ToolRegistry
from ..extractors.field_extractors import (
    extract_negation, extract_question, extract_sentence_type,
    extract_modality, extract_certainty, extract_emphasis,
    extract_tense, extract_aspect,
    extract_subject, extract_action, extract_objects,
    extract_location, extract_destination, extract_source_location,
    extract_time, extract_duration, extract_frequency,
    extract_condition, extract_reason, extract_purpose,
    extract_manner, extract_emotion, extract_demonstrative,
    extract_quantity, extract_number, extract_modifier,
    extract_person_gender_plurality, extract_possession,
    extract_topic,
)

logger = logging.getLogger(__name__)


class ArabicNLPPipeline:
    """
    الأنبوب الكامل من نص عربي خام إلى InternalRepresentation.

    الاستخدام:
        pipeline = ArabicNLPPipeline()
        ir       = pipeline.process("أنا لم أذهب إلى المستشفى اليوم")
        print(ir.to_json())
    """

    def __init__(
        self,
        use_stanza:        bool = True,
        use_camel:         bool = True,
        normalize_ta:      bool = False,
        log_level:         str  = "INFO",
    ):
        logging.basicConfig(
            level=getattr(logging, log_level.upper(), logging.INFO),
            format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
            datefmt="%H:%M:%S",
        )

        self.normalizer = ArabicNormalizer(
            remove_diacritics=True,
            unify_alef=True,
            unify_ya=True,
            normalize_ta=normalize_ta,
            unify_punctuation=True,
            use_camel=use_camel,
        )

        registry = ToolRegistry.get()
        self.stanza  = registry.stanza if use_stanza else None
        self.camel   = registry.camel  if use_camel  else None
        self._tools  = registry.tools_available

        logger.info(
            f"[Pipeline] ready — tools: {', '.join(self._tools) or 'rule-based only'}"
        )

    # ── المعالجة الرئيسية ─────────────────────────────────────────

    def process(self, text: str) -> InternalRepresentation:
        """
        يعالج جملة واحدة ويعيد InternalRepresentation كاملاً.
        """
        t0 = time.perf_counter()

        ir = InternalRepresentation()
        ir.tools_used = list(self._tools)

        # ── 1. التطبيع ───────────────────────────────────────────
        ir.text_raw, ir.text_normalized = self.normalizer.normalize(text)
        norm = ir.text_normalized
        logger.debug(f"[Pipeline] normalized: {norm!r}")

        # ── 2. Stanza ────────────────────────────────────────────
        words_info: list[dict] = []
        if self.stanza and self.stanza.available:
            doc = self.stanza.parse(norm)
            if doc:
                words_info = self.stanza.get_words(doc)

        # ── 3. CAMeL tokenize + morph ────────────────────────────
        morph_list: list[Optional[dict]] = []
        tokens: list[str] = []

        if self.camel and self.camel.available:
            tokens     = self.camel.tokenize_text(norm)
            morph_list = self.camel.disambiguate(tokens)
        elif words_info:
            tokens = [w["text"] for w in words_info]
        else:
            tokens = norm.split()

        logger.debug(f"[Pipeline] tokens ({len(tokens)}): {tokens}")

        # ── 4. استخراج الحقول ────────────────────────────────────
        ctx = dict(
            tokens=tokens,
            text=norm,
            words_info=words_info,
            morph_list=morph_list,
        )

        # Polarity & Mode
        ir.negation      = extract_negation(**ctx)
        ir.question      = extract_question(**ctx)
        ir.sentence_type = extract_sentence_type(**ctx)
        ir.modality      = extract_modality(**ctx)
        ir.certainty     = extract_certainty(**ctx)
        ir.emphasis      = extract_emphasis(**ctx)

        # Verbal
        ir.tense  = extract_tense(**ctx)
        ir.aspect = extract_aspect(**ctx)

        # Core Roles
        ir.subject = extract_subject(**ctx)
        ir.action  = extract_action(**ctx)
        ir.object, ir.second_object = extract_objects(**ctx)

        # Location
        ir.location        = extract_location(**ctx)
        ir.destination     = extract_destination(**ctx)
        ir.source_location = extract_source_location(**ctx)

        # Time
        ir.time      = extract_time(**ctx)
        ir.duration  = extract_duration(text=norm)
        ir.frequency = extract_frequency(**ctx)

        # Clauses
        ir.condition = extract_condition(text=norm)
        ir.reason    = extract_reason(text=norm)
        ir.purpose   = extract_purpose(text=norm)

        # Modifiers
        ir.manner    = extract_manner(**ctx)
        ir.emotion   = extract_emotion(**ctx)
        ir.modifier  = extract_modifier(**ctx)

        # Reference
        ir.demonstrative = extract_demonstrative(**ctx)
        ir.quantity      = extract_quantity(**ctx)
        ir.number        = extract_number(**ctx)

        # Grammatical
        ir.person, ir.gender, ir.plurality = extract_person_gender_plurality(**ctx)
        ir.possession = extract_possession(**ctx)

        # Discourse
        ir.topic = extract_topic(ir.subject, ir.action, ir.object)

        elapsed = (time.perf_counter() - t0) * 1000
        logger.debug(f"[Pipeline] done in {elapsed:.1f}ms")

        return ir

    def process_batch(self, sentences: list[str]) -> list[InternalRepresentation]:
        """يعالج قائمة من الجمل"""
        return [self.process(s) for s in sentences]

    # ── عرض مقارِن بين الأداتين ──────────────────────────────────

    def compare_tools(self, text: str) -> dict:
        """
        يشغّل الأنبوب مرتين:
          - مرة بـ Stanza فقط
          - مرة بـ CAMeL فقط
        ويعيد dict يحتوي على النتيجتين والفروق.
        """
        from copy import deepcopy

        # نسخة بـ Stanza فقط
        p_stanza = ArabicNLPPipeline(use_stanza=True,  use_camel=False, log_level="WARNING")
        r_stanza = p_stanza.process(text).to_dict()

        # نسخة بـ CAMeL فقط
        p_camel  = ArabicNLPPipeline(use_stanza=False, use_camel=True,  log_level="WARNING")
        r_camel  = p_camel.process(text).to_dict()

        # الفروق
        skip = {"text_raw", "text_normalized", "tools_used", "warnings"}
        diff = {
            k: {"stanza": r_stanza[k], "camel": r_camel[k]}
            for k in r_stanza
            if k not in skip and r_stanza[k] != r_camel[k]
        }

        return {
            "input":  text,
            "stanza": r_stanza,
            "camel":  r_camel,
            "diff":   diff,
        }
