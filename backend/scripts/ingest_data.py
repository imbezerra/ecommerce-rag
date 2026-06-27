import io
import os
import json
import psycopg
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# Database connection details
db_url_env = os.getenv("DATABASE_URL")
if db_url_env:
    if db_url_env.startswith("postgresql+psycopg://"):
        DB_URL = db_url_env.replace("postgresql+psycopg://", "postgresql://")
    else:
        DB_URL = db_url_env
else:
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = os.getenv("DB_PORT", "5432")
    DB_USER = os.getenv("DB_USER", "user")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "password")
    DB_NAME = os.getenv("DB_NAME", "shopping_assistant")
    DB_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# Caminho para o arquivo de dados curado da Amazon
RESOURCES_DIR = Path(__file__).resolve().parent.parent / "app" / "resources"
AMAZON_DATA_FILE = RESOURCES_DIR / "sample_amazon_data.json"


def ingest_amazon_data():
    """
    Ingere os dados de produtos da Amazon a partir do arquivo JSON curado.
    
    Os produtos contêm título comercial real, preço, categoria, URL de compra
    e URL de imagem hospedada nos servidores da Amazon.
    """
    print(f"Lendo dados do arquivo: {AMAZON_DATA_FILE}")
    
    if not AMAZON_DATA_FILE.exists():
        print(f"ERRO: Arquivo não encontrado: {AMAZON_DATA_FILE}")
        return

    with open(AMAZON_DATA_FILE, "r", encoding="utf-8") as f:
        products = json.load(f)
    
    print(f"Total de produtos carregados: {len(products)}")

    import urllib.parse

    # Monta o CSV em memória para usar o COPY de alta performance
    csv_buffer = io.StringIO()
    for p in products:
        # Escapa aspas duplas e vírgulas nos campos de texto
        def escape(val):
            if val is None:
                return ""
            return str(val).replace('"', '""')
        
        # Gerar link de busca infalível da Amazon Brasil com base no nome do produto
        search_query = urllib.parse.quote_plus(p["product_name"])
        product_url = f"https://www.amazon.com.br/s?k={search_query}"
        
        line = (
            f'"{escape(p["product_id"])}",'
            f'"{escape(p["product_name"])}",'
            f'{p["price"]},'
            f'{p["freight_value"]},'
            f'"{escape(p["category_name"])}",'
            f'"{escape(product_url)}",'
            f'"{escape(p.get("image_url", ""))}"\n'
        )
        csv_buffer.write(line)
    csv_buffer.seek(0)

    with psycopg.connect(DB_URL) as conn:
        with conn.cursor() as cur:
            print("Configurando extensão e tabela no banco de dados...")
            cur.execute("""
                CREATE EXTENSION IF NOT EXISTS vector;
                DROP TABLE IF EXISTS products;
                CREATE TABLE products (
                    product_id VARCHAR PRIMARY KEY,
                    product_name VARCHAR NOT NULL,
                    price FLOAT NOT NULL,
                    freight_value FLOAT NOT NULL,
                    category_name VARCHAR NOT NULL,
                    product_url VARCHAR,
                    image_url VARCHAR,
                    embedding vector(768)
                );
            """)
            
            print("Inserindo produtos via COPY (alta performance)...")
            with cur.copy(
                "COPY products (product_id, product_name, price, freight_value, category_name, product_url, image_url) FROM STDIN WITH (FORMAT CSV, QUOTE '\"')"
            ) as copy:
                copy.write(csv_buffer.read())
            
            conn.commit()
            
            # Confirma a inserção
            cur.execute("SELECT COUNT(*) FROM products")
            total = cur.fetchone()[0]
            print(f"\nIngestao concluida! {total} produtos inseridos no banco de dados.")
            print("   Execute agora: python scripts/generate_embeddings.py")


if __name__ == "__main__":
    ingest_amazon_data()
