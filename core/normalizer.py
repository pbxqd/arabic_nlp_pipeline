"""
core/normalizer.py
==================
منظِّم النص العربي — Arabic Text Normalizer

المهام:
  1. حفظ النص الأصلي في text_raw
  2. إزالة التشكيل (diacritics / tashkeel)
  3. توحيد أشكال الألف
  4. إزالة التطويل (tatweel)
  5. تنظيف المسافات والترقيم
  6. توحيد علامات الترقيم العربية ↔ اللاتينية

تستخدم CAMeL Tools إذا كانت متاحة، وتعود لـ regex إذا لم تكن.
"""

from __future__ import annotations

import re
import unicodedata
import logging
from typing import Tuple

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════
#  Tashkeel (diacritics) Unicode ranges
# ══════════════════════════════════════════════════════════════════

# كل علامات التشكيل العربية في Unicode
TASHKEEL_PATTERN = re.compile(
    r'[\u0610-\u061A'   # Arabic Extended
    r'\u064B-\u065F'   # Fathah, Dammah, Kasrah, Tanween, Shadda, Sukun, ...
    r'\u0670'          # Superscript Alef
    r'\u06D6-\u06DC'   # Arabic small high ...
    r'\u06DF-\u06E4'   # Arabic small ...
    r'\u06E7\u06E8'    # Arabic small high ...
    r'\u06EA-\u06ED'   # Arabic small ...
    r']'
)

# التطويل (ـــ)
TATWEEL_PATTERN = re.compile(r'\u0640+')

# مسافات متعددة
MULTI_SPACE = re.compile(r'\s+')

# توحيد الألف (أإآ → ا)
ALEF_PATTERN    = re.compile(r'[أإآٱ]')

# توحيد الياء (ى → ي)
ALEF_MAQSURA    = re.compile(r'ى(?=[^ًٌٍَُِّْ]|$)')

# توحيد التاء المربوطة (ة → ه) — اختياري، معطَّل افتراضياً
TA_MARBUTA      = re.compile(r'ة')

# ترقيم عربي → لاتيني
ARABIC_PUNCT_MAP = str.maketrans({
    '،': ',',
    '؛': ';',
    '؟': '?',
    '«': '"',
    '»': '"',
})


class ArabicNormalizer:
    """
    ينظِّف ويوحِّد النص العربي للمعالجة الحاسوبية.

    الخيارات:
        remove_diacritics  — إزالة التشكيل (مُفعَّل افتراضياً)
        unify_alef         — توحيد أشكال الألف (مُفعَّل افتراضياً)
        unify_ya           — توحيد الألف المقصورة → ي (مُفعَّل افتراضياً)
        normalize_ta       — توحيد التاء المربوطة ة → ه (مُعطَّل افتراضياً)
        unify_punctuation  — تحويل الترقيم العربي → لاتيني (مُفعَّل افتراضياً)
        use_camel          — استخدام CAMeL Tools إذا كانت متاحة (مُفعَّل افتراضياً)
    """

    def __init__(
        self,
        remove_diacritics:  bool = True,
        unify_alef:         bool = True,
        unify_ya:           bool = True,
        normalize_ta:       bool = False,
        unify_punctuation:  bool = True,
        use_camel:          bool = True,
    ):
        self.remove_diacritics  = remove_diacritics
        self.unify_alef         = unify_alef
        self.unify_ya           = unify_ya
        self.normalize_ta       = normalize_ta
        self.unify_punctuation  = unify_punctuation

        self._camel_normalizer = None
        if use_camel:
            self._load_camel()

    # ── تحميل CAMeL ──────────────────────────────────────────────

    def _load_camel(self) -> None:
        try:
            from camel_tools.utils.normalize import (
                normalize_alef_ar,
                normalize_alef_maksura_ar,
                normalize_teh_marbuta_ar,
                remove_diacritics as camel_remove_diacritics,
                dediacritize,
            )
            self._camel_remove_diac  = camel_remove_diacritics
            self._camel_norm_alef    = normalize_alef_ar
            self._camel_norm_ya      = normalize_alef_maksura_ar
            self._camel_norm_ta      = normalize_teh_marbuta_ar
            self._camel_available    = True
            logger.debug("[Normalizer] CAMeL Tools utils loaded")
        except ImportError:
            self._camel_available = False
            logger.warning("[Normalizer] CAMeL Tools not found — using regex fallback")
        except Exception as e:
            self._camel_available = False
            logger.warning(f"[Normalizer] CAMeL load error: {e} — using regex fallback")

    # ── الدوال الأساسية ───────────────────────────────────────────

    def remove_tashkeel(self, text: str) -> str:
        """يزيل التشكيل — يستخدم CAMeL إذا كان متاحاً"""
        if self._camel_available:
            try:
                return self._camel_remove_diac(text)
            except Exception:
                pass
        return TASHKEEL_PATTERN.sub('', text)

    def normalize_alef(self, text: str) -> str:
        if self._camel_available:
            try:
                return self._camel_norm_alef(text)
            except Exception:
                pass
        return ALEF_PATTERN.sub('ا', text)

    def normalize_ya(self, text: str) -> str:
        if self._camel_available:
            try:
                return self._camel_norm_ya(text)
            except Exception:
                pass
        return ALEF_MAQSURA.sub('ي', text)

    def normalize_ta(self, text: str) -> str:
        if self._camel_available:
            try:
                return self._camel_norm_ta(text)
            except Exception:
                pass
        return TA_MARBUTA.sub('ه', text)

    # ── الدالة الرئيسية ───────────────────────────────────────────

    def normalize(self, text: str) -> Tuple[str, str]:
        """
        يعيد (text_raw, text_normalized).

        text_raw        — النص الأصلي بدون أي تعديل
        text_normalized — النص المنظَّف جاهز للمعالجة
        """
        text_raw = text  # حفظ الأصل

        result = text

        # 1. إزالة التشكيل
        if self.remove_diacritics:
            result = self.remove_tashkeel(result)

        # 2. توحيد الألف
        if self.unify_alef:
            result = self.normalize_alef(result)

        # 3. توحيد الياء
        if self.unify_ya:
            result = self.normalize_ya(result)

        # 4. توحيد التاء المربوطة (اختياري)
        if self.normalize_ta:
            result = self.normalize_ta_text(result)

        # 5. إزالة التطويل
        result = TATWEEL_PATTERN.sub('', result)

        # 6. توحيد الترقيم
        if self.unify_punctuation:
            result = result.translate(ARABIC_PUNCT_MAP)

        # 7. تنظيف المسافات
        result = MULTI_SPACE.sub(' ', result).strip()

        return text_raw, result

    def normalize_ta_text(self, text: str) -> str:
        return TA_MARBUTA.sub('ه', text)

    def __call__(self, text: str) -> Tuple[str, str]:
        return self.normalize(text)
