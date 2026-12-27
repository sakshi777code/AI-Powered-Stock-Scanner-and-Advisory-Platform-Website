from fastapi import APIRouter, Depends
from pydantic import BaseModel
from ..security import get_current_user
from ..rag.retriever import retrieve_context
from ..rag.gemini_llm import generate_answer

router = APIRouter()


class ChatPayload(BaseModel):
    message: str


@router.post("/chat")
def chat(query: str, user=Depends(get_current_user)):
    context = retrieve_context(query, k=6)
    answer = generate_answer(context, query)
    return {
        "user": user["sub"],
        "query": query,
        "answer": answer,
        "reply": answer,
        "source": "llm_rag",
    }


@router.post("/chat/simple")
def simple_chat(payload: ChatPayload):
    query = payload.message.strip()
    if not query:
        return {"reply": "Please ask a stock, market, comparison, or portfolio question."}

    # Route ALL queries through the detailed LLM / Analytical Synthesizer engine
    context = retrieve_context(query, k=6)
    answer = generate_answer(context, query)
    return {"reply": answer, "source": "llm_rag"}
