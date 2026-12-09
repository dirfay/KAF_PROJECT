from app.rag_api import router as rag_router
from app.admin_schema import SECTION_SCHEMA, validate_section
from app.config import (
    ADMIN_PASS,
    ADMIN_USER,
    ADMIN_PASSWORD_IS_DEFAULT,
    DATA_DIR,
    BASE_DIR as PROJECT_BASE_DIR,
    ollama_status,
)
from pydantic import BaseModel
from typing import Optional
from fastapi import FastAPI, Request, Form, HTTPException, Depends, Query
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pathlib import Path
from datetime import datetime
from contextlib import asynccontextmanager
import json
import logging
import os
import secrets
import shutil


BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = DATA_DIR / "site_content.json"
QUESTION_LOGS_PATH = DATA_DIR / "question_logs.json"

logger = logging.getLogger("kaf")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Попередження при старті застосунку."""

    if ADMIN_PASSWORD_IS_DEFAULT:
        logger.warning(
            "ADMIN_PASS не задано — використовуються типові облікові дані "
            "admin/changeme. Задайте ADMIN_USER і ADMIN_PASS у середовищі "
            "перед публічним розгортанням."
        )

    yield


class HeadAPIRoute(APIRoute):
    """Маршрут, що дозволяє HEAD для GET-запитів (моніторинг, curl -I)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "GET" in self.methods:
            self.methods.add("HEAD")


app = FastAPI(title="KAF Project Demo", lifespan=lifespan)
app.router.route_class = HeadAPIRoute
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

security = HTTPBasic()



def check_admin(creds: HTTPBasicCredentials = Depends(security)):
    user_ok = secrets.compare_digest(creds.username or "", ADMIN_USER)
    pass_ok = secrets.compare_digest(creds.password or "", ADMIN_PASS)
    if not (user_ok and pass_ok):
        raise HTTPException(status_code=401, detail="Unauthorized")
    return True


def ensure_data_folder():
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)


def ensure_logs_file():
    ensure_data_folder()
    if not QUESTION_LOGS_PATH.exists():
        with open(QUESTION_LOGS_PATH, "w", encoding="utf-8") as f:
            json.dump([], f, ensure_ascii=False, indent=2)


def load_site_content():
    ensure_data_folder()
    try:
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        initial = {
            "announcement": "Набір на нову магістерську програму з ШІ відкрито. Деталі — у розділі «Освітні програми».",
            "news": [
                {
                    "date": "2025-10-01",
                    "title": "Відкрито набір на магістратуру",
                    "slug": "magistr-nabor",
                    "body": "Деталі про програму і вимоги до вступу..."
                },
                {
                    "date": "2025-09-20",
                    "title": "Участь у конференції",
                    "slug": "conf-2025",
                    "body": "Наші викладачі представили результати на міжнародній конференції."
                }
            ],
            "contacts": {
                "department_name": "Кафедра систем Штучного Інтелекту та Аналізу Даних",
                "university_name": "Тернопільський національний технічний університет імені Івана Пулюя",
                "address": "ТНТУ, вул. Руська, 56, корп.2, к.62",
                "phone": "+380931991085",
                "email": "kaf_ai@tntu.edu.ua",
                "office_hours": "Понеділок — П'ятниця: 10:00 — 12:00",
                "keywords": ["контакти", "адреса", "телефон", "email", "пошта", "де знаходиться", "де кафедра"]
            },
            "faq": [],
            "programs": [],
            "admission": {},
            "internships": {},
            "science": {},
            "assistant": {
                "welcome_title": "Вітаю! Я асистент кафедри.",
                "welcome_text": "Я можу допомогти з питаннями про вступ, освітні програми, контакти, графік прийому, стажування, наукову діяльність та новини кафедри.",
                "example_questions": [
                    "Як вступити?",
                    "Де знаходиться кафедра?",
                    "Які є освітні програми?"
                ],
                "fallback_answer": "Я поки не знайшов точної відповіді у локальній базі сайту. Спробуйте уточнити запит або перегляньте розділи «Абітурієнту», «Освітні програми» чи «Контакти»."
            }
        }
        with open(DATA_PATH, "w", encoding="utf-8") as f:
            json.dump(initial, f, ensure_ascii=False, indent=2)
        return initial


def backup_content():
    if DATA_PATH.exists():
        bak = DATA_PATH.with_suffix(DATA_PATH.suffix + ".bak")
        shutil.copy2(DATA_PATH, bak)


def render_template(name: str, request: Request, **ctx):
    ctx.setdefault("current_year", datetime.now().year)
    ctx.setdefault("content", load_site_content())
    ctx.setdefault("request", request)
    return templates.TemplateResponse(
        request=request,
        name=name,
        context=ctx,
    )


def load_question_logs():
    ensure_logs_file()
    try:
        with open(QUESTION_LOGS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            return []
    except Exception:
        return []


def save_question_log(question: str, url: Optional[str], title: Optional[str], source: str, status: str):
    logs = load_question_logs()
    logs.append(
        {
            "question": question,
            "timestamp": datetime.now().isoformat(),
            "url": url or "",
            "title": title or "",
            "source": source,
            "status": status
        }
    )
    with open(QUESTION_LOGS_PATH, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)


def normalize_text(value):
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(normalize_text(v) for v in value)
    if isinstance(value, dict):
        return " ".join(normalize_text(v) for v in value.values())
    return str(value)


def tokenize_question(question: str):
    cleaned = (
        question.lower()
        .replace("?", " ")
        .replace("!", " ")
        .replace(".", " ")
        .replace(",", " ")
        .replace(":", " ")
        .replace(";", " ")
        .replace("(", " ")
        .replace(")", " ")
        .replace("«", " ")
        .replace("»", " ")
        .replace('"', " ")
        .replace("'", " ")
    )
    words = [w.strip() for w in cleaned.split() if len(w.strip()) > 2]
    return words


def contains_any_keyword(question: str, keywords):
    if not keywords:
        return False
    q = question.lower()
    for keyword in keywords:
        if str(keyword).lower() in q:
            return True
    return False


def question_matches_text(question: str, text: str):
    words = tokenize_question(question)
    text_lower = text.lower()
    if not words:
        return False
    matches = sum(1 for w in words if w in text_lower)
    return matches > 0


def search_faq(question: str, faq_list):
    q_lower = question.lower()
    words = tokenize_question(question)
    if not words:
        return None, None

    best_answer = None
    best_score = 0
    for entry in faq_list:
        faq_q = str(entry.get("q", "")).strip().lower()
        faq_a = str(entry.get("a", "")).strip()
        if not faq_q or not faq_a:
            continue
        if faq_q == q_lower:
            return faq_a, "faq"
        if faq_q in q_lower:
            return faq_a, "faq"

        score = sum(1 for w in words if w in faq_q)
        if score > best_score:
            best_score = score
            best_answer = faq_a

    if best_answer:
        return best_answer, "faq"
    return None, None


def search_contacts(question: str, contacts):
    if not isinstance(contacts, dict):
        return None, None

    keywords = contacts.get("keywords", [])
    contacts_text = normalize_text(contacts)

    if contains_any_keyword(question, keywords) or question_matches_text(question, contacts_text):
        address = contacts.get("address", "Адресу не вказано.")
        phone = contacts.get("phone", "Телефон не вказано.")
        email = contacts.get("email", "Email не вказано.")
        office_hours = contacts.get("office_hours", "Графік не вказано.")
        answer = (
            f"Контакти кафедри:\n"
            f"Адреса: {address}\n"
            f"Телефон: {phone}\n"
            f"Email: {email}\n"
            f"Графік прийому: {office_hours}"
        )
        return answer, "contacts"

    return None, None


def search_programs(question: str, programs):
    if not isinstance(programs, list):
        return None, None

    for program in programs:
        program_text = normalize_text(program)
        keywords = program.get("keywords", [])
        if contains_any_keyword(question, keywords) or question_matches_text(question, program_text):
            level = program.get("level", "Рівень не вказано")
            title = program.get("title", "Назву не вказано")
            description = program.get("description", "Опис відсутній")
            answer = (
                f"Освітня програма:\n"
                f"Рівень: {level}\n"
                f"Назва: {title}\n"
                f"Опис: {description}"
            )
            return answer, f"programs: {title}"

    return None, None


def search_section_dict(question: str, section_data: dict, section_name: str, default_title: str):
    if not isinstance(section_data, dict) or not section_data:
        return None, None

    keywords = section_data.get("keywords", [])
    section_text = normalize_text(section_data)

    if contains_any_keyword(question, keywords) or question_matches_text(question, section_text):
        summary = section_data.get("summary", "")
        details = section_data.get("details", "")
        how_to_apply = normalize_text(section_data.get("how_to_apply", ""))
        documents = normalize_text(section_data.get("documents", ""))
        entry_exams = normalize_text(section_data.get("entry_exams", ""))
        tuition = normalize_text(section_data.get("tuition", ""))
        dormitory = normalize_text(section_data.get("dormitory", ""))
        partners = normalize_text(section_data.get("partners", ""))
        activities = normalize_text(section_data.get("activities", ""))

        parts = []
        if summary:
            parts.append(summary)
        if details:
            parts.append(details)
        if how_to_apply:
            parts.append(f"Як податися: {how_to_apply}")
        if documents:
            parts.append(f"Документи: {documents}")
        if entry_exams:
            parts.append(f"Вступні вимоги: {entry_exams}")
        if tuition:
            parts.append(f"Навчання: {tuition}")
        if dormitory:
            parts.append(f"Гуртожиток: {dormitory}")
        if partners:
            parts.append(f"Партнери: {partners}")
        if activities:
            parts.append(f"Напрями або активності: {activities}")

        answer = "\n".join([p for p in parts if p]).strip()
        if not answer:
            answer = default_title

        return answer, section_name

    return None, None


def search_staff(question: str, staff_section):
    if not isinstance(staff_section, dict):
        return None, None

    members = staff_section.get("members", [])
    if not isinstance(members, list) or not members:
        return None, None

    for member in members:
        if not isinstance(member, dict):
            continue
        member_text = normalize_text(member)
        if question_matches_text(question, member_text):
            name = member.get("name", "Працівник кафедри")
            parts = [name]
            if member.get("role"):
                parts.append(member["role"])
            if member.get("rank"):
                parts.append(member["rank"])
            answer = " — ".join(parts)
            answer += "\nСторінка колективу: розділ «Колектив»."
            return answer, f"staff: {name}"

    return None, None


def search_staff_generic(question: str, staff_section):
    """Загальні запити на кшталт «хто викладає» (без конкретного прізвища)."""

    if not isinstance(staff_section, dict):
        return None, None

    members = staff_section.get("members", [])
    if not isinstance(members, list) or not members:
        return None, None

    # --- Завідувач / керівник кафедри ---------------------------------------
    if contains_any_keyword(
        question,
        ("завідувач", "керує кафедрою", "керівник кафедр"),
    ):
        for member in members:
            if not isinstance(member, dict):
                continue
            role = str(member.get("role", ""))
            if role.lower().startswith("завідувач"):
                parts = [member.get("name", ""), role]
                if member.get("rank"):
                    parts.append(member["rank"])
                answer = " — ".join(p for p in parts if p)
                answer += "\nСторінка колективу: розділ «Колектив»."
                return answer, f"staff: {member.get('name', '')}"

    if not contains_any_keyword(
        question,
        ("хто виклада", "хто викладач", "склад кафедри", "колектив кафедри", "працівники кафедри"),
    ):
        return None, None

    count = len(members)
    group_count = len(
        {m.get("group", "") for m in members if isinstance(m, dict) and m.get("group")}
    )
    answer = (
        f"На кафедрі {count} працівників, об'єднаних у {group_count} групи: "
        "завідувачі, професори, доценти та викладачі.\n"
        "Повний склад із посадами, науковими ступенями та посиланнями "
        "на сторінки CV — у розділі «Колектив»."
    )
    return answer, "staff"


def search_resources(question: str, resources_section):
    """Зовнішні ресурси: графіки, вступ, документи, підтримка."""

    if not isinstance(resources_section, dict):
        return None, None

    links = resources_section.get("links", [])
    if not isinstance(links, list) or not links:
        return None, None

    if not contains_any_keyword(
        question,
        (
            "графік навчального", "графіки навчального", "калькулятор",
            "психологічн", "бібліотек", "правила прийому", "вартість навчання",
            "підготовче відділення", "аспірантур", "зовнішн", "корисні ресурси",
            "посилання для", "документи для вступу",
        ),
    ):
        return None, None

    words = set(tokenize_question(question))
    matched = []
    for link in links:
        if not isinstance(link, dict):
            continue
        hint = f"{link.get('title', '')} {link.get('note', '')} {link.get('group', '')}"
        if words and any(w in hint.lower() for w in words):
            matched.append(link)

    if not matched:
        matched = [l for l in links if isinstance(l, dict)][:3]

    lines = ["Корисні зовнішні ресурси:"]
    for link in matched[:3]:
        title = link.get("title", "Ресурс")
        note = link.get("note", "")
        url = link.get("url", "")
        entry = f"— {title}" + (f": {note}" if note else "")
        if url:
            entry += f"\n  {url}"
        lines.append(entry)

    lines.append("Повний перелік — у розділі «Корисні ресурси».")
    return "\n".join(lines), "resources"


def search_news(question: str, news_list):
    if not isinstance(news_list, list):
        return None, None

    for item in news_list:
        item_text = normalize_text(item)
        if question_matches_text(question, item_text):
            title = item.get("title", "Новина")
            body = item.get("body", "Опис відсутній")
            date = item.get("date", "Дата не вказана")
            answer = f"Новина від {date}: {title}\n{body}"
            return answer, f"news: {title}"

    return None, None


@app.get("/", response_class=HTMLResponse, name="home")
async def home(request: Request):
    return render_template("home.html", request)


@app.get("/contacts", response_class=HTMLResponse, name="contacts")
async def contacts(request: Request):
    return render_template("contacts.html", request)


@app.post("/contacts", name="post_contacts")
async def post_contacts(
    request: Request,
    name: str = Form(None),
    email: str = Form(None),
    subject: str = Form(None),
    message: str = Form(None)
):
    errors = []

    name = (name or "").strip()
    email = (email or "").strip()
    subject = (subject or "").strip()
    message = (message or "").strip()

    if not name:
        errors.append("Вкажіть, будь ласка, ім'я.")
    if not email or "@" not in email:
        errors.append("Вкажіть коректну електронну пошту.")
    if not message:
        errors.append("Напишіть, будь ласка, повідомлення.")

    form_data = {
        "name": name,
        "email": email,
        "subject": subject,
        "message": message,
    }

    if errors:
        return render_template(
            "contacts.html",
            request,
            form_error=" ".join(errors),
            form_data=form_data,
        )

    ensure_data_folder()
    submissions_path = DATA_PATH.parent / "contact_submissions.json"
    submissions = []

    try:
        if submissions_path.exists():
            with open(submissions_path, "r", encoding="utf-8") as f:
                submissions = json.load(f)
    except Exception:
        submissions = []

    submission = dict(form_data)
    submission["timestamp"] = datetime.now().isoformat()

    submissions.append(submission)

    with open(submissions_path, "w", encoding="utf-8") as f:
        json.dump(submissions, f, ensure_ascii=False, indent=2)

    return render_template(
        "contacts.html",
        request,
        saved=True,
        form_data=form_data,
    )


@app.get("/news", response_class=HTMLResponse, name="news")
async def news(request: Request, q: str = Query("", alias="q")):
    content = load_site_content()
    news_list = content.get("news", [])

    if q:
        ql = q.lower()
        news_list = [
            n for n in news_list
            if ql in n.get("title", "").lower() or ql in n.get("body", "").lower()
        ]

    return render_template(
        "news.html",
        request,
        news_list=news_list,
        query=q,
    )


@app.get("/programs", response_class=HTMLResponse, name="programs")
async def programs(request: Request):
    return render_template("programs.html", request)


@app.get("/abiturients", response_class=HTMLResponse, name="abiturients")
async def abiturients(request: Request):
    return render_template("abiturients.html", request)


@app.get("/science", response_class=HTMLResponse, name="science")
async def science(request: Request):
    return render_template("science.html", request)


@app.get("/schedule", response_class=HTMLResponse, name="schedule")
async def schedule(request: Request):
    return render_template("schedule.html", request)


@app.get("/internships", response_class=HTMLResponse, name="internships")
async def internships(request: Request):
    return render_template("internships.html", request)


@app.get("/staff", response_class=HTMLResponse, name="staff")
async def staff(request: Request):
    return render_template("staff.html", request)


@app.get("/resources", response_class=HTMLResponse, name="resources")
async def resources(request: Request):
    return render_template("resources.html", request)


class AskPayload(BaseModel):
    question: str
    url: Optional[str] = None
    title: Optional[str] = None


def keyword_answer(
    question: str,
    url: Optional[str] = None,
    title: Optional[str] = None,
    save_log: bool = True,
) -> dict:
    """Keyword-пошук відповіді по data/site_content.json.

    Використовується маршрутом /ask і як fallback для /ask-rag,
    якщо локальна LLM недоступна.
    """

    q = (question or "").strip()
    if not q:
        return {
            "answer": "Напишіть, будь ласка, коротке питання.",
            "source": "validation",
            "status": "validation",
        }

    content = load_site_content()

    generic_staff_answer, generic_staff_source = search_staff_generic(
        q, content.get("staff", {})
    )
    if generic_staff_answer:
        if save_log:
            save_question_log(q, url, title, generic_staff_source, "found")
        return {
            "answer": generic_staff_answer,
            "source": generic_staff_source,
            "status": "found",
        }

    checks = (
        ("resources", search_resources, content.get("resources", {}), None),
        ("faq", search_faq, content.get("faq", []), None),
        ("contacts", search_contacts, content.get("contacts", {}), None),
        ("programs", search_programs, content.get("programs", []), None),
        (
            "admission",
            search_section_dict,
            content.get("admission", {}),
            (
                "admission",
                "Інформація про вступ доступна у розділі «Абітурієнту».",
            ),
        ),
        (
            "internships",
            search_section_dict,
            content.get("internships", {}),
            (
                "internships",
                "Інформація про стажування доступна у розділі «Практики та стажування».",
            ),
        ),
        (
            "science",
            search_section_dict,
            content.get("science", {}),
            (
                "science",
                "Інформація про наукову діяльність доступна у розділі «Наука».",
            ),
        ),
        (
            "schedule",
            search_section_dict,
            content.get("schedule", {}),
            (
                "schedule",
                "Інформація про розклад доступна у розділі «Розклад».",
            ),
        ),
        ("staff", search_staff, content.get("staff", {}), None),
        ("news", search_news, content.get("news", []), None),
    )

    for _, func, data, extra in checks:
        if extra is None:
            answer, source = func(q, data)
        else:
            answer, source = func(q, data, extra[0], extra[1])

        if answer:
            if save_log:
                save_question_log(q, url, title, source, "found")
            return {"answer": answer, "source": source, "status": "found"}

    fallback_answer = content.get("assistant", {}).get(
        "fallback_answer",
        "Я поки не знайшов точної відповіді у локальній базі сайту. "
        "Спробуйте уточнити запит.",
    )

    if save_log:
        save_question_log(q, url, title, "fallback", "not_found")

    return {"answer": fallback_answer, "source": "fallback", "status": "not_found"}


@app.post("/ask", response_class=JSONResponse, name="ask")
async def ask_endpoint(payload: AskPayload):
    return JSONResponse(keyword_answer(payload.question, payload.url, payload.title))


# --- Загальний пошук по сайту ------------------------------------------------

STATIC_PAGE_INDEX = (
    {"title": "Освітні програми", "route": "programs",
     "text": "освітні програми бакалавр магістр спеціальність системний аналіз штучний інтелект навчання"},
    {"title": "Наукова діяльність", "route": "science",
     "text": "наука дослідження конференції публікації проєкти наукова робота"},
    {"title": "Новини кафедри", "route": "news",
     "text": "новини події оголошення анонси конференції"},
    {"title": "Абітурієнту", "route": "abiturients",
     "text": "вступ абітурієнт документи вступні випробування навчання контракт бюджет гуртожиток"},
    {"title": "Контакти кафедри", "route": "contacts",
     "text": "контакти адреса телефон пошта графік прийому карта"},
    {"title": "Розклад занять", "route": "schedule",
     "text": "розклад пари заняття консультації екзамени сесія аудиторії"},
    {"title": "Практики та стажування", "route": "internships",
     "text": "практика стажування кар'єра партнери можливості напрями"},
    {"title": "Колектив кафедри", "route": "staff",
     "text": "колектив викладачі працівники склад кафедри завідувач доцент професор наукові ступені"},
    {"title": "Корисні ресурси", "route": "resources",
     "text": "ресурси посилання графіки навчального процесу вступ документи підтримка психологічна бібліотека"},
)


def search_site(query: str, limit: int = 20) -> list[dict]:
    """Пошук по структурованих даних сайту + службові сторінки."""

    q = (query or "").strip().lower()
    if not q:
        return []

    content = load_site_content()
    results: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def add(category: str, title: str, url: str, text: str) -> None:
        text = normalize_text(text).strip()
        if not text and not title:
            return

        haystack = f"{title}\n{text}".lower()
        if q not in haystack:
            return

        key = (title, url)
        if key in seen:
            return
        seen.add(key)

        position = text.lower().find(q)
        if position < 0:
            snippet = text[:160]
        else:
            start = max(0, position - 60)
            snippet = ("…" if start > 0 else "") + text[start:start + 180]

        results.append(
            {
                "category": category,
                "title": title,
                "url": url,
                "text": text,
                "snippet": snippet.strip() + ("…" if len(text) > 180 else ""),
                "in_title": q in title.lower(),
            }
        )

    add("Оголошення", "Оголошення сайту", "/", content.get("announcement", ""))

    for item in content.get("news", []):
        add(
            "Новина",
            item.get("title", "Новина"),
            "/news",
            f"{item.get('date', '')} {item.get('body', '')}",
        )

    for item in content.get("programs", []):
        add(
            "Програма",
            item.get("title", "Освітня програма"),
            "/programs",
            f"{item.get('level', '')} {item.get('description', '')} "
            f"{' '.join(item.get('keywords', []))}",
        )

    for item in content.get("faq", []):
        add(
            "FAQ",
            item.get("q", "Питання"),
            "/?assistant=1",
            f"{item.get('q', '')} {item.get('a', '')}",
        )

    for key, route, category in (
        ("admission", "/abiturients", "Вступ"),
        ("internships", "/internships", "Практики"),
        ("science", "/science", "Наука"),
        ("schedule", "/schedule", "Розклад"),
    ):
        section = content.get(key)
        if isinstance(section, dict):
            add(category, section.get("summary", category), route, section)

    contacts = content.get("contacts", {})
    if isinstance(contacts, dict):
        add(
            "Контакти",
            contacts.get("department_name", "Контакти кафедри"),
            "/contacts",
            contacts,
        )

    staff_section = content.get("staff", {})
    if isinstance(staff_section, dict):
        add(
            "Колектив",
            "Колектив кафедри",
            "/staff",
            f"{staff_section.get('intro', '')} {normalize_text(staff_section.get('members', []))}",
        )

        for member in staff_section.get("members", []):
            if not isinstance(member, dict):
                continue
            add(
                "Викладач",
                member.get("name", "Працівник кафедри"),
                "/staff",
                f"{member.get('role', '')} {member.get('rank', '')} {member.get('group', '')}",
            )

    resources_section = content.get("resources", {})
    if isinstance(resources_section, dict):
        links = resources_section.get("links", [])
        add(
            "Ресурси",
            "Корисні ресурси",
            "/resources",
            f"{resources_section.get('intro', '')} {normalize_text(links)}",
        )

        for link in links:
            if not isinstance(link, dict):
                continue
            add(
                "Ресурс",
                link.get("title", "Ресурс"),
                link.get("url", "/resources"),
                f"{link.get('group', '')} {link.get('note', '')}",
            )

    for page in STATIC_PAGE_INDEX:
        add("Сторінка", page["title"], f"/{page['route']}" if page["route"] != "home" else "/", page["text"])

    results.sort(key=lambda item: (not item["in_title"], item["category"]))
    return results[:limit]


@app.get("/search", response_class=HTMLResponse, name="search")
async def search(request: Request, q: str = Query("", alias="q")):
    results = search_site(q)
    return render_template(
        "search.html",
        request,
        query=q.strip(),
        results=results,
    )


# --- Адміністративна панель --------------------------------------------------

def load_contact_submissions() -> list:
    """Повідомлення з форми контактів (для адмінпанелі)."""

    path = DATA_PATH.parent / "contact_submissions.json"
    try:
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def _admin_context(request: Request, **extra) -> dict:
    content = load_site_content()
    ctx = {
        "request": request,
        "content": content,
        "content_json": json.dumps(content, ensure_ascii=False, indent=2),
        "sections": SECTION_SCHEMA,
        "submissions": load_contact_submissions(),
        "saved": False,
        "message": None,
        "error": None,
        "active": "announcement",
        "admin_password_is_default": ADMIN_PASSWORD_IS_DEFAULT,
    }
    ctx.update(extra)
    return ctx


def admin_response(request: Request, **extra):
    """TemplateResponse для адмінки у синтаксисі Starlette 1.x."""
    return templates.TemplateResponse(
        request=request,
        name="admin.html",
        context=_admin_context(request, **extra),
    )


@app.get("/admin", response_class=HTMLResponse, name="admin")
def admin_page(request: Request, ok: bool = Depends(check_admin)):
    return admin_response(request)


@app.post("/admin/save-section", response_class=HTMLResponse, name="admin_save_section")
def admin_save_section(
    request: Request,
    section: str = Form(...),
    data: str = Form(...),
    active: str = Form(""),
    ok: bool = Depends(check_admin),
):
    """Зберігає один розділ сховища знань (структурний редактор)."""

    try:
        payload = json.loads(data)
    except Exception as exc:
        return admin_response(
            request,
            error=f"Некоректні дані форми: {exc}",
            active=active or section,
        )

    valid, message = validate_section(section, payload)
    if not valid:
        return admin_response(request, error=message, active=active or section)

    content = load_site_content()
    ensure_data_folder()
    backup_content()
    content[section] = payload

    try:
        with open(DATA_PATH, "w", encoding="utf-8") as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
            f.write("\n")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Не вдалося зберегти: {exc}")

    from app.admin_schema import schema_by_key

    section_schema = schema_by_key(section) or {}
    title = section_schema.get("title", section)

    return admin_response(
        request,
        saved=True,
        message=f"Розділ «{title}» збережено.",
        active=active or section,
    )


@app.post("/admin/save", response_class=HTMLResponse, name="admin_save")
def admin_save(
    request: Request,
    json_text: str = Form(None),
    content: str = Form(None),
    ok: bool = Depends(check_admin),
):
    """Збереження повного JSON (вкладка «JSON»)."""

    raw = json_text if json_text is not None else content

    try:
        parsed = json.loads(raw or "")
        if not isinstance(parsed, dict):
            raise ValueError("Кореневий JSON має бути об'єктом.")
    except Exception as exc:
        return admin_response(
            request, error=f"Некоректний JSON: {exc}", active="raw"
        )

    ensure_data_folder()
    backup_content()

    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(parsed, f, ensure_ascii=False, indent=2)
        f.write("\n")

    return admin_response(
        request,
        saved=True,
        message="Повний JSON збережено.",
        active="raw",
    )


@app.post("/admin/reindex", response_class=HTMLResponse, name="admin_reindex")
def admin_reindex(request: Request, ok: bool = Depends(check_admin)):
    """Перебудова індексу асистента після правок контенту."""

    try:
        from reindex import reindex

        stats = reindex()
    except Exception as exc:
        return admin_response(
            request,
            error=f"Не вдалося оновити індекс: {exc}",
            active="index",
        )

    semantic_note = (
        ""
        if stats.get("semantic", True)
        else " Семантична модель недоступна — оновлено лише BM25."
    )

    return admin_response(
        request,
        saved=True,
        message=(
            f"Індекс асистента оновлено: {stats['total_records']} записів "
            f"(з сайту: {stats['site_records']}), "
            f"{stats['elapsed_seconds']} с."
            f"{semantic_note}"
        ),
        active="index",
    )


# --- Стан системи ------------------------------------------------------------

@app.get("/health", name="health")
def health():
    """Перевірка готовності: дані, база знань, Ollama."""

    data_file = DATA_DIR / "site_content.json"
    knowledge_file = PROJECT_BASE_DIR / "data" / "knowledge_documents.jsonl"
    bm25_file = PROJECT_BASE_DIR / "data" / "bm25_index.json"
    embeddings_file = PROJECT_BASE_DIR / "data" / "embeddings.json"

    data_ok = False
    data_sections = 0
    if data_file.exists():
        try:
            with open(data_file, "r", encoding="utf-8") as f:
                parsed = json.load(f)
            data_ok = isinstance(parsed, dict)
            data_sections = len(parsed) if data_ok else 0
        except Exception:
            data_ok = False

    checks = {
        "data": {"ok": data_ok, "sections": data_sections},
        "knowledge": {"ok": knowledge_file.exists(), "documents": knowledge_file},
        "bm25_index": {"ok": bm25_file.exists()},
        "embeddings": {"ok": embeddings_file.exists()},
        "ollama": ollama_status(),
    }
    checks["knowledge"]["documents"] = str(checks["knowledge"]["documents"])

    ready = (
        checks["data"]["ok"]
        and checks["knowledge"]["ok"]
        and checks["bm25_index"]["ok"]
        and checks["embeddings"]["ok"]
    )

    return {
        "status": "ready" if ready else "degraded",
        "ready": ready,
        "checks": checks,
        "admin_password_is_default": ADMIN_PASSWORD_IS_DEFAULT,
    }


app.include_router(rag_router)

