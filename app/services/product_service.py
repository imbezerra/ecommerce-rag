from fastapi import HTTPException, status
from app.repositories.product_repository import ProductRepositoryBase
from app.schemas.product import Product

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