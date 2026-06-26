import sys
import asyncio

# Fix for Windows asyncio loop with psycopg async connection
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from fastapi import FastAPI
from app.routers import product_router, assistant_router

app = FastAPI(
    title="Shopping Assistant E-commerce API",
    description="FastAPI application exposing products data for RAG and search operations",
    version="1.0.0"
)

# Registra os endpoints de produtos e do assistente RAG
app.include_router(product_router)
app.include_router(assistant_router)

@app.get("/")
async def root():
    return {
        "message": "Shopping Assistant E-commerce API is running successfully!",
        "docs_url": "/docs"
    }
