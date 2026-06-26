from abc import ABC, abstractmethod
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas.product import Product
from app.models.product import ProductModel

# 2. Definimos a nossa Interface (O Contrato de Comportamento)
class ProductRepositoryBase(ABC):
    """
    Interface base para o repositório de produtos.
    Qualquer implementação (Postgres, Mock, etc) deverá respeitar este contrato.
    """

    @abstractmethod
    async def get_product_by_id(self, product_id: str) -> Optional[Product]:
        """
        Busca um produto específico pelo seu ID único.
        """
        pass

    @abstractmethod
    async def get_products_by_max_price(self, max_price: float) -> List[Product]:
        """
        Retorna uma lista de produtos cujo preço é menor ou igual ao valor informado.
        """
        pass

    @abstractmethod
    async def get_products(
        self,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        category_name: Optional[str] = None,
        limit: int = 20,
        offset: int = 0
    ) -> List[Product]:
        """
        Retorna uma lista de produtos com base nos filtros informados e paginação.
        """
        pass

    @abstractmethod
    async def search_similar_products(
        self,
        query_embedding: List[float],
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        category_name: Optional[str] = None,
        limit: int = 5
    ) -> List[Product]:
        """
        Busca produtos similares usando busca vetorial de similaridade (pgvector) e filtros.
        """
        pass

class PostgresProductRepository(ProductRepositoryBase):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_product_by_id(self, product_id: str) -> Optional[Product]:
        stmt = select(ProductModel).where(ProductModel.product_id == product_id)
        result = await self.session.execute(stmt)
        product_model = result.scalar_one_or_none()

        if product_model:
            return Product(
                product_id=product_model.product_id,
                product_name=product_model.product_name,
                price=product_model.price,
                freight_value=product_model.freight_value,
                category_name=product_model.category_name
            )
        return None

    async def get_products_by_max_price(self, max_price: float) -> List[Product]:
        stmt = select(ProductModel).where(ProductModel.price <= max_price)
        result = await self.session.execute(stmt)
        products = result.scalars().all()
        return [
            Product(
                product_id=p.product_id,
                product_name=p.product_name,
                price=p.price,
                freight_value=p.freight_value,
                category_name=p.category_name
            ) for p in products
        ]

    async def get_products(
        self,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        category_name: Optional[str] = None,
        limit: int = 20,
        offset: int = 0
    ) -> List[Product]:
        stmt = select(ProductModel)
        if min_price is not None:
            stmt = stmt.where(ProductModel.price >= min_price)
        if max_price is not None:
            stmt = stmt.where(ProductModel.price <= max_price)
        if category_name is not None:
            stmt = stmt.where(ProductModel.category_name == category_name)
        
        stmt = stmt.limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        products = result.scalars().all()
        return [
            Product(
                product_id=p.product_id,
                product_name=p.product_name,
                price=p.price,
                freight_value=p.freight_value,
                category_name=p.category_name
            ) for p in products
        ]

    async def search_similar_products(
        self,
        query_embedding: List[float],
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        category_name: Optional[str] = None,
        limit: int = 5
    ) -> List[Product]:
        stmt = select(ProductModel)
        if min_price is not None:
            stmt = stmt.where(ProductModel.price >= min_price)
        if max_price is not None:
            stmt = stmt.where(ProductModel.price <= max_price)
        if category_name is not None:
            stmt = stmt.where(ProductModel.category_name == category_name)
        
        # Ordena pela similaridade de cosseno (pgvector)
        stmt = stmt.order_by(ProductModel.embedding.cosine_distance(query_embedding)).limit(limit)
        
        result = await self.session.execute(stmt)
        products = result.scalars().all()
        return [
            Product(
                product_id=p.product_id,
                product_name=p.product_name,
                price=p.price,
                freight_value=p.freight_value,
                category_name=p.category_name
            ) for p in products
        ]