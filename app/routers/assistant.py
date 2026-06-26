from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.core.database import get_db_session
from app.repositories.product_repository import PostgresProductRepository
from app.services.product_service import ProductService
from app.services.assistant_service import AssistantService

router = APIRouter(prefix="/assistant", tags=["Assistant"])

class ChatRequest(BaseModel):
    message: str

@router.post("/chat")
async def chat_assistant(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Endpoint principal do assistente RAG.
    Recebe a mensagem de texto livre do usuário, extrai os parâmetros via LLM (Gemini),
    busca produtos no banco de dados e retorna a resposta contextualizada da IA.
    """
    repository = PostgresProductRepository(db)
    product_service = ProductService(repository)
    assistant_service = AssistantService(product_service)
    
    return await assistant_service.chat_rag(user_message=request.message)
