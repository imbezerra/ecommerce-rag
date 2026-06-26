from pydantic import BaseModel

class Product(BaseModel):
    product_id: str
    product_name: str
    price: float
    freight_value: float
    category_name: str