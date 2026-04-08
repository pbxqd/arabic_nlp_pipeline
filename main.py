"""
main.py
=======
نقطة الدخول الرئيسية — CLI Entry Point

الاستخدام:
  # جملة واحدة تفاعلية
  python main.py

  # جملة مباشرة
  python main.py --text "أنا لم أذهب إلى المستشفى اليوم"

  # مقارنة بين الأداتين
  python main.py --text "..." --compare

  # ملف CSV / JSONL
  python main.py --input sentences.csv --output results.jsonl

  # تصدير JSON
  python main.py --text "..." --output result.json
"""

from __future__ import annotations

import argparse
import json
import sys
import logging
from pathlib import Path

# ── إضافة المسار للاستيراد ────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent.parent))

from arabic_nlp_pipeline.core.pipeline  import ArabicNLPPipeline
from arabic_nlp_pipeline.io.io_handler  import (
    read_sentences, write_json, write_jsonl, write_csv,
)
from arabic_nlp_pipeline.utils.printer  import (
    print_pipeline_result, print_comparison,
)


# ══════════════════════════════════════════════════════════════════
#  CLI
# ══════════════════════════════════════════════════════════════════

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Arabic NLP → Sign Language Internal Representation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--text",    "-t", type=str, help="جملة عربية مباشرة")
    p.add_argument("--input",   "-i", type=str, help="ملف مدخل (CSV / JSONL / JSON / TXT)")
    p.add_argument("--output",  "-o", type=str, help="ملف مخرج (JSON / JSONL / CSV)")
    p.add_argument("--compare", "-c", action="store_true",
                   help="مقارنة بين Stanza و CAMeL")
    p.add_argument("--no-stanza", action="store_true", help="تعطيل Stanza")
    p.add_argument("--no-camel",  action="store_true", help="تعطيل CAMeL")
    p.add_argument("--log",     "-l", default="INFO",
                   choices=["DEBUG", "INFO", "WARNING", "ERROR"],
                   help="مستوى السجل")
    return p


def run_single(pipeline: ArabicNLPPipeline, text: str, compare: bool) -> None:
    if compare:
        result = pipeline.compare_tools(text)
        print_comparison(result)
    else:
        ir = pipeline.process(text)
        print_pipeline_result(ir.to_dict())
        print("\n── JSON ──")
        print(ir.to_json())


def run_batch(
    pipeline:  ArabicNLPPipeline,
    source:    str,
    output:    str | None,
    compare:   bool,
) -> None:
    sentences = list(read_sentences(source))
    print(f"\n[Batch] {len(sentences)} sentences from {source}")

    if compare:
        results = [pipeline.compare_tools(s) for s in sentences]
        for r in results:
            print_comparison(r)
        data_out = results
    else:
        irs = pipeline.process_batch(sentences)
        for ir in irs:
            print_pipeline_result(ir.to_dict())
        data_out = [ir.to_dict() for ir in irs]

    if output:
        ext = Path(output).suffix.lower()
        if ext == ".jsonl":
            write_jsonl(data_out, output)
        elif ext == ".csv":
            write_csv(data_out, output)
        else:
            write_json(data_out, output)
        print(f"\n[Batch] output written → {output}")


def interactive_mode(pipeline: ArabicNLPPipeline, compare: bool) -> None:
    print("\n" + "=" * 70)
    print("  Arabic NLP Pipeline — الوضع التفاعلي")
    print("  اكتب جملة عربية واضغط Enter | اكتب 'خروج' للخروج")
    print("=" * 70 + "\n")

    while True:
        try:
            text = input("الجملة: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nخروج.")
            break

        if not text:
            continue
        if text in ("خروج", "exit", "quit", "q"):
            print("خروج.")
            break

        run_single(pipeline, text, compare)


# ══════════════════════════════════════════════════════════════════
#  Main
# ══════════════════════════════════════════════════════════════════

def main() -> None:
    args   = build_parser().parse_args()
    pipeline = ArabicNLPPipeline(
        use_stanza = not args.no_stanza,
        use_camel  = not args.no_camel,
        log_level  = args.log,
    )

    if args.input:
        run_batch(pipeline, args.input, args.output, args.compare)
    elif args.text:
        run_single(pipeline, args.text, args.compare)
    else:
        interactive_mode(pipeline, args.compare)


if __name__ == "__main__":
    main()
