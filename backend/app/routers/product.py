from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from pydantic import BaseModel

from app.core.database import get_db_session
from app.repositories.product_repository import PostgresProductRepository
from app.services.product_service import ProductService
from app.schemas.product import Product

router = APIRouter(prefix="/products", tags=["Products"])

class ProductSearchRequest(BaseModel):
    query: str
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    category_name: Optional[str] = None
    limit: int = 5

@router.get("", response_model=List[Product])
async def list_products(
    min_price: Optional[float] = Query(None, description="Preço mínimo do produto"),
    max_price: Optional[float] = Query(None, description="Preço máximo do produto"),
    category_name: Optional[str] = Query(None, description="Nome da categoria do produto"),
    limit: int = Query(20, ge=1, le=100, description="Limite de registros"),
    offset: int = Query(0, ge=0, description="Offset de registros"),
    db: AsyncSession = Depends(get_db_session)
):
    """
    Retorna a lista de produtos cadastrados com opções de filtro por faixa de preço,
    categoria e paginação.
    """
    repository = PostgresProductRepository(db)
    service = ProductService(repository)
    return await service.list_products(
        min_price=min_price,
        max_price=max_price,
        category_name=category_name,
        limit=limit,
        offset=offset
    )

@router.get("/{product_id}", response_model=Product)
async def get_product(
    product_id: str,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Obtém as informações detalhadas de um produto específico através do ID único.
    """
    repository = PostgresProductRepository(db)
    service = ProductService(repository)
    return await service.get_product_details(product_id)

@router.post("/search", response_model=List[Product])
async def search_products(
    request: ProductSearchRequest,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Realiza uma busca híbrida semântica por similaridade vetorial (pgvector)
    e aceita filtros adicionais (faixa de preço, categoria).
    """
    repository = PostgresProductRepository(db)
    service = ProductService(repository)
    return await service.hybrid_search(
        query=request.query,
        min_price=request.min_price,
        max_price=request.max_price,
        category_name=request.category_name,
        limit=request.limit
    )
