"""Централізована конфігурація KAF_PROJECT.

Усі значення задаються через змінні середовища (можна покласти у файл .env
поруч із проєктом). Ніяких секретів у коді немає.
"""

from __future__ import annotations

import os
from pathlib import Path

# Корінь репозиторію (там лежать data/, requirements.txt, README.md)
BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env_file(path: Path) -> None:
    """Простий читач .env без додаткових залежностей.

    Підтримує формат KEY=VALUE, коментарі # та лапки навколо значення.
    Вже задані змінні середовища не перезаписуються.
    """

    if not path.exists():
        return

    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return

    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key and key not in os.environ:
            os.environ[key] = value


# .env у корені проєкту (якщо є)
_load_env_file(BASE_DIR / ".env")


def env_str(name: str, default: str) -> str:
    return os.getenv(name, default) or default


def env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, "") or default)
    except ValueError:
        return default


def env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, "") or default)
    except ValueError:
        return default


# --- Адміністративний доступ ---------------------------------------------
ADMIN_USER = env_str("ADMIN_USER", "admin")
ADMIN_PASS = env_str("ADMIN_PASS", "changeme")
ADMIN_PASSWORD_IS_DEFAULT = ADMIN_PASS == "changeme"

# --- Сховище даних --------------------------------------------------------
# Каталог із site_content.json (за замовчуванням — data/ у корені проєкту)
DATA_DIR = Path(env_str("DATA_DIR", str(BASE_DIR / "data")))

# --- Ollama (локальна LLM) ------------------------------------------------
OLLAMA_API_URL = env_str("OLLAMA_URL", "http://localhost:11434")
OLLAMA_CHAT_URL = env_str(
    "OLLAMA_CHAT_URL",
    OLLAMA_API_URL.rstrip("/").replace("/api/chat", "") + "/api/chat",
)
OLLAMA_MODEL = env_str("OLLAMA_MODEL", "")  # порожньо = автопідбір
OLLAMA_TIMEOUT = env_float("OLLAMA_TIMEOUT", 120.0)

# Модель за замовчуванням, якщо нічого не вдалося визначити
DEFAULT_OLLAMA_MODEL = env_str("DEFAULT_OLLAMA_MODEL", "qwen3.5:4b")


def detect_ollama_model() -> str:
    """Повертає робочу модель Ollama.

    Порядок: OLLAMA_MODEL із середовища → перша встановлена чат-модель →
    DEFAULT_OLLAMA_MODEL.
    """

    if OLLAMA_MODEL:
        return OLLAMA_MODEL

    cached = getattr(detect_ollama_model, "_cached", None)
    if cached:
        return cached

    model = DEFAULT_OLLAMA_MODEL

    try:
        import urllib.request

        with urllib.request.urlopen(
            OLLAMA_API_URL.rstrip("/").replace("/api/chat", "") + "/api/tags",
            timeout=2.0,
        ) as response:
            tags = __import__("json").loads(response.read().decode("utf-8"))

        names = [
            item.get("name", "")
            for item in tags.get("models", [])
            if item.get("name")
        ]
        chat_models = [
            name for name in names if "embedding" not in name.lower()
        ]

        if chat_models:
            preferred = [
                name for name in chat_models if "4b" in name
            ]
            model = (preferred or chat_models)[0]
    except Exception:
        model = DEFAULT_OLLAMA_MODEL

    detect_ollama_model._cached = model
    return model


def ollama_status() -> dict:
    """Короткий стан Ollama для /health."""

    model = detect_ollama_model()

    try:
        import urllib.request

        with urllib.request.urlopen(
            OLLAMA_API_URL.rstrip("/").replace("/api/chat", "") + "/api/tags",
            timeout=2.0,
        ) as response:
            tags = __import__("json").loads(response.read().decode("utf-8"))

        installed = [
            item.get("name", "")
            for item in tags.get("models", [])
            if item.get("name")
        ]

        return {
            "reachable": True,
            "url": OLLAMA_API_URL,
            "model": model,
            "model_installed": model in installed or any(
                model == name.split(":")[0] for name in installed
            ),
            "installed_models": installed,
        }
    except Exception as exc:
        return {
            "reachable": False,
            "url": OLLAMA_API_URL,
            "model": model,
            "model_installed": False,
            "installed_models": [],
            "error": str(exc),
        }
