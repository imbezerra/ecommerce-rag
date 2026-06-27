# E-Commerce Assistant - RAG (Retrieval-Augmented Generation)

Este projeto é uma API de assistente de compras inteligente para um e-commerce, construído com **FastAPI**, **PostgreSQL (pgvector)** e a **API do Google Gemini**. Ele utiliza técnicas avançadas de RAG (Retrieval-Augmented Generation) para responder a perguntas de clientes recomendando produtos reais da base de dados de forma contextualizada.

---

## 🧠 Conceitos de RAG Aplicados no Projeto

O **RAG** estende a capacidade de um Modelo de Linguagem (LLM) usando dados externos sem a necessidade de re-treinamento ou fine-tuning. Os conceitos e etapas implementados aqui são:

### 1. Extração Paramétrica (NLU)
*   **O que é:** O processo de analisar a linguagem natural do usuário para identificar intenções e extrair parâmetros estruturados (filtros).
*   **No projeto:** O assistente recebe a mensagem do usuário (ex: *"quero sabonetes até R$50"*) e, usando a API do Gemini com esquemas Pydantic (`SearchFilters`), extrai filtros limpos como `category_name: "health_beauty"` e `max_price: 50.0`. Ele também mapeia termos em português para as categorias em inglês do banco (ex: "perfume" $\rightarrow$ `perfumery`).

### 2. Embeddings Semânticos & pgvector
*   **O que é:** Embeddings são representações vetoriais (listas de números decimais) que capturam o significado semântico de um texto. Textos com significados parecidos ficam próximos no espaço multidimensional.
*   **No projeto:**
    *   Usamos o modelo `models/gemini-embedding-001` da Google.
    *   **Matryoshka Representation Learning (MRL):** O modelo original gera vetores de 3072 dimensões. Para otimização de espaço e performance no banco, truncamos os vetores para **768 dimensões** (`output_dimensionality=768`) com mínima perda de qualidade.
    *   **pgvector:** Extensão do PostgreSQL que permite armazenar vetores nativamente (`vector(768)`) e realizar busca por similaridade de cosseno usando o operador `<=>` direto nas queries SQL.

### 3. Busca Híbrida (Hybrid Search)
*   **O que é:** Combinação de diferentes métodos de busca para garantir que o resultado seja encontrado mesmo sob falhas de embeddings ou dados incompletos.
*   **No projeto:**
    *   **Busca Vetorial (Semântica):** Calcula a proximidade semântica entre a query do usuário e os produtos. É ideal para termos sinônimos (ex: buscar "fragrância" e achar "perfume").
    *   **Busca Textual (Lexical Fallback):** Se a busca vetorial falhar ou o produto ainda não tiver embedding gerado, o sistema aplica uma busca via texto tradicional (`ILIKE` tokenizado com remoção de plurais e stopwords).

### 4. Geração Enriquecida (Augmentation & Generation)
*   **O que é:** O estágio final do RAG, onde os produtos reais retornados pelo banco de dados são injetados no contexto (Prompt) enviado ao LLM, instruindo-o a gerar uma resposta em linguagem natural estritamente baseada nesses dados reais.
*   **No projeto:** O Gemini 2.5 Flash lê a lista de produtos encontrados no Postgres, gera nomes comerciais simulados (já que o dataset Olist só contém IDs) e monta uma resposta simpática de recomendação em português brasileiro para o cliente.

---

## 📂 Estrutura do Projeto

```text
ecommerce-rag/
├── app/
│   ├── models/             # Definição dos modelos ORM do banco de dados (SQLAlchemy)
│   ├── repositories/       # Abstração de acesso aos dados (Queries SQL, pgvector)
│   ├── routers/            # Rotas e endpoints HTTP da API (FastAPI)
│   ├── schemas/            # Schemas de validação de entrada/saída (Pydantic)
│   ├── services/           # Regras de negócio e orquestração do fluxo RAG
│   ├── database.py         # Configuração de sessão e conexão com o banco
│   └── main.py             # Arquivo de inicialização e rotas do app
├── scripts/
│   ├── ingest_data.py      # Importa o dataset Olist do Kaggle para o Postgres
│   └── generate_embeddings.py # Gera embeddings dos produtos em lotes via API Gemini
├── docker-compose.yml      # Configuração do banco PostgreSQL com pgvector
├── requirements.txt        # Dependências do Python
├── run.py                  # Script de inicialização (corrige event loop do Windows)
└── .env                    # Variáveis de ambiente (Database & API Key)
```

---

## 🚀 Como Executar o Projeto

### 1. Requisitos Prévios
*   Python 3.10 ou superior
*   Docker instalado e rodando

### 2. Configuração de Variáveis de Ambiente
Crie um arquivo `.env` na raiz do projeto contendo as seguintes variáveis:
```env
# Banco de dados
DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/shopping_assistant

# Chave da API do Gemini (Google AI Studio)
GEMINI_API_KEY=sua_chave_aqui
```

### 3. Subir o Banco de Dados
Inicie o container do PostgreSQL equipado com a extensão `pgvector`:
```bash
docker compose up -d
```

### 4. Instalar Dependências e Preparar Ambiente Virtual
```bash
python -m venv venv
# No Windows:
.\venv\Scripts\activate
# No Linux/Mac:
source venv/bin/activate

pip install -r requirements.txt
```

### 5. Importar Dados Originais (Ingestão)
Baixa a base de dados pública do Kaggle (Olist Brazilian E-Commerce) e carrega os produtos no Postgres:
```bash
python scripts/ingest_data.py
```

### 6. Gerar Embeddings dos Produtos
Gera vetores para os produtos usando a API do Gemini. 
*Como o dataset possui mais de 32 mil itens, recomenda-se limitar para fins de teste no ambiente de desenvolvimento para não estourar a cota gratuita da API:*
```bash
# Gera embeddings para 200 produtos usando lotes de 20 por requisição
python scripts/generate_embeddings.py --batch-size 20 --limit 200 --sleep 8.0
```

### 7. Iniciar a API
Execute o servidor FastAPI:
```bash
python run.py
```
O servidor estará rodando em: `http://127.0.0.1:8000`

---

## 🧪 Como Testar a API

### Chat com RAG e Busca Semântica
Faça uma requisição `POST` para `http://127.0.0.1:8000/assistant/chat` contendo o seguinte corpo (JSON):

```json
{
  "message": "Quero opções de perfumes ou produtos de perfumaria de até R$ 120"
}
```

**Retorno Esperado:**
```json
{
  "response": "Olá! Encontrei ótimas opções de Perfumaria por até R$ 120:\n- Perfume Colônia Intense (Ref: 00baba5b) por R$ 100,00...",
  "extracted_filters": {
    "query": "perfume",
    "min_price": null,
    "max_price": 120.0,
    "category_name": "perfumery"
  },
  "products": [ ... ]
}
```

---

## 🛠️ Próximos Passos
- [ ] **Memória do Assistente (Histórico de Conversas):** Utilizar **Redis** como armazenamento rápido de sessão para manter o contexto de conversas passadas e permitir perguntas de acompanhamento (ex: *"E deles, qual o frete mais barato?"*).
- [ ] **Cache Semântico:** Salvar respostas prontas no Redis para queries repetidas de modo a economizar custos de API.
