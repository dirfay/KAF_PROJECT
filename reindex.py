"""Перебудова індексу асистента після правок у адмінпанелі.

Кроки:
  1. Перезбирає data/knowledge_documents.jsonl із документів (build_documents).
  2. Додає записи з data/site_content.json (оновлений контент сайту).
  3. Перебудовує BM25-індекс (bm25_index).
  4. Перебудовує семантичні ембедінги (embeddings).

Запуск вручну:  python reindex.py
Або через кнопку «Оновити індекс асистента» в адмінпанелі.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
SITE_CONTENT_PATH = DATA_DIR / "site_content.json"
OUTPUT_PATH = DATA_DIR / "knowledge_documents.jsonl"

# --- Сторінки сайту → маршрути -----------------------------------------------
ROUTES: dict[str, str] = {
    "announcement": "/",
    "news": "/news",
    "contacts": "/contacts",
    "programs": "/programs",
    "admission": "/abiturients",
    "internships": "/internships",
    "science": "/science",
    "schedule": "/schedule",
    "staff": "/staff",
    "resources": "/resources",
    "faq": "/?assistant=1",
}

SECTION_TITLES: dict[str, str] = {
    "announcement": "Оголошення",
    "news": "Новини",
    "contacts": "Контакти",
    "programs": "Освітні програми",
    "admission": "Вступ",
    "internships": "Практики та стажування",
    "science": "Наукова діяльність",
    "schedule": "Розклад",
    "staff": "Колектив кафедри",
    "resources": "Корисні ресурси",
    "faq": "Питання та відповіді",
}

# --- Розділи, які не потрібні асистенту --------------------------------------
SKIP_SECTIONS = {"assistant"}


def _item_title(item: dict[str, Any]) -> str:
    for key in ("title", "q", "name", "department_name"):
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _flatten_value(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        parts = []
        for element in value:
            if isinstance(element, str):
                parts.append(element.strip())
            elif isinstance(element, dict):
                title = _item_title(element)
                body = _flatten_dict(element)
                parts.append(f"{title}: {body}" if title else body)
        return "; ".join(part for part in parts if part)
    if isinstance(value, dict):
        return _flatten_dict(value)
    return str(value) if value is not None else ""


def _flatten_dict(data: dict[str, Any]) -> str:
    parts = []
    for key, value in data.items():
        if key in ("keywords", "enabled", "map_query"):
            continue
        text = _flatten_value(value)
        if text:
            parts.append(f"{key}: {text}")
    return "; ".join(parts)


def _section_blocks(key: str, value: Any) -> list[tuple[str, str]]:
    """Повертає список (заголовок, текст) — один блок = один запис бази."""

    title = SECTION_TITLES.get(key, key)

    if isinstance(value, str):
        return [(title, value)] if value.strip() else []

    if isinstance(value, list):
        blocks = []
        for item in value:
            if isinstance(item, dict):
                item_title = _item_title(item) or title
                text = _flatten_dict(item)
                if text:
                    blocks.append((f"{title}: {item_title}", text))
            elif isinstance(item, str) and item.strip():
                blocks.append((title, item.strip()))
        return blocks

    if isinstance(value, dict):
        blocks = []
        scalar = {
            key: item
            for key, item in value.items()
            if not (isinstance(item, list) and item and isinstance(item[0], dict))
        }
        text = _flatten_dict(scalar)
        if text:
            blocks.append((title, text))

        for key, items in value.items():
            if not (isinstance(items, list) and items and isinstance(items[0], dict)):
                continue
            for item in items:
                item_title = _item_title(item) or title
                item_text = _flatten_dict(item)
                if item_text:
                    blocks.append((f"{title}: {item_title}", item_text))

        return blocks

    return []


def build_site_records(content: dict[str, Any]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []

    for key, value in content.items():
        if key in SKIP_SECTIONS or key not in ROUTES:
            continue

        for index, (title, text) in enumerate(_section_blocks(key, value)):
            if not text:
                continue

            records.append(
                {
                    "id": f"site_{key}_{index:03d}",
                    "source_id": f"site_{key}",
                    "title": title,
                    "url": ROUTES[key],
                    "text": text,
                    "metadata": {
                        "priority": "high",
                        "source_type": "site_content",
                        "enabled": True,
                        "category": "department",
                        "document_status": "page",
                    },
                    "chunk_index": index,
                    "section": SECTION_TITLES.get(key, key),
                }
            )

    return records


def reindex() -> dict[str, Any]:
    """Повна перебудова індексу. Повертає статистику."""

    started = time.perf_counter()

    # --- 1. База знань із документів кафедри --------------------------------
    import build_documents

    build_documents.main()

    # --- 2. Актуальний контент сайту (правки адмінки) -----------------------
    content = json.loads(SITE_CONTENT_PATH.read_text(encoding="utf-8"))
    site_records = build_site_records(content)

    with OUTPUT_PATH.open("a", encoding="utf-8", newline="\n") as file:
        for record in site_records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")

    total_records = sum(
        1 for line in OUTPUT_PATH.read_text(encoding="utf-8").splitlines() if line.strip()
    )

    # --- 3. BM25-індекс -----------------------------------------------------
    import bm25_index

    bm25_index.build_command()

    # --- 4. Семантичні ембедінги --------------------------------------------
    semantic_ok = True

    try:
        import embeddings

        embeddings.build_embeddings()
    except Exception:
        semantic_ok = False

    elapsed = time.perf_counter() - started

    return {
        "site_records": len(site_records),
        "total_records": total_records,
        "semantic": semantic_ok,
        "elapsed_seconds": round(elapsed, 1),
    }


if __name__ == "__main__":
    stats = reindex()
    print(
        f"\nГотово: {stats['total_records']} записів "
        f"(з сайту: {stats['site_records']}), "
        f"{stats['elapsed_seconds']} с."
    )
