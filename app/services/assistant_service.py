import os
import json
from typing import List, Optional
from pydantic import BaseModel
from fastapi import HTTPException, status
from google import genai
from google.genai import types

from app.services.product_service import ProductService
from app.schemas.product import Product

class SearchFilters(BaseModel):
    query: Optional[str] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    category_name: Optional[str] = None

class AssistantService:
    def __init__(self, product_service: ProductService):
        self.product_service = product_service

    def _get_client(self) -> genai.Client:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key or api_key.strip() == "":
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="A chave 'GEMINI_API_KEY' não está configurada no seu arquivo .env. "
                       "Por favor, insira uma chave válida do Google AI Studio para usar o assistente RAG."
            )
        # O cliente genai inicializa automaticamente com a chave de API fornecida
        return genai.Client(api_key=api_key)

    async def chat_rag(self, user_message: str) -> dict:
        client = self._get_client()

        # 1. Extração Paramétrica: Usa o Gemini para transformar a mensagem em filtros estruturados
        extraction_prompt = f"""
        Analise a mensagem de busca de produtos de e-commerce enviada pelo cliente.
        Extraia os filtros de busca para os seguintes campos caso estejam presentes na mensagem:
        - query: Termo ou palavras-chave de busca principais (ex: 'sabonete', 'perfume', 'celular').
          Nota: Se o usuário buscar termos múltiplos separados por 'ou' ou 'e', extraia todos mantendo apenas as palavras-chave (ex: 'sabonete perfume').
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

        Mensagem do cliente: "{user_message}"
        """

        try:
            extraction_response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=extraction_prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=SearchFilters,
                    temperature=0.0 # Temperatura baixa para garantir extração determinística e precisa
                ),
            )

            # Converte a resposta JSON em dicionário
            filters_dict = json.loads(extraction_response.text)
        except Exception as e:
            # Caso ocorra falha na API ou no parse
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Erro na extração de parâmetros com o Gemini: {str(e)}"
            )

        # 2. Retrieval: Busca os produtos no banco com base nos filtros extraídos
        # Usamos busca textual como fallback seguro caso os embeddings vetoriais da tabela não estejam gerados
        products = await self.product_service.text_search(
            query=filters_dict.get("query"),
            min_price=filters_dict.get("min_price"),
            max_price=filters_dict.get("max_price"),
            category_name=filters_dict.get("category_name"),
            limit=5
        )

        # Formata a lista de produtos encontrados para incluir no prompt do modelo
        if products:
            products_text = "\n".join([
                f"- Produto ID: {p.product_id} | Nome: {p.product_name} | Preço: R$ {p.price:.2f} | Categoria: {p.category_name}"
                for p in products
            ])
        else:
            products_text = "Nenhum produto correspondente encontrado no banco de dados."

        # 3. Augment & Generate: Cria a resposta final enriquecida com os dados dos produtos retornados
        rag_prompt = f"""
        Você é um assistente de vendas inteligente para um e-commerce integrado a um sistema RAG (Retrieval-Augmented Generation).
        Sua tarefa é responder à pergunta do cliente recomendando de forma amigável os produtos listados abaixo encontrados em nossa base.

        Mensagem do Cliente: "{user_message}"

        Produtos Recuperados da Base de Dados:
        {products_text}

        Regras importantes de comportamento:
        1. Baseie sua resposta APENAS nos produtos fornecidos acima. Não invente IDs ou produtos fictícios.
        2. Destaque o preço e a categoria dos produtos recomendados.
        3. Se não houver produtos correspondentes, explique educadamente e sugira que o usuário experimente buscar outras categorias ou faixas de preço.
        4. Se o usuário fizer perguntas ofensivas ou assuntos fora do escopo de produtos, sugestões etc, responda educadamente sua funcionalidade.
        5. Escreva uma resposta simpática, persuasiva e totalmente em português (Brasil).
        """

        try:
            rag_response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=rag_prompt,
            )
            reply = rag_response.text
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Erro na geração de resposta RAG com o Gemini: {str(e)}"
            )

        return {
            "response": reply,
            "extracted_filters": filters_dict,
            "products": products
        }
