"""
io/io_handler.py
=================
معالج الإدخال والإخراج — I/O Handler

يدعم:
  - جملة واحدة (string)
  - قائمة جمل (list)
  - ملف CSV  (عمود text أو sentence أو أول عمود)
  - ملف JSONL (حقل text أو sentence)
  - تصدير إلى JSON / JSONL / CSV
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Union, Iterator

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════
#  القراءة
# ══════════════════════════════════════════════════════════════════

def read_sentences(source: Union[str, list, Path]) -> Iterator[str]:
    """
    مولِّد (generator) يقرأ الجمل من أي مصدر:
      - str  → جملة واحدة
      - list → يُكرر عليها
      - Path / str مسار CSV  → يقرأ عمود text/sentence
      - Path / str مسار JSONL → يقرأ حقل text/sentence
    """
    if isinstance(source, str):
        path = Path(source)
        if path.exists():
            yield from _read_file(path)
        else:
            yield source.strip()
    elif isinstance(source, list):
        for item in source:
            yield item.strip()
    elif isinstance(source, Path):
        yield from _read_file(source)
    else:
        raise TypeError(f"Unsupported source type: {type(source)}")


def _read_file(path: Path) -> Iterator[str]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        yield from _read_csv(path)
    elif suffix in (".jsonl", ".ndjson"):
        yield from _read_jsonl(path)
    elif suffix == ".json":
        yield from _read_json(path)
    elif suffix == ".txt":
        yield from _read_txt(path)
    else:
        raise ValueError(f"Unsupported file type: {suffix}")


def _read_csv(path: Path) -> Iterator[str]:
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            text = (row.get("text") or row.get("sentence") or
                    row.get("Text") or row.get("Sentence") or
                    next(iter(row.values()), ""))
            if text and text.strip():
                yield text.strip()


def _read_jsonl(path: Path) -> Iterator[str]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj  = json.loads(line)
                text = (obj.get("text") or obj.get("sentence") or
                        obj.get("Text") or obj.get("Sentence") or "")
                if text:
                    yield text.strip()
            except json.JSONDecodeError as e:
                logger.warning(f"[IO] JSONL parse error: {e}")


def _read_json(path: Path) -> Iterator[str]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        for item in data:
            if isinstance(item, str):
                yield item.strip()
            elif isinstance(item, dict):
                text = (item.get("text") or item.get("sentence") or "")
                if text:
                    yield text.strip()
    elif isinstance(data, dict):
        text = data.get("text") or data.get("sentence") or ""
        if text:
            yield text.strip()


def _read_txt(path: Path) -> Iterator[str]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield line


# ══════════════════════════════════════════════════════════════════
#  الكتابة
# ══════════════════════════════════════════════════════════════════

def write_json(results: list[dict], path: Union[str, Path], indent: int = 2) -> None:
    """يكتب قائمة النتائج كـ JSON array"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=indent)
    logger.info(f"[IO] written {len(results)} records → {path}")


def write_jsonl(results: list[dict], path: Union[str, Path]) -> None:
    """يكتب نتيجة لكل سطر (JSONL)"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    logger.info(f"[IO] written {len(results)} records → {path}")


def write_csv(results: list[dict], path: Union[str, Path]) -> None:
    """يكتب النتائج كـ CSV — كل حقل في عمود"""
    if not results:
        return
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # اجمع كل المفاتيح
    all_keys: list[str] = []
    for r in results:
        for k in r:
            if k not in all_keys:
                all_keys.append(k)

    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=all_keys, extrasaction="ignore")
        writer.writeheader()
        for r in results:
            # تحويل lists إلى string
            row = {k: ("|".join(v) if isinstance(v, list) else v)
                   for k, v in r.items()}
            writer.writerow(row)
    logger.info(f"[IO] written {len(results)} records → {path}")


def write_comparison_json(comparisons: list[dict], path: Union[str, Path]) -> None:
    """يكتب نتائج المقارنة (Stanza vs CAMeL) كـ JSON"""
    write_json(comparisons, path)
