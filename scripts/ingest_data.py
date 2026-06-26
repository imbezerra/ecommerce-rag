import io
import os
import psycopg
import kagglehub
import pandas as pd
from kagglehub import KaggleDatasetAdapter
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# Database connection details
db_url_env = os.getenv("DATABASE_URL")
if db_url_env:
    # If the URL is configured for SQLAlchemy (with +psycopg), strip it for raw psycopg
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

def ingest_data_from_kaggle():
    print("Downloading dataset from Kaggle...")
    try:
        # 1. Download the dataset path
        dataset_path = kagglehub.dataset_download("olistbr/brazilian-ecommerce")
        
        products_file = f"{dataset_path}/olist_products_dataset.csv"
        translations_file = f"{dataset_path}/product_category_name_translation.csv"
        
        # Load using standard pandas read_csv for total control
        df_products = pd.read_csv(products_file, encoding='latin-1', sep=',')
        df_translations = pd.read_csv(translations_file, encoding='latin-1', sep=',')
        
        # Clean column names (remove BOM, leading/trailing whitespace, and quotes)
        df_products.columns = [c.lstrip('\ufeff').lstrip('ï»¿').strip().replace('"', '').replace("'", "") for c in df_products.columns]
        df_translations.columns = [c.lstrip('\ufeff').lstrip('ï»¿').strip().replace('"', '').replace("'", "") for c in df_translations.columns]
        
        print(f"Products columns: {df_products.columns.tolist()}")
        print(f"Translations columns: {df_translations.columns.tolist()}")
        
        # Merge to get better category names (optional but recommended)
        if 'product_category_name' in df_products.columns and 'product_category_name' in df_translations.columns:
            df = pd.merge(df_products, df_translations, on="product_category_name", how="left")
            # We'll use product_category_name_english if available, else the original
            df['category_name'] = df['product_category_name_english'].fillna(df['product_category_name']).fillna('unknown')
        else:
            print("Warning: 'product_category_name' not found in one of the dataframes. Skipping translation.")
            df = df_products
            # Try to find a similar column or just use unknown
            cat_cols = [c for c in df.columns if 'category' in c.lower()]
            if cat_cols:
                df['category_name'] = df[cat_cols[0]].fillna('unknown')
            else:
                df['category_name'] = 'unknown'

        print("Data processed and merged successfully.")
        
        # For product_name, Olist dataset doesn't have a full descriptive name, 
        # just IDs and characteristics. Let's create a placeholder for 'product_name'
        # or use category + ID for now.
        df['product_name'] = df['category_name'] + " " + df['product_id'].str[:8]
        
        # Add dummy price and freight for now since they are in a different table (olist_order_items)
        # In a real RAG, you'd merge with order_items to get real prices.
        df['price'] = 100.0
        df['freight_value'] = 20.0
        
        # Prepare for DB
        final_df = df[['product_id', 'product_name', 'price', 'freight_value', 'category_name']]
        
        print(f"Dataset prepared with {len(final_df)} records.")

        # 2. Pipeline to Memory (StringIO)
        csv_buffer = io.StringIO()
        final_df.to_csv(csv_buffer, index=False, header=False)
        csv_buffer.seek(0)

        # 3. Ingest to Postgres using COPY
        with psycopg.connect(DB_URL) as conn:
            with conn.cursor() as cur:
                print("Setting up database table...")
                cur.execute("""
                    CREATE EXTENSION IF NOT EXISTS vector;
                    CREATE TABLE IF NOT EXISTS products (
                        product_id VARCHAR PRIMARY KEY,
                        product_name VARCHAR NOT NULL,
                        price FLOAT NOT NULL,
                        freight_value FLOAT NOT NULL,
                        category_name VARCHAR NOT NULL,
                        embedding vector(1536)
                    );
                    TRUNCATE TABLE products; -- Clear old data for a fresh start
                """)
                
                print("Running high-performance COPY from memory...")
                with cur.copy("COPY products (product_id, product_name, price, freight_value, category_name) FROM STDIN WITH CSV") as copy:
                    copy.write(csv_buffer.read())
                
                conn.commit()
                print("Ingestion complete!")

    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    ingest_data_from_kaggle()
