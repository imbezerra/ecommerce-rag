"""
Script utilitário para gerar embeddings dos produtos e populá-los no banco de dados.

Como funciona:
  1. Lê produtos SEM embedding do banco em lotes (batch_size).
  2. Para cada lote, monta o texto de representação do produto.
  3. Envia o lote inteiro para a API text-embedding-004 do Gemini de uma vez.
  4. Atualiza a coluna `embedding` no banco para cada produto do lote.
  5. Respeita rate-limits da API com um sleep entre lotes.

Por que usar batches?
  - A API do Gemini aceita múltiplos textos por chamada, reduzindo a latência total.
  - Evita carregar 32k registros de uma vez na memória.
  - Se o script for interrompido, basta reiniciá-lo — ele pula produtos que já têm embedding.

Uso:
  python scripts/generate_embeddings.py [--batch-size 50] [--sleep 1.0] [--limit 0]

Parâmetros opcionais:
  --batch-size  Número de produtos por lote (padrão: 50)
  --sleep       Segundos de espera entre lotes (padrão: 1.0) - controle de rate-limit
  --limit       Máximo de produtos a processar nesta execução (padrão: 0 = todos)
"""

import os
import sys
import time
import argparse
import logging
from pathlib import Path

# Adiciona a raiz do projeto ao PYTHONPATH para importar os módulos de app/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

import psycopg
from google import genai
from google.genai import types as genai_types

# ---------------------------------------------------------------------------
# Configuração de logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------
EMBEDDING_MODEL = "models/gemini-embedding-001"
# O modelo gemini-embedding-001 gera vetores de 3072 dimensões por padrão.
# Usamos output_dimensionality=768 via Matryoshka Representation Learning (MRL),
# que permite truncar o vetor sem perda significativa de qualidade semântica.
# Vantagem: 4x menos espaço no banco e buscas 4x mais rápidas que o vetor completo.
EMBEDDING_DIM = 768

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def build_product_text(product_name: str, category_name: str) -> str:
    """
    Monta o texto que representa o produto para ser transformado em embedding.

    Por que concatenar nome + categoria?
    - O embedding precisa capturar a semântica do produto.
    - A categoria adiciona contexto importante (ex: "perfumaria", "beleza").
    - Quanto mais rico o texto, melhor a qualidade do vetor gerado.
    """
    return f"Produto: {product_name}. Categoria: {category_name}."


def generate_embeddings_batch(client: genai.Client, texts: list[str]) -> list[list[float]]:
    """
    Chama a API do Gemini para gerar embeddings de uma lista de textos de uma vez.

    Por que batch?
    - Uma chamada com 50 textos é ~50x mais rápida que 50 chamadas individuais.
    - Reduz o número de round-trips à API e o consumo de cota.

    task_type="RETRIEVAL_DOCUMENT":
    - O Gemini tem task_types diferentes para embedding:
        * RETRIEVAL_DOCUMENT: para indexar documentos (nosso caso — os produtos).
        * RETRIEVAL_QUERY: para a query do usuário na hora da busca.
    - Usar o task_type correto melhora a qualidade da similaridade.
    """
    response = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=texts,
        config=genai_types.EmbedContentConfig(
            task_type="RETRIEVAL_DOCUMENT",
            output_dimensionality=EMBEDDING_DIM,
        ),
    )
    # response.embeddings é uma lista de EmbedContentResponse, cada um com .values
    return [emb.values for emb in response.embeddings]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Gera embeddings para produtos no banco de dados.")
    parser.add_argument("--batch-size", type=int, default=50, help="Produtos por lote (padrão: 50)")
    parser.add_argument("--sleep", type=float, default=1.0, help="Segundos entre lotes (padrão: 1.0)")
    parser.add_argument("--limit", type=int, default=0, help="Máximo de produtos (0 = todos)")
    args = parser.parse_args()

    # --- Validar variáveis de ambiente ---
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    db_url = os.getenv("DATABASE_URL", "")

    if not gemini_api_key:
        log.error("GEMINI_API_KEY não encontrada no .env. Abortando.")
        sys.exit(1)

    # psycopg usa "postgresql://" (sem "+psycopg" que é usado pelo SQLAlchemy)
    raw_db_url = db_url.replace("postgresql+psycopg://", "postgresql://")
    if not raw_db_url:
        log.error("DATABASE_URL não encontrada no .env. Abortando.")
        sys.exit(1)

    # --- Inicializar cliente Gemini ---
    client = genai.Client(api_key=gemini_api_key)
    log.info(f"Cliente Gemini inicializado. Modelo: {EMBEDDING_MODEL} ({EMBEDDING_DIM} dims)")

    # --- Conectar ao banco (síncrono — script de utilitário não precisa de async) ---
    log.info("Conectando ao banco de dados...")
    conn = psycopg.connect(raw_db_url)
    conn.autocommit = False  # controle manual de transação para rollback em erro

    try:
        with conn.cursor() as cur:
            # Conta quantos produtos ainda não têm embedding
            cur.execute("SELECT COUNT(*) FROM products WHERE embedding IS NULL")
            total_pending = cur.fetchone()[0]

        if total_pending == 0:
            log.info("Todos os produtos já possuem embeddings. Nada a fazer.")
            return

        to_process = args.limit if args.limit > 0 else total_pending
        log.info(f"Produtos sem embedding: {total_pending}. Processando: {to_process}")
        log.info(f"Configuração: batch_size={args.batch_size}, sleep={args.sleep}s")

        processed = 0
        errors = 0
        batch_num = 0

        while processed < to_process:
            current_batch_size = min(args.batch_size, to_process - processed)

            # Busca o próximo lote de produtos sem embedding
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT product_id, product_name, category_name
                    FROM products
                    WHERE embedding IS NULL
                    ORDER BY product_id
                    LIMIT %s
                    """,
                    (current_batch_size,),
                )
                rows = cur.fetchall()

            if not rows:
                log.info("Nenhum produto pendente encontrado. Finalizando.")
                break

            batch_num += 1
            product_ids = [r[0] for r in rows]
            texts = [build_product_text(r[1], r[2]) for r in rows]

            log.info(
                f"Lote {batch_num}: {len(rows)} produtos "
                f"(total processados: {processed}/{to_process})"
            )

            try:
                # Gera embeddings para o lote inteiro em uma única chamada à API
                embeddings = generate_embeddings_batch(client, texts)

                # Atualiza cada produto no banco com seu respectivo vetor
                with conn.cursor() as cur:
                    for product_id, embedding in zip(product_ids, embeddings):
                        cur.execute(
                            "UPDATE products SET embedding = %s WHERE product_id = %s",
                            (embedding, product_id),
                        )
                conn.commit()

                processed += len(rows)
                log.info(f"  ✓ Lote {batch_num} salvo com sucesso.")

            except Exception as e:
                conn.rollback()
                errors += 1
                log.error(f"  ✗ Erro no lote {batch_num}: {e}")
                log.error("  Lote descartado. O script continuará na próxima execução.")
                # Pausa mais longa em caso de erro (possível rate-limit da API)
                time.sleep(args.sleep * 5)
                continue

            # Rate-limit: aguarda entre lotes para não exceder a cota da API
            if processed < to_process:
                time.sleep(args.sleep)

        # --- Relatório final ---
        log.info("=" * 50)
        log.info(f"Concluído! Produtos processados: {processed}")
        log.info(f"Lotes com erro (descartados): {errors}")
        if errors > 0:
            log.warning("Execute novamente para processar os lotes que falharam.")

    finally:
        conn.close()
        log.info("Conexão com o banco encerrada.")


if __name__ == "__main__":
    main()
