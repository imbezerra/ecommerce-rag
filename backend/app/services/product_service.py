from fastapi import HTTPException, status
from typing import List, Optional
import hashlib
from app.repositories.product_repository import ProductRepositoryBase
from app.schemas.product import Product

def _generate_dummy_embedding(text: str) -> List[float]:
    """
    Gera um embedding determinístico de 1536 dimensões a partir do texto
    para permitir testes locais sem depender de chaves de API externas.
    """
    hasher = hashlib.sha256(text.encode('utf-8'))
    hex_digest = hasher.hexdigest()
    
    # Preenche 1536 floats usando os caracteres hexadecimais de forma repetida
    embedding = []
    for i in range(1536):
        char_val = int(hex_digest[i % len(hex_digest)], 16)
        # Normaliza o valor entre -1.0 e 1.0
        val = (char_val / 7.5) - 1.0
        embedding.append(val)
        
    return embedding

class ProductService:
    def __init__(self, repository: ProductRepositoryBase):
        self.repository = repository

    async def get_product_details(self, product_id: str) -> Product:
        product = await self.repository.get_product_by_id(product_id)
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found"
            )
        return product

    async def list_products(
        self,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        category_name: Optional[str] = None,
        limit: int = 20,
        offset: int = 0
    ) -> List[Product]:
        return await self.repository.get_products(
            min_price=min_price,
            max_price=max_price,
            category_name=category_name,
            limit=limit,
            offset=offset
        )

    async def hybrid_search(
        self,
        query: str,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        category_name: Optional[str] = None,
        limit: int = 5
    ) -> List[Product]:
        # Em produção, você chamaria a API da OpenAI (embeddings) ou um modelo local.
        # Para testes locais rápidos com pgvector, usamos nossa função de hash.
        query_embedding = _generate_dummy_embedding(query)
        
        return await self.repository.search_similar_products(
            query_embedding=query_embedding,
            min_price=min_price,
            max_price=max_price,
            category_name=category_name,
            limit=limit
        )

    async def vector_search(
        self,
        query_embedding: List[float],
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        category_name: Optional[str] = None,
        limit: int = 5
    ) -> List[Product]:
        """
        Busca vetorial semântica: recebe um embedding já gerado externamente
        (pelo AssistantService via API do Gemini) e delega para o pgvector
        calcular a distância de cosseno (<=>) entre a query e os produtos.
        """
        return await self.repository.search_similar_products(
            query_embedding=query_embedding,
            min_price=min_price,
            max_price=max_price,
            category_name=category_name,
            limit=limit
        )

    async def text_search(
        self,
        query: str,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        category_name: Optional[str] = None,
        limit: int = 5
    ) -> List[Product]:
        return await self.repository.search_products_by_text(
            query=query,
            min_price=min_price,
            max_price=max_price,
            category_name=category_name,
            limit=limit
        )