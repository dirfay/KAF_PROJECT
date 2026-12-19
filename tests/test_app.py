"""Автоматичні тести веб-частини KAF_PROJECT.

Запуск:  pytest -q
Повний RAG-тест (потрібна Ollama):  RUN_RAG_TESTS=1 pytest -q
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

# --- Фікстура: ізольовані тимчасові дані (сайт не чіпаємо) -----------------


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """TestClient із копією site_content.json у тимчасовому каталозі."""

    from app import main as app_main

    test_data_dir = tmp_path / "data"
    test_data_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(DATA_DIR / "site_content.json", test_data_dir / "site_content.json")

    monkeypatch.setattr(app_main, "DATA_PATH", test_data_dir / "site_content.json")
    monkeypatch.setattr(
        app_main, "QUESTION_LOGS_PATH", test_data_dir / "question_logs.json"
    )

    with TestClient(app_main.app) as test_client:
        yield test_client


def auth():
    """Облікові дані адмінки з конфігу (ті самі, що й у застосунку)."""

    from app.config import ADMIN_PASS, ADMIN_USER

    return (ADMIN_USER, ADMIN_PASS)


PAGES = [
    "/",
    "/programs",
    "/science",
    "/news",
    "/abiturients",
    "/schedule",
    "/contacts",
    "/internships",
    "/staff",
    "/search?q=розклад",
    "/search?q=zzzz_no_such_text",
]


# --- 1. Усі сторінки відкриваються ------------------------------------------


@pytest.mark.parametrize("path", PAGES)
def test_page_returns_200(client, path):
    response = client.get(path)
    assert response.status_code == 200, f"{path} -> {response.status_code}"


def test_home_has_no_placeholder_pdf_link(client):
    response = client.get("/")
    assert 'href="#">Графіки' not in response.text
    assert "hrafiky-navchalnoho-protsesu" in response.text


def test_home_injects_assistant_config(client):
    response = client.get("/")
    assert "KAF_ASSISTANT_CONFIG" in response.text


def test_base_sidebar_uses_content_contacts(client):
    """Бічна колонка рендерить email із даних, а не лише хардкод."""

    response = client.get("/")
    assert "kaf_ai@tntu.edu.ua" in response.text


# --- 2. /health -------------------------------------------------------------


def test_health_ready(client):
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] in ("ready", "degraded")
    assert payload["checks"]["data"]["ok"] is True
    assert payload["checks"]["knowledge"]["ok"] is True


def test_head_requests_allowed(client):
    """HEAD-запити мають повертати 200 (моніторинг, curl -I)."""
    for path in ("/", "/news", "/schedule"):
        response = client.head(path)
        assert response.status_code == 200, path


# --- 3. Адмінка: авторизація ------------------------------------------------


def test_admin_requires_auth(client):
    assert client.get("/admin").status_code == 401


def test_admin_ok_with_auth(client):
    response = client.get("/admin", auth=auth())
    assert response.status_code == 200
    assert "admin-tab" in response.text
    assert "admin/save-section" in response.text


# --- 4. Адмінка: збереження розділу -----------------------------------------


def test_save_section_updates_content(client):
    response = client.post(
        "/admin/save-section",
        data={
            "section": "announcement",
            "active": "announcement",
            "data": json.dumps("Тестове оголошення"),
        },
        auth=auth(),
    )
    assert response.status_code == 200
    assert "збережено" in response.text

    # Дані реально записані у файл
    from app import main as app_main

    stored = json.loads(app_main.DATA_PATH.read_text(encoding="utf-8"))
    assert stored["announcement"] == "Тестове оголошення"

    # І відображаються на головній
    assert "Тестове оголошення" in client.get("/").text


def test_save_section_rejects_wrong_type(client):
    response = client.post(
        "/admin/save-section",
        data={
            "section": "announcement",
            "active": "announcement",
            "data": json.dumps(["not", "a", "string"]),
        },
        auth=auth(),
    )
    assert response.status_code == 200
    assert "Помилка" in response.text

    from app import main as app_main

    stored = json.loads(app_main.DATA_PATH.read_text(encoding="utf-8"))
    assert stored["announcement"] != json.dumps(["not", "a", "string"])


def test_save_section_rejects_unknown_section(client):
    response = client.post(
        "/admin/save-section",
        data={"section": "nope", "active": "", "data": json.dumps("x")},
        auth=auth(),
    )
    assert response.status_code == 200
    assert "Невідомий розділ" in response.text


def test_save_section_records_list(client):
    """Розділ-список записів (новини) зберігається коректно."""

    records = [
        {"date": "2026-12-01", "title": "Тестова новина", "slug": "test", "body": "Текст"}
    ]
    response = client.post(
        "/admin/save-section",
        data={
            "section": "news",
            "active": "news",
            "data": json.dumps(records, ensure_ascii=False),
        },
        auth=auth(),
    )
    assert response.status_code == 200
    assert "збережено" in response.text

    from app import main as app_main

    stored = json.loads(app_main.DATA_PATH.read_text(encoding="utf-8"))
    assert stored["news"][0]["title"] == "Тестова новина"


# --- 5. Адмінка: повний JSON ------------------------------------------------


def test_save_raw_json_ok(client):
    from app import main as app_main

    content = json.loads(app_main.DATA_PATH.read_text(encoding="utf-8"))
    content["announcement"] = "JSON шлях"

    response = client.post(
        "/admin/save",
        data={"json_text": json.dumps(content, ensure_ascii=False)},
        auth=auth(),
    )
    assert response.status_code == 200
    assert "JSON збережено" in response.text

    stored = json.loads(app_main.DATA_PATH.read_text(encoding="utf-8"))
    assert stored["announcement"] == "JSON шлях"


def test_save_raw_json_invalid_shows_error(client):
    response = client.post(
        "/admin/save", data={"json_text": "{bad json"}, auth=auth()
    )
    assert response.status_code == 200
    assert "Некоректний JSON" in response.text


# --- 6. Пошук ----------------------------------------------------------------


def test_search_finds_schedule(client):
    response = client.get("/search", params={"q": "розклад"})
    assert response.status_code == 200
    assert "search-result-item" in response.text


def test_search_no_results_is_graceful(client):
    response = client.get("/search", params={"q": "абракадабра_123"})
    assert response.status_code == 200
    assert "нічого не знайдено" in response.text


# --- 7. Keyword-асистент /ask ----------------------------------------------


def test_ask_returns_answer(client):
    response = client.post("/ask", json={"question": "який email кафедри"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["answer"]
    assert payload["status"] in ("found", "not_found")


def test_ask_empty_question(client):
    response = client.post("/ask", json={"question": "   "})
    assert response.status_code == 200
    assert response.json()["status"] == "validation"


# --- 8. Форма контактів ------------------------------------------------------


def test_contacts_post_saves_submission(client, tmp_path):
    from app import main as app_main

    response = client.post(
        "/contacts",
        data={
            "name": "Тест",
            "email": "t@example.com",
            "subject": "Тема",
            "message": "Повідомлення",
        },
    )
    assert response.status_code == 200
    assert "надіслано" in response.text

    submissions = json.loads(
        app_main.DATA_PATH.parent.joinpath("contact_submissions.json").read_text(
            encoding="utf-8"
        )
    )
    assert submissions[-1]["email"] == "t@example.com"

    # Повідомлення видно в адмінпанелі (вкладка «Повідомлення»)
    admin_html = client.get("/admin", auth=auth()).text
    assert "Повідомлення" in admin_html
    assert "t@example.com" in admin_html


def test_contacts_post_validates(client):
    response = client.post(
        "/contacts", data={"name": "", "email": "bad", "message": ""}
    )
    assert response.status_code == 200
    assert "Помилка" in response.text


# --- 8b. Сторінка колективу ---------------------------------------------------


def test_staff_page_shows_members(client):
    response = client.get("/staff")
    assert response.status_code == 200
    assert "Яцишин Василь Володимирович" in response.text
    assert "staff-card" in response.text


def test_staff_in_nav_and_search(client):
    home_html = client.get("/").text
    assert 'href="http://testserver/staff"' in home_html or 'href="/staff"' in home_html

    response = client.get("/search", params={"q": "Яцишин"})
    assert response.status_code == 200
    assert "search-result-item" in response.text


def test_ask_finds_staff_member(client):
    response = client.post("/ask", json={"question": "хто Яцишин"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "found"
    assert "Яцишин" in payload["answer"]


def test_ask_staff_general_question(client):
    """Запит «хто викладає» без імені веде на сторінку колективу."""

    response = client.post("/ask", json={"question": "хто викладає на кафедрі"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "found"
    assert "Колектив" in payload["answer"]
    assert "Джерело" not in payload["answer"]


def test_ask_faq_picks_best_match(client):
    """Запит про графік прийому не «перехоплюється» відповіддю про email."""

    response = client.post("/ask", json={"question": "який графік прийому кафедри"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "found"
    assert "10:00" in payload["answer"]


def test_resources_page_renders(client):
    """Сторінка «Корисні ресурси» відкривається і показує групи посилань."""

    response = client.get("/resources")
    assert response.status_code == 200
    assert "resources-card" in response.text
    assert "Графіки навчального процесу" in response.text
    assert "Психологічна підтримка" in response.text
    assert "data/" not in response.text
    assert "site_content" not in response.text


def test_resources_in_nav_and_search(client):
    """Посилання «Ресурси» є в меню, і сторінка знаходиться через пошук."""

    home_html = client.get("/").text
    assert 'href="http://testserver/resources"' in home_html or 'href="/resources"' in home_html

    response = client.get("/search", params={"q": "графіки навчального процесу"})
    assert response.status_code == 200
    assert "search-result-item" in response.text


def test_ask_resources_question(client):
    """Питання про графіки навчального процесу веде на ресурси."""

    response = client.post("/ask", json={"question": "де графіки навчального процесу"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "found"
    assert payload["source"] == "resources"
    assert "hrafiky-navchalnoho-protsesu" in payload["answer"]


def test_resources_section_editable_in_admin(client):
    """Розділ «Корисні ресурси» є в адмінці і зберігається через редактор."""

    response = client.get("/admin", auth=auth())
    assert "Корисні ресурси" in response.text

    data = {
        "intro": "Тестовий вступ.",
        "links": [
            {
                "group": "Тест",
                "title": "Тестовий ресурс",
                "url": "https://example.com/",
                "note": "Опис",
            }
        ],
    }
    response = client.post(
        "/admin/save-section",
        data={
            "section": "resources",
            "active": "resources",
            "data": json.dumps(data, ensure_ascii=False),
        },
        auth=auth(),
    )
    assert response.status_code == 200
    assert "збережено" in response.text

    from app import main as app_main

    stored = json.loads(app_main.DATA_PATH.read_text(encoding="utf-8"))
    assert stored["resources"]["links"][0]["title"] == "Тестовий ресурс"


def test_staff_section_editable_in_admin(client):
    """Розділ «Колектив кафедри» є в адмінці і зберігається через редактор."""

    response = client.get("/admin", auth=auth())
    assert "Колектив кафедри" in response.text

    data = {
        "intro": "Тестовий вступ.",
        "members": [
            {
                "group": "Штатні працівники",
                "name": "Тестовий Викладач",
                "rank": "к.т.н.",
                "role": "Доцент",
                "photo": "",
                "cv": "",
            }
        ],
    }
    response = client.post(
        "/admin/save-section",
        data={
            "section": "staff",
            "active": "staff",
            "data": json.dumps(data, ensure_ascii=False),
        },
        auth=auth(),
    )
    assert response.status_code == 200
    assert "збережено" in response.text

    from app import main as app_main

    stored = json.loads(app_main.DATA_PATH.read_text(encoding="utf-8"))
    assert stored["staff"]["members"][0]["name"] == "Тестовий Викладач"

    assert "Тестовий Викладач" in client.get("/staff").text


# --- 9. Порожнє питання до RAG ------------------------------------------------


def test_ask_rag_empty_question(client):
    response = client.post("/ask-rag", json={"question": ""})
    assert response.status_code == 400


# --- 10. Повний RAG (потрібна Ollama; за замовчуванням вимкнено) -------------

@pytest.mark.skipif(
    os.getenv("RUN_RAG_TESTS") != "1",
    reason="потрібна запущена Ollama; RUN_RAG_TESTS=1 щоб увімкнути",
)
def test_ask_rag_end_to_end(client):
    response = client.post(
        "/ask-rag", json={"question": "Які освітні програми є на кафедрі?"}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["answer"]


# --- 11. Схема відповіді /ask-rag для UI (метод, джерела) ----------------------


def test_ask_rag_fallback_schema_for_ui(client, monkeypatch):
    """Фолбек: UI отримує sources (список) і retrieval_method."""

    import app.rag_api as rag_api

    def _unavailable(*args, **kwargs):
        raise RuntimeError("Ollama недоступна (тест фолбеку)")

    monkeypatch.setattr(rag_api, "answer_with_rag", _unavailable)

    response = client.post("/ask-rag", json={"question": "Тестове питання"})
    assert response.status_code == 200

    payload = response.json()
    assert payload["success"] is True
    assert payload["fallback"] is True
    assert payload["retrieval_method"] == "keyword_fallback"
    assert isinstance(payload["sources"], list)
    assert payload["answer"]


def test_ask_rag_sources_passed_to_ui(client, monkeypatch):
    """Успіх: джерела з назвами та RRF-скорами потрапляють у відповідь."""

    import app.rag_api as rag_api

    fake_result = {
        "success": True,
        "answer": "Тестова відповідь асистента.",
        "model": "test-model",
        "retrieval_method": "hybrid_rrf",
        "retrieval_latency_seconds": 0.1,
        "generation_latency_seconds": 0.2,
        "latency_seconds": 0.3,
        "sources": [
            {
                "source_id": "programs",
                "title": "Освітні програми",
                "url": "/programs",
                "score": 0.05,
            }
        ],
    }

    monkeypatch.setattr(rag_api, "answer_with_rag", lambda *a, **k: fake_result)

    response = client.post("/ask-rag", json={"question": "Тестове питання"})
    assert response.status_code == 200

    payload = response.json()
    assert payload["retrieval_method"] == "hybrid_rrf"
    assert payload["answer"] == "Тестова відповідь асистента."
    assert payload["model"] == "test-model"
    assert len(payload["sources"]) == 1
    assert payload["sources"][0]["title"] == "Освітні програми"
    assert payload["sources"][0]["score"] == 0.05
