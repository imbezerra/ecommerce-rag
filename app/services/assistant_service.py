import os
import json
from typing import List, Optional
from pydantic import BaseModel
from fastapi import HTTPException, status
from google import genai
from google.genai import types

from app.services.product_service import ProductService
from app.services.memory_service import MemoryService
from app.schemas.product import Product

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
        if not api_key or api_key.strip() == "":
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="A chave 'GEMINI_API_KEY' não está configurada no seu arquivo .env. "
                       "Por favor, insira uma chave válida do Google AI Studio para usar o assistente RAG."
            )
        # O cliente genai inicializa automaticamente com a chave de API fornecida
        return genai.Client(api_key=api_key)

    async def chat_rag(self, user_message: str, session_id: Optional[str] = None) -> dict:
        client = self._get_client()

        # 1. Recuperação do Histórico de Conversa (Memória)
        history = []
        if session_id:
            history = await self.memory_service.get_history(session_id)

        # 2. Reescrita Contextual da Pergunta (Query Reformulation)
        # Se temos histórico, usamos o Gemini para unificar o contexto em uma única query limpa
        search_query = user_message
        if history:
            # Converte o histórico para texto amigável para o prompt de reescrita
            history_text = "\n".join([
                f"{'Cliente' if m['role'] == 'user' else 'Assistente'}: {m['content']}"
                for m in history
            ])
            
            reformulation_prompt = f"""
            Com base no histórico da conversa abaixo e na última mensagem enviada pelo cliente, 
            reescreva a última mensagem de forma que ela seja uma pergunta/busca completa e independente de contexto.
            
            Exemplo de comportamento:
            Histórico:
            Cliente: Gostaria de ver perfumes até R$ 120.
            Assistente: Encontrei o Perfume Floral por R$ 100.
            Última mensagem: E qual o frete dele?
            Pergunta reescrita: Qual o valor do frete para o perfume de R$ 100?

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
            except Exception as e:
                # Fallback seguro caso ocorra erro
                pass

        # 3. Extração Paramétrica: Usa o Gemini para transformar a mensagem (ou a reescrita) em filtros estruturados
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

        Mensagem do cliente: "{search_query}"
        """

        try:
            extraction_response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=extraction_prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=SearchFilters,
                    temperature=0.0
                ),
            )

            # Converte a resposta JSON em dicionário
            filters_dict = json.loads(extraction_response.text)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Erro na extração de parâmetros com o Gemini: {str(e)}"
            )

        # 4. Retrieval: Busca os produtos no banco com base nos filtros extraídos
        products = []
        query_text = filters_dict.get("query")

        if query_text:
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

                products = await self.product_service.vector_search(
                    query_embedding=query_embedding,
                    min_price=filters_dict.get("min_price"),
                    max_price=filters_dict.get("max_price"),
                    category_name=filters_dict.get("category_name"),
                    limit=5
                )
            except Exception:
                pass

        if not products:
            products = await self.product_service.text_search(
                query=query_text,
                min_price=filters_dict.get("min_price"),
                max_price=filters_dict.get("max_price"),
                category_name=filters_dict.get("category_name"),
                limit=5
            )

        # Formata a lista de produtos encontrados
        if products:
            products_text = "\n".join([
                f"- Produto ID: {p.product_id} | Nome: {p.product_name} | Preço: R$ {p.price:.2f} | Categoria: {p.category_name}"
                for p in products
            ])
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

        # 6. Augment & Generate: Cria a resposta final enriquecida com histórico e produtos
        rag_prompt = f"""
        Você é um assistente de vendas inteligente para um e-commerce integrado a um sistema RAG (Retrieval-Augmented Generation).
        Sua tarefa é responder à pergunta do cliente recomendando de forma amigável os produtos listados abaixo encontrados em nossa base.

        {formatted_history}
        Mensagem Atual do Cliente: "{user_message}"

        Produtos Recuperados da Base de Dados:
        {products_text}

        Regras importantes de comportamento:
        1. Baseie sua resposta APENAS nos produtos fornecidos acima. Não invente IDs ou produtos fictícios.
        2. TRADUZA os nomes das categorias do inglês para português de forma natural na sua resposta. Exemplos:
           - 'perfumery' -> 'Perfumaria'
           - 'health_beauty' -> 'Saúde e Beleza'
           - 'baby' -> 'Bebês'
           - 'housewares' -> 'Utilidades Domésticas'
           - 'sports_leisure' -> 'Esporte e Lazer'
           - 'watches_gifts' -> 'Relógios e Presentes'
           - 'stationery' -> 'Papelaria'
           - 'auto' -> 'Automotivo'
           - 'bed_bath_table' -> 'Cama, Mesa e Banho'
        3. Como o banco de dados original não possui nomes comerciais amigáveis para os produtos (apenas IDs e categorias), sua tarefa é GERAR UM NOME COMERCIAL CRIATIVO E REALISTA em português para cada produto de acordo com sua categoria (ex: para a categoria 'perfumery', crie nomes como "Perfume Colônia Intense Masculina", "Fragrância Floral Soft", etc.). 
           - Sempre associe este nome criado ao ID/Referência original do produto na resposta. Exemplo: "Perfume Colônia Intense (Ref: 00baba5b)".
        4. Destaque o preço e a categoria (traduzida) dos produtos recomendados.
        5. Se não houver produtos correspondentes, explique educadamente e sugira que o usuário experimente buscar outras categorias ou faixas de preço.
        6. Escreva uma resposta simpática, persuasiva e totalmente em português (Brasil).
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

        # 7. Persistência na Memória (Redis)
        if session_id:
            await self.memory_service.add_message(session_id, "user", user_message)
            await self.memory_service.add_message(session_id, "model", reply)

        return {
            "response": reply,
            "extracted_filters": filters_dict,
            "products": products
        }
