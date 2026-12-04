"""Схема розділів адміністративної панелі.

Описує, які секції сайту редагуються, які вони мають поля і як
значення зберігаються в data/site_content.json.

Типи полів:
  text      — один рядок
  textarea  — багаторядковий текст
  list      — список рядків (кожен рядок — окремий елемент)
  records   — список записів (таблиця: кожен запис = набір полів)
"""

from __future__ import annotations

from typing import Any

SECTION_SCHEMA: list[dict[str, Any]] = [
    {
        "key": "announcement",
        "title": "Оголошення",
        "page_title": "Головне оголошення сайту",
        "description": "Відображається у верхній частині кожної сторінки.",
        "type": "text",
        "route": "home",
        "fields": [
            {"name": "value", "label": "Текст оголошення", "type": "textarea"},
        ],
    },
    {
        "key": "news",
        "title": "Новини",
        "page_title": "Новини та події кафедри",
        "description": "Сторінка «Новини» і блок останніх новин на головній.",
        "type": "records",
        "route": "news",
        "item_title": "title",
        "fields": [
            {"name": "date", "label": "Дата (РРРР-ММ-ДД)", "type": "text"},
            {"name": "title", "label": "Заголовок", "type": "text"},
            {"name": "slug", "label": "Короткий код (slug)", "type": "text"},
            {"name": "body", "label": "Текст новини", "type": "textarea"},
        ],
    },
    {
        "key": "contacts",
        "title": "Контакти",
        "page_title": "Контактна інформація кафедри",
        "description": "Сторінка «Контакти», бічна колонка, футер і відповіді асистента.",
        "type": "object",
        "route": "contacts",
        "fields": [
            {"name": "department_name", "label": "Назва кафедри", "type": "text"},
            {"name": "university_name", "label": "Назва університету", "type": "text"},
            {"name": "address", "label": "Адреса", "type": "text"},
            {"name": "room", "label": "Кабінет", "type": "text"},
            {"name": "phone", "label": "Телефон", "type": "text"},
            {"name": "email", "label": "Email", "type": "text"},
            {"name": "office_hours", "label": "Графік прийому", "type": "text"},
            {"name": "map_query", "label": "Запит для карти Google", "type": "text"},
            {"name": "keywords", "label": "Ключові слова для асистента (по одному в рядку)", "type": "list"},
        ],
    },
    {
        "key": "programs",
        "title": "Освітні програми",
        "page_title": "Освітні програми кафедри",
        "description": "Сторінка «Освітні програми» і картки на головній.",
        "type": "records",
        "route": "programs",
        "item_title": "title",
        "fields": [
            {"name": "level", "label": "Рівень (бакалавр / магістр / …)", "type": "text"},
            {"name": "title", "label": "Назва програми", "type": "text"},
            {"name": "description", "label": "Опис", "type": "textarea"},
            {"name": "keywords", "label": "Ключові слова для асистента (по одному в рядку)", "type": "list"},
        ],
    },
    {
        "key": "admission",
        "title": "Вступ (абітурієнтам)",
        "page_title": "Інформація для вступників",
        "description": "Сторінка «Абітурієнту» та відповіді асистента про вступ.",
        "type": "object",
        "route": "abiturients",
        "fields": [
            {"name": "summary", "label": "Короткий опис", "type": "textarea"},
            {"name": "how_to_apply", "label": "Кроки вступу (по одному в рядку)", "type": "list"},
            {"name": "documents", "label": "Необхідні документи (по одному в рядку)", "type": "list"},
            {"name": "entry_exams", "label": "Вступні випробування (по одному в рядку)", "type": "list"},
            {"name": "tuition", "label": "Оплата навчання", "type": "textarea"},
            {"name": "dormitory", "label": "Гуртожиток", "type": "textarea"},
            {"name": "keywords", "label": "Ключові слова для асистента (по одному в рядку)", "type": "list"},
        ],
    },
    {
        "key": "internships",
        "title": "Практики та стажування",
        "page_title": "Практики, стажування та кар'єра",
        "description": "Сторінка «Практики та стажування».",
        "type": "object",
        "route": "internships",
        "fields": [
            {"name": "summary", "label": "Короткий опис", "type": "textarea"},
            {"name": "details", "label": "Детальний опис", "type": "textarea"},
            {"name": "opportunities", "label": "Можливості (по одному в рядку)", "type": "list"},
            {"name": "directions", "label": "Напрями (по одному в рядку)", "type": "list"},
            {"name": "requirements", "label": "Вимоги (по одному в рядку)", "type": "list"},
            {"name": "how_to_apply", "label": "Як податися (по одному в рядку)", "type": "list"},
            {"name": "partners", "label": "Партнери (по одному в рядку)", "type": "list"},
            {"name": "activities", "label": "Активності (по одному в рядку)", "type": "list"},
            {"name": "keywords", "label": "Ключові слова для асистента (по одному в рядку)", "type": "list"},
        ],
    },
    {
        "key": "science",
        "title": "Наукова діяльність",
        "page_title": "Наука та дослідження",
        "description": "Сторінка «Наука».",
        "type": "object",
        "route": "science",
        "fields": [
            {"name": "summary", "label": "Короткий опис", "type": "textarea"},
            {"name": "details", "label": "Детальний опис", "type": "textarea"},
            {"name": "activities", "label": "Напрями діяльності (по одному в рядку)", "type": "list"},
            {"name": "keywords", "label": "Ключові слова для асистента (по одному в рядку)", "type": "list"},
        ],
    },
    {
        "key": "schedule",
        "title": "Розклад",
        "page_title": "Розклад занять і консультацій",
        "description": "Сторінка «Розклад» (у меню та футері сайту).",
        "type": "object",
        "route": "schedule",
        "fields": [
            {"name": "summary", "label": "Короткий опис", "type": "textarea"},
            {
                "name": "lessons",
                "label": "Розклад занять",
                "type": "records",
                "fields": [
                    {"name": "day", "label": "День", "type": "text"},
                    {"name": "time", "label": "Час", "type": "text"},
                    {"name": "subject", "label": "Дисципліна", "type": "text"},
                    {"name": "teacher", "label": "Викладач", "type": "text"},
                    {"name": "room", "label": "Аудиторія", "type": "text"},
                ],
            },
            {
                "name": "consultations",
                "label": "Графік консультацій",
                "type": "records",
                "fields": [
                    {"name": "title", "label": "Назва", "type": "text"},
                    {"name": "when", "label": "Коли", "type": "text"},
                    {"name": "teacher", "label": "Викладач", "type": "text"},
                ],
            },
            {"name": "exams", "label": "Екзамени / сесія (по одному в рядку)", "type": "list"},
            {"name": "notes", "label": "Організаційні повідомлення (по одному в рядку)", "type": "list"},
        ],
    },
    {
        "key": "staff",
        "title": "Колектив кафедри",
        "page_title": "Викладачі та працівники кафедри",
        "description": "Сторінка «Колектив»: склад кафедри, фото, посади та посилання на CV.",
        "type": "object",
        "route": "staff",
        "fields": [
            {"name": "intro", "label": "Вступний текст", "type": "textarea"},
            {
                "name": "members",
                "label": "Працівники",
                "type": "records",
                "fields": [
                    {"name": "group", "label": "Група (Штатні / Сумісники / Обслуговуючий)", "type": "text"},
                    {"name": "name", "label": "Прізвище та ім'я", "type": "text"},
                    {"name": "rank", "label": "Науковий ступінь, звання", "type": "text"},
                    {"name": "role", "label": "Посада", "type": "text"},
                    {"name": "photo", "label": "Фото (шлях до файлу)", "type": "text"},
                    {"name": "cv", "label": "Посилання на сторінку CV", "type": "text"},
                ],
            },
        ],
    },
    {
        "key": "resources",
        "title": "Корисні ресурси",
        "page_title": "Зовнішні посилання та графіки",
        "description": "Сторінка «Ресурси»: графіки навчального процесу, вступ, документи, підтримка.",
        "type": "object",
        "route": "resources",
        "fields": [
            {"name": "intro", "label": "Вступний текст", "type": "textarea"},
            {
                "name": "links",
                "label": "Посилання",
                "type": "records",
                "fields": [
                    {"name": "group", "label": "Група (Вступ / Навчальний процес / ...)", "type": "text"},
                    {"name": "title", "label": "Назва посилання", "type": "text"},
                    {"name": "url", "label": "Адреса (https://...)", "type": "text"},
                    {"name": "note", "label": "Короткий опис", "type": "text"},
                ],
            },
        ],
    },
    {
        "key": "faq",
        "title": "FAQ асистента",
        "page_title": "Типові питання та відповіді",
        "description": "Використовуються асистентом для швидких відповідей.",
        "type": "records",
        "route": "news",
        "item_title": "q",
        "fields": [
            {"name": "q", "label": "Питання", "type": "textarea"},
            {"name": "a", "label": "Відповідь", "type": "textarea"},
        ],
    },
    {
        "key": "assistant",
        "title": "Налаштування асистента",
        "page_title": "Тексти чат-асистента",
        "description": "Привітання, приклади запитань і відповідь за замовчуванням.",
        "type": "object",
        "route": None,
        "fields": [
            {"name": "welcome_title", "label": "Заголовок привітання", "type": "text"},
            {"name": "welcome_text", "label": "Текст привітання", "type": "textarea"},
            {"name": "example_questions", "label": "Приклади запитань (по одному в рядку)", "type": "list"},
            {"name": "fallback_answer", "label": "Відповідь, якщо інформації немає", "type": "textarea"},
        ],
    },
]


def schema_by_key(key: str) -> dict[str, Any] | None:
    for section in SECTION_SCHEMA:
        if section["key"] == key:
            return section
    return None


def validate_section(key: str, data: Any) -> tuple[bool, str]:
    """Перевіряє, що дані розділу відповідають схемі."""

    section = schema_by_key(key)
    if section is None:
        return False, f"Невідомий розділ: {key}"

    section_type = section["type"]

    if section_type == "text":
        if not isinstance(data, str):
            return False, "Розділ має містити текст."
        return True, ""

    if section_type in ("object", "records"):
        expected = dict if section_type == "object" else list
        if not isinstance(data, expected):
            return False, (
                "Розділ має містити об'єкт."
                if section_type == "object"
                else "Розділ має містити список записів."
            )

    if section_type == "records":
        required = [
            field["name"]
            for field in section["fields"]
            if field["type"] in ("text", "textarea")
        ]
        for index, item in enumerate(data, start=1):
            if not isinstance(item, dict):
                return False, f"Запис №{index} має бути об'єктом."
            for name in required:
                if not isinstance(item.get(name, ""), str):
                    return False, f"Поле «{name}» запису №{index} має бути текстом."

    if section_type == "object":
        for field in section["fields"]:
            name = field["name"]
            value = data.get(name)
            if field["type"] == "list" and value is not None and not isinstance(value, list):
                return False, f"Поле «{field['label']}» має містити список."
            if field["type"] in ("text", "textarea") and value is not None and not isinstance(value, str):
                return False, f"Поле «{field['label']}» має бути текстом."

        # --- Вкладені records-поля (наприклад, розклад занять) ---------------
        for field in section["fields"]:
            if field["type"] != "records":
                continue
            value = data.get(field["name"], [])
            if value in ("", None):
                continue
            if not isinstance(value, list):
                return False, f"«{field['label']}» має містити список записів."
            sub_fields = [f["name"] for f in field["fields"]]
            for index, item in enumerate(value, start=1):
                if not isinstance(item, dict):
                    return False, f"Запис №{index} розділу «{field['label']}» має бути об'єктом."
                for name in sub_fields:
                    if not isinstance(item.get(name, ""), str):
                        return False, f"Поле «{name}» запису №{index} має бути текстом."

    return True, ""
