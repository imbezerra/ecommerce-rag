from typing import Optional
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Float
from pgvector.sqlalchemy import Vector

class Base(DeclarativeBase):
    pass

class ProductModel(Base):
    __tablename__ = "products"

    product_id: Mapped[str] = mapped_column(String, primary_key=True)
    product_name: Mapped[str] = mapped_column(String, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    freight_value: Mapped[float] = mapped_column(Float, nullable=False)
    category_name: Mapped[str] = mapped_column(String, nullable=False)
    
    # URLs do produto e imagem (Amazon dataset)
    product_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    image_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    
    # Vector column for semantic search (768 dimensions — Gemini text-embedding-004)
    embedding: Mapped[Vector] = mapped_column(Vector(768), nullable=True)
