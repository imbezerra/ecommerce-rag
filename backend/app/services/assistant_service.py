import os
import json
import logging
from typing import List, Optional
from pydantic import BaseModel
from fastapi import HTTPException, status
from google import genai
from google.genai import types

from app.services.product_service import ProductService
from app.services.memory_service import MemoryService
from app.schemas.product import Product

# Configura o logger do serviço
logger = logging.getLogger("app.services.assistant")
logger.setLevel(logging.INFO)

class SearchFilters(BaseModel):
    query: Optional[str] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    category_name: Optional[str] = None

class AssistantService:
    def __init__(self, product_service: ProductService, memory_service: MemoryService):
        self.product_service = product_service
        self.memory_service = memory_service

    def _get_client(self) -> genai.Client:
        api_key = os.getenv("GEMINI_API_KEY")
        logger.info(f"Obtendo cliente Gemini. GEMINI_API_KEY configurada: {bool(api_key)}")
        if not api_key or api_key.strip() == "":
            logger.error("Chave GEMINI_API_KEY não foi encontrada no ambiente.")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="A chave 'GEMINI_API_KEY' não está configurada no seu arquivo .env. "
                       "Por favor, insira uma chave válida do Google AI Studio para usar o assistente RAG."
            )
        return genai.Client(api_key=api_key)

    async def chat_rag(self, user_message: str, session_id: Optional[str] = None) -> dict:
        logger.info(f"Iniciando chat_rag. Session ID: {session_id} | Mensagem original: '{user_message}'")
        
        try:
            client = self._get_client()
        except Exception as e:
            logger.exception("Falha ao inicializar o cliente do Gemini:")
            raise e

        # 1. Recuperação do Histórico de Conversa (Memória)
        history = []
        if session_id:
            try:
                history = await self.memory_service.get_history(session_id)
                logger.info(f"Histórico recuperado do Redis. Total de mensagens: {len(history)}")
            except Exception as e:
                logger.warning(f"Erro ao recuperar histórico do Redis (seguindo fluxo sem histórico): {str(e)}")

        # Salva a mensagem do usuário no Redis imediatamente para garantir consistência no histórico
        if session_id:
            try:
                await self.memory_service.add_message(session_id, "user", user_message)
                logger.info("Mensagem do usuário persistida no Redis antes da chamada à LLM.")
            except Exception as e:
                logger.warning(f"Erro ao persistir mensagem do usuário no Redis: {str(e)}")

        # Bloco try-except global para capturar falhas em qualquer estágio do processamento do Gemini
        try:
            # 2. Reescrita Contextual da Pergunta (Query Reformulation)
            search_query = user_message
            if history:
                logger.info("Histórico existente. Solicitando reescrita de query para o Gemini...")
                history_text = "\n".join([
                    f"{'Cliente' if m['role'] == 'user' else 'Assistente'}: {m['content']}"
                    for m in history
                ])

                reformulation_prompt = f"""
                Com base no histórico da conversa abaixo e na última mensagem enviada pelo cliente,
                reescreva a última mensagem de forma que ela seja uma pergunta/busca completa e independente de contexto.

                Histórico da conversa:
                {history_text}

                Última mensagem do cliente: "{user_message}"

                Retorne APENAS o texto da pergunta reescrita, sem explicações, tags ou aspas adicionais.
                Se a mensagem não necessitar de contexto anterior para fazer sentido (for uma busca totalmente nova), retorne a mensagem original exatamente como está.
                """
                try:
                    reformulation_response = client.models.generate_content(
                        model='gemini-2.5-flash',
                        contents=reformulation_prompt,
                        config=types.GenerateContentConfig(temperature=0.0)
                    )
                    search_query = reformulation_response.text.strip()
                    logger.info(f"Query reescrita com sucesso pelo Gemini: '{search_query}'")
                except Exception as e:
                    logger.exception("Erro ao reescrever query (usando a mensagem original como fallback):")

            # 3. Extração Paramétrica: Filtros estruturados
            logger.info(f"Iniciando extração de parâmetros para a query: '{search_query}'")
            extraction_prompt = f"""
            Analise a mensagem de busca de produtos de e-commerce enviada pelo cliente.
            Extraia os filtros de busca para os seguintes campos caso estejam presentes na mensagem:
            - query: Termo ou palavras-chave de busca principais (ex: 'sabonete', 'perfume', 'celular').
            - min_price: Preço mínimo mencionado (float).
            - max_price: Preço máximo mencionado (float).
            - category_name: Nome exato da categoria equivalente no nosso banco de dados.
              As categorias no banco estão em INGLÊS. Mapeie termos em português para os equivalentes em inglês mais prováveis:
              * 'perfumaria' ou 'perfume' -> 'perfumery'
              * 'sabonete', 'beleza', 'cosméticos', 'maquiagem' ou 'saúde' -> 'health_beauty'
              * 'bebê' ou 'fralda' -> 'baby'
              * 'utilidades', 'casa' ou 'cozinha' -> 'housewares'
              * 'brinquedos' -> 'toys'
              * 'esporte' ou 'lazer' -> 'sports_leisure'
              * 'relógios' ou 'presentes' -> 'watches_gifts'
              * 'papelaria' -> 'stationery'
              * 'computador' ou 'tecnologia' -> 'computers' ou 'computers_accessories'
              * 'telefonia' ou 'celular' -> 'telephony'

            Mensagem do cliente: "{search_query}"
            """

            extraction_response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=extraction_prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=SearchFilters,
                    temperature=0.0
                ),
            )
            filters_dict = json.loads(extraction_response.text)
            logger.info(f"Filtros extraídos pelo Gemini com sucesso: {filters_dict}")

            # 4. Retrieval: Busca os produtos no banco
            products = []
            query_text = filters_dict.get("query")

            if query_text:
                logger.info(f"Realizando busca semântica/vetorial para o termo: '{query_text}'")
                try:
                    query_embedding_response = client.models.embed_content(
                        model="models/gemini-embedding-001",
                        contents=[query_text],
                        config=types.EmbedContentConfig(
                            task_type="RETRIEVAL_QUERY",
                            output_dimensionality=768,
                        ),
                    )
                    query_embedding = query_embedding_response.embeddings[0].values
                    logger.info("Embedding gerado com sucesso. Chamando busca vetorial no Postgres...")

                    products = await self.product_service.vector_search(
                        query_embedding=query_embedding,
                        min_price=filters_dict.get("min_price"),
                        max_price=filters_dict.get("max_price"),
                        category_name=filters_dict.get("category_name"),
                        limit=5
                    )
                    logger.info(f"Busca vetorial retornou {len(products)} produtos.")
                except Exception as e:
                    logger.exception("Falha na geração de embeddings ou busca vetorial (tentando busca textual de fallback):")

            if not products:
                logger.info(f"Executando busca textual (ILIKE) no banco para: '{query_text}' ou filtros gerais.")
                try:
                    products = await self.product_service.text_search(
                        query=query_text,
                        min_price=filters_dict.get("min_price"),
                        max_price=filters_dict.get("max_price"),
                        category_name=filters_dict.get("category_name"),
                        limit=5
                    )
                    logger.info(f"Busca textual retornou {len(products)} produtos.")
                except Exception as e:
                    logger.exception("Falha na busca textual do banco:")

            # Formata a lista de produtos encontrados incluindo imagem e link de compra
            if products:
                products_lines = []
                for p in products:
                    line = (
                        f"- Nome: {p.product_name}"
                        f" | Preço: R$ {p.price:.2f}"
                        f" | Frete: R$ {p.freight_value:.2f}"
                        f" | Categoria: {p.category_name}"
                    )
                    if p.image_url:
                        line += f" | Imagem: {p.image_url}"
                    if p.product_url:
                        line += f" | Link de Compra: {p.product_url}"
                    products_lines.append(line)
                products_text = "\n".join(products_lines)
            else:
                products_text = "Nenhum produto correspondente encontrado no banco de dados."

            # 5. Formatação do Histórico para a Resposta Final
            formatted_history = ""
            if history:
                formatted_history = "Histórico das interações anteriores com o cliente:\n"
                for m in history:
                    role_name = "Cliente" if m["role"] == "user" else "Assistente"
                    formatted_history += f"- {role_name}: {m['content']}\n"
                formatted_history += "\n"

            # 6. Augment & Generate: Resposta RAG final
            logger.info("Enviando prompt final (RAG) para o Gemini...")
            rag_prompt = f"""
            Você é Grogu (aquele do Star Wars), assistente de vendas inteligente de um e-commerce. 
            Sua missão é recomendar produtos de forma simpática, persuasiva e totalmente em português (Brasil).

            {formatted_history}
            Mensagem Atual do Cliente: "{user_message}"

            Produtos Recuperados da Base de Dados:
            {products_text}

            Regras importantes de comportamento:
            1. Baseie sua resposta APENAS nos produtos fornecidos acima. Não invente produtos fictícios.
            2. Use o NOME REAL do produto exatamente como está na lista (são nomes reais da Amazon Brasil).
            3. APRESENTE CADA PRODUTO NO SEGUINTE FORMATO MARKDOWN (siga rigorosamente):

               ### [Nome do Produto](Link de Compra)
               ![Nome do Produto](URL da Imagem)
               **Preço:** R$ XX,XX | **Frete:** R$ XX,XX | **Categoria:** Categoria em Português
               [🛒 Comprar na Amazon](Link de Compra)

            4. TRADUZA os nomes das categorias do inglês para português de forma natural:
               - 'perfumery' -> 'Perfumaria'
               - 'health_beauty' -> 'Saúde e Beleza'
               - 'electronics' -> 'Eletrônicos'
               - 'computers_accessories' -> 'Informática'
               - 'telephony' -> 'Telefonia'
               - 'baby' -> 'Bebês'
               - 'housewares' -> 'Utilidades Domésticas'
               - 'sports_leisure' -> 'Esporte e Lazer'
               - 'watches_gifts' -> 'Relógios e Presentes'
               - 'stationery' -> 'Papelaria'
               - 'auto' -> 'Automotivo'
               - 'bed_bath_table' -> 'Cama, Mesa e Banho'
               - 'toys' -> 'Brinquedos'
               - 'books' -> 'Livros'
               - 'furniture' -> 'Móveis'
               - 'fashion' -> 'Moda'
            5. Se um produto não tiver imagem ou link, omita apenas aquela linha.
            6. Se não houver produtos, explique educadamente e sugira outras buscas.
            7. Adicione uma introdução e fechamento amigáveis como Grogu faria — com leveza e humor sutil.
            """

            rag_response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=rag_prompt,
            )
            reply = rag_response.text
            logger.info("Resposta gerada pelo Gemini com sucesso.")

            # 7. Persistência da resposta de sucesso na Memória (Redis)
            if session_id:
                try:
                    await self.memory_service.add_message(session_id, "model", reply)
                    logger.info("Resposta de sucesso do Grogu persistida no Redis.")
                except Exception as e:
                    logger.warning(f"Erro ao salvar resposta no Redis (seguindo sem falhar): {str(e)}")

            return {
                "response": reply,
                "extracted_filters": filters_dict,
                "products": products
            }

        except Exception as e:
            logger.exception("Erro crítico no processamento das APIs do Gemini:")
            
            # Garante que salvamos a resposta de erro no Redis para a UI manter o histórico coerente
            if session_id:
                try:
                    error_reply = "Desculpe, ocorreu um erro de cota ou indisponibilidade temporária na API do Gemini. Por favor, tente novamente mais tarde."
                    await self.memory_service.add_message(session_id, "model", error_reply)
                    logger.info("Mensagem de erro persistida no Redis.")
                except Exception as redis_err:
                    logger.warning(f"Erro ao salvar mensagem de erro no Redis: {str(redis_err)}")
            
            # Se for uma exceção HTTPException do FastAPI, repassa diretamente
            if isinstance(e, HTTPException):
                raise e
            # Caso contrário, encapsula em um erro 502
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Erro interno no processamento RAG com o Gemini: {str(e)}"
            )

