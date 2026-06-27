from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from typing import Optional
from app.core.database import get_db_session
from app.repositories.product_repository import PostgresProductRepository
from app.services.product_service import ProductService
from app.services.assistant_service import AssistantService
from app.services.memory_service import MemoryService

router = APIRouter(prefix="/assistant", tags=["Assistant"])

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None

@router.post("/chat")
async def chat_assistant(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Endpoint principal do assistente RAG com memória.
    Recebe a mensagem de texto e o ID de sessão opcional (para carregar o histórico no Redis).
    """
    repository = PostgresProductRepository(db)
    product_service = ProductService(repository)
    memory_service = MemoryService()  # O serviço gerencia a própria conexão preguiçosa (lazy)
    assistant_service = AssistantService(product_service, memory_service)
    
    return await assistant_service.chat_rag(
        user_message=request.message,
        session_id=request.session_id
    )

@router.get("/chat/{session_id}/history")
async def get_chat_history(session_id: str):
    """
    Retorna o histórico completo de mensagens de uma sessão armazenada no Redis.
    """
    memory_service = MemoryService()
    history = await memory_service.get_history(session_id)
    return {"history": history}

@router.delete("/chat/{session_id}")
async def clear_chat_history(session_id: str):
    """
    Exclui todas as mensagens de uma sessão do cache do Redis.
    """
    memory_service = MemoryService()
    success = await memory_service.clear_history(session_id)
    return {"success": success}


