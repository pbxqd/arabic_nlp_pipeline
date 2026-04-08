"""
utils/printer.py
=================
الطابع الجميل — Pretty Printer

يطبع نتيجة كل أداة بشكل مستقل وواضح في الطرفية.
"""

from __future__ import annotations

from typing import Optional

# ── تسميات الحقول بالعربي ────────────────────────────────────────

FIELD_LABELS: dict[str, str] = {
    "text_raw":        "النص الأصلي",
    "text_normalized": "النص المنظَّف",
    "subject":         "الفاعل",
    "action":          "الفعل",
    "object":          "المفعول به",
    "second_object":   "مفعول ثانٍ",
    "location":        "المكان",
    "source_location": "مصدر الحركة",
    "destination":     "الوجهة",
    "time":            "الوقت",
    "duration":        "المدة",
    "frequency":       "التكرار",
    "tense":           "الزمن",
    "aspect":          "الجانب",
    "negation":        "النفي",
    "question":        "الاستفهام",
    "sentence_type":   "نوع الجملة",
    "modality":        "الطريقة النحوية",
    "certainty":       "اليقين",
    "emphasis":        "التوكيد",
    "modifier":        "المعدِّل",
    "manner":          "الطريقة",
    "condition":       "الشرط",
    "reason":          "السبب",
    "purpose":         "الغرض",
    "person":          "الشخص",
    "gender":          "الجنس",
    "plurality":       "العدد",
    "possession":      "الملكية",
    "demonstrative":   "اسم الإشارة",
    "quantity":        "الكمية",
    "number":          "الرقم",
    "topic":           "الموضوع",
    "emotion":         "العاطفة",
    "tools_used":      "الأدوات",
    "warnings":        "تحذيرات",
}

# ── مجموعات الحقول ───────────────────────────────────────────────

GROUPS: dict[str, list[str]] = {
    "النص":                ["text_raw", "text_normalized"],
    "الأدوار الأساسية":    ["subject", "action", "object", "second_object"],
    "الموقع":              ["location", "source_location", "destination"],
    "الزمن":               ["time", "duration", "frequency"],
    "الفعل":               ["tense", "aspect"],
    "النمط والقطبية":      ["negation", "question", "sentence_type", "modality", "certainty", "emphasis"],
    "المعدِّلات":           ["modifier", "manner", "condition", "reason", "purpose"],
    "الخصائص النحوية":     ["person", "gender", "plurality", "possession"],
    "الإشارة والخطاب":     ["demonstrative", "quantity", "number", "topic", "emotion"],
    "معلومات النظام":      ["tools_used", "warnings"],
}

W = 70  # عرض الطباعة


def _line(char: str = "─") -> str:
    return char * W


def _val(v) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, bool):
        return "نعم" if v else None
    if isinstance(v, list):
        return ", ".join(str(i) for i in v) or None
    s = str(v).strip()
    return s if s else None


def print_ir(ir_dict: dict, tool_name: str = "", diff_keys: set = None) -> None:
    """
    يطبع InternalRepresentation مُنسَّقاً في الطرفية.

    tool_name  — اسم الأداة (Stanza / CAMeL / Pipeline)
    diff_keys  — الحقول المختلفة عن الأداة الأخرى (تُميَّز بـ ◈)
    """
    diff_keys = diff_keys or set()

    print(f"\n┌{_line()}┐")
    title = f"  {tool_name}" if tool_name else "  النتيجة"
    print(f"│{title:<{W}}│")
    print(f"└{_line()}┘")

    for group_name, fields in GROUPS.items():
        active = [(f, _val(ir_dict.get(f))) for f in fields
                  if _val(ir_dict.get(f)) is not None]
        if not active:
            continue

        print(f"\n  ▸ {group_name}")
        print(f"  {_line('·')}")

        for key, val in active:
            ar_label = FIELD_LABELS.get(key, key)
            marker   = "◈ " if key in diff_keys else "  "
            # اقتطاع
            display  = val if len(val) <= 48 else val[:45] + "..."
            print(f"  {marker}{ar_label:<15} │ {key:<18} │ {display}")

    print()


def print_comparison(comparison: dict) -> None:
    """
    يطبع مقارنة بين Stanza و CAMeL بشكل مستقل لكل أداة،
    ثم جدول الفروق.
    """
    print("\n" + "═" * W)
    print(f"  الجملة: {comparison['input']}")
    print("═" * W)

    diff_keys = set(comparison.get("diff", {}).keys())

    stanza = comparison.get("stanza")
    camel  = comparison.get("camel")

    if stanza:
        if "error" in stanza:
            print(f"\n  ✗ Stanza — خطأ: {stanza['error']}")
        else:
            print_ir(stanza, "Stanza  —  Stanford NLP", diff_keys)

    if camel:
        if "error" in camel:
            print(f"\n  ✗ CAMeL — خطأ: {camel['error']}")
        else:
            print_ir(camel, "CAMeL Tools  —  NYU Abu Dhabi", diff_keys)

    # جدول الفروق
    diff = comparison.get("diff", {})
    print(f"\n{'═' * W}")
    if not diff:
        print(f"  ✓ لا توجد فروق — النتيجتان متطابقتان")
    else:
        print(f"  الفروق بين الأداتين  (◈ = مختلف)")
        print(f"  {_line('─')}")
        print(f"  {'الحقل':<15} │ {'Stanza':<24} │ CAMeL")
        print(f"  {_line('─')}")
        for k, vs in diff.items():
            ar  = FIELD_LABELS.get(k, k)
            sv  = _val(vs["stanza"]) or "—"
            cv  = _val(vs["camel"])  or "—"
            sv  = sv[:22] if len(sv) > 22 else sv
            cv  = cv[:20] if len(cv) > 20 else cv
            print(f"  {ar:<15} │ {sv:<24} │ {cv}")
    print("═" * W + "\n")


def print_pipeline_result(ir_dict: dict) -> None:
    """يطبع نتيجة الـ Pipeline الكاملة (بالأداتين معاً)"""
    print_ir(ir_dict, "Arabic NLP Pipeline — Full Result")
