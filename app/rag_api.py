from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from rag import answer_with_rag


router = APIRouter()


class AskRagPayload(BaseModel):
    question: str
    url: str | None = None
    title: str | None = None


@router.post("/ask-rag")
def ask_rag(payload: AskRagPayload):
    question = (payload.question or "").strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Питання не може бути порожнім."
        )

    try:
        result = answer_with_rag(
            question,
            candidates=20,
            top_k=5
        )
    except Exception as exc:
        result = {
            "success": False,
            "error": str(exc),
            "sources": [],
        }

    if not result.get("success"):
        # Fallback: локальний keyword-пошук по site_content.json.
        # Якщо LLM або індекс недоступні, відвідувач все одно отримує
        # коректну відповідь із бази сайту, а не помилку.
        from app.main import keyword_answer

        fallback = keyword_answer(question, payload.url, payload.title)

        return {
            "success": True,
            "fallback": True,
            "answer": fallback.get("answer", ""),
            "source": fallback.get("source", "local"),
            "sources": [],
            "model": result.get("model"),
            "retrieval_method": "keyword_fallback",
            "error": result.get("error"),
        }

    sources = result.get("sources", [])

    source_titles = []
    for source in sources:
        title = source.get("title") or source.get("source_id")
        if title and title not in source_titles:
            source_titles.append(title)

    source_text = ", ".join(source_titles)

    return {
        "success": True,
        "answer": result.get("answer", ""),
        "source": source_text,
        "sources": sources,
        "model": result.get("model"),
        "retrieval_method": result.get("retrieval_method"),
        "retrieval_latency": result.get("retrieval_latency_seconds"),
        "generation_latency": result.get("generation_latency_seconds"),
        "latency": result.get("latency_seconds")
    }
