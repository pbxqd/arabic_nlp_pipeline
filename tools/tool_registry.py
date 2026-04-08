"""
tools/tool_registry.py
=======================
محمِّل الأدوات — Tool Registry

يحمِّل Stanza و CAMeL Tools بشكل منفصل.
إذا فشل تحميل أي أداة، يسجِّل تحذيراً ويكمل بالأداة المتاحة.
"""

from __future__ import annotations

import logging
from typing import Optional, Any

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════
#  Stanza Wrapper
# ══════════════════════════════════════════════════════════════════

class StanzaWrapper:
    """
    يُغلِّف Stanza Arabic pipeline.
    processors: tokenize, mwt, pos, lemma, depparse, ner
    """

    def __init__(self):
        self.available = False
        self.nlp:      Optional[Any] = None
        self._load()

    def _load(self) -> None:
        try:
            import stanza
            self.nlp = stanza.Pipeline(
                lang="ar",
                processors="tokenize,mwt,pos,lemma,depparse",
                verbose=False,
                use_gpu=False,
            )
            self.available = True
            logger.info("[Stanza] ✓ loaded — ar pipeline ready")
        except ImportError:
            logger.warning("[Stanza] ✗ not installed — pip install stanza")
        except Exception as exc:
            logger.warning(f"[Stanza] ✗ load error: {exc}")

    def parse(self, text: str) -> Optional[Any]:
        """يحلِّل النص ويعيد Stanza Document أو None"""
        if not self.available:
            return None
        try:
            return self.nlp(text)
        except Exception as exc:
            logger.error(f"[Stanza] parse error: {exc}")
            return None

    def get_words(self, doc: Any) -> list[dict]:
        """
        يُحوِّل Stanza Document إلى قائمة قواميس موحَّدة:
        {id, text, lemma, upos, xpos, feats, head, deprel}
        """
        if doc is None:
            return []
        words = []
        for sent in doc.sentences:
            for w in sent.words:
                words.append({
                    "id":     w.id,
                    "text":   w.text,
                    "lemma":  w.lemma  or w.text,
                    "upos":   w.upos   or "",
                    "xpos":   w.xpos   or "",
                    "feats":  w.feats  or "",
                    "head":   w.head,
                    "deprel": w.deprel or "",
                    "_word":  w,            # المرجع الأصلي للوصول المتقدم
                    "_sent":  sent,
                })
        return words


# ══════════════════════════════════════════════════════════════════
#  CAMeL Tools Wrapper
# ══════════════════════════════════════════════════════════════════

class CAMeLWrapper:
    """
    يُغلِّف CAMeL Tools: morphological analyzer + disambiguator + tokenizer.
    """

    def __init__(self):
        self.available           = False
        self.analyzer:  Optional[Any] = None
        self.tokenize:  Optional[Any] = None
        self.disambig:  Optional[Any] = None
        self._load()

    def _load(self) -> None:
        try:
            from camel_tools.tokenizers.word import simple_word_tokenize
            from camel_tools.morphology.database import MorphologyDB
            from camel_tools.morphology.analyzer import Analyzer

            db             = MorphologyDB.builtin_db()
            self.analyzer  = Analyzer(db)
            self.tokenize  = simple_word_tokenize
            self.available = True
            logger.info("[CAMeL] ✓ morphology analyzer loaded")

            # Disambiguator — اختياري
            try:
                from camel_tools.disambig.mle import MLEDisambiguator
                self.disambig = MLEDisambiguator.pretrained()
                logger.info("[CAMeL] ✓ MLE disambiguator loaded")
            except Exception:
                logger.debug("[CAMeL] disambiguator not available (optional)")

        except ImportError:
            logger.warning("[CAMeL] ✗ not installed — pip install camel-tools")
        except Exception as exc:
            logger.warning(f"[CAMeL] ✗ load error: {exc}")

    def tokenize_text(self, text: str) -> list[str]:
        if not self.available or self.tokenize is None:
            return text.split()
        return self.tokenize(text)

    def analyze_token(self, token: str) -> list[dict]:
        """يحلِّل كلمة واحدة ويعيد قائمة التحليلات الصرفية"""
        if not self.available or self.analyzer is None:
            return []
        try:
            return self.analyzer.analyze(token) or []
        except Exception as exc:
            logger.debug(f"[CAMeL] analyze error for '{token}': {exc}")
            return []

    def best_analysis(self, token: str) -> Optional[dict]:
        """
        يختار أفضل تحليل صرفي:
        يفضّل الأفعال، ثم الأسماء، ثم أول تحليل متاح.
        """
        analyses = self.analyze_token(token)
        if not analyses:
            return None
        for a in analyses:
            if a.get("pos") == "verb":
                return a
        for a in analyses:
            if a.get("pos") in ("noun", "prop"):
                return a
        return analyses[0]

    def disambiguate(self, tokens: list[str]) -> list[Optional[dict]]:
        """
        يستخدم MLE Disambiguator إذا كان متاحاً لاختيار أدق تحليل في السياق.
        يعيد قائمة بنفس طول tokens.
        """
        if self.disambig is None:
            return [self.best_analysis(t) for t in tokens]
        try:
            results = self.disambig.disambiguate(tokens)
            out = []
            for r in results:
                if r and r.analyses:
                    out.append(r.analyses[0].analysis)
                else:
                    out.append(None)
            return out
        except Exception as exc:
            logger.debug(f"[CAMeL] disambiguate error: {exc}")
            return [self.best_analysis(t) for t in tokens]


# ══════════════════════════════════════════════════════════════════
#  Singleton Registry
# ══════════════════════════════════════════════════════════════════

class ToolRegistry:
    """
    يحتفظ بنسخة واحدة من كل أداة طوال فترة تشغيل البرنامج.
    استخدم ToolRegistry.get() للوصول.
    """

    _instance: Optional["ToolRegistry"] = None

    def __init__(self):
        logger.info("[ToolRegistry] loading tools...")
        self.stanza = StanzaWrapper()
        self.camel  = CAMeLWrapper()
        logger.info(
            f"[ToolRegistry] ready — "
            f"Stanza={'✓' if self.stanza.available else '✗'} | "
            f"CAMeL={'✓' if self.camel.available else '✗'}"
        )

    @classmethod
    def get(cls) -> "ToolRegistry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @property
    def tools_available(self) -> list[str]:
        tools = []
        if self.stanza.available: tools.append("Stanza")
        if self.camel.available:  tools.append("CAMeL")
        return tools
