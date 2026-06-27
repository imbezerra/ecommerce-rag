import sys
import asyncio
import uvicorn
from dotenv import load_dotenv

# Carrega as variáveis do .env assim que o script inicializa
load_dotenv()

async def main():
    config = uvicorn.Config("app.main:app", host="127.0.0.1", port=8000, log_level="info")
    server = uvicorn.Server(config)
    await server.serve()

if __name__ == "__main__":
    # Forçar o uso do WindowsSelectorEventLoopPolicy para compatibilidade com psycopg async no Windows
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
