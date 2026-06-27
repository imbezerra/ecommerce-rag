import os
import json
import logging
from typing import List, Dict, Any
from redis.asyncio import Redis, from_url

log = logging.getLogger(__name__)

class MemoryService:
    """
    Serviço assíncrono para gerenciar o histórico de conversações (memória) no Redis.
    Utiliza listas do Redis associadas a cada session_id para armazenar as interações.
    """

    def __init__(self):
        self.redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self._redis: Redis | None = None
        # Limite máximo de mensagens no histórico que enviamos ao modelo (10 mensagens = 5 interações completas)
        self.max_history_length = 10
        # Tempo de vida padrão da sessão (30 minutos = 1800 segundos)
        self.session_ttl = 1800

    async def get_redis(self) -> Redis:
        """
        Garante uma conexão única e assíncrona com o Redis (Lazy Initialization).
        """
        if self._redis is None:
            log.info(f"Conectando ao Redis em: {self.redis_url}")
            self._redis = from_url(self.redis_url, decode_responses=True)
        return self._redis

    def _get_session_key(self, session_id: str) -> str:
        """
        Gera a chave que será usada para armazenar a lista no Redis.
        """
        return f"chat_session:{session_id}"

    async def add_message(self, session_id: str, role: str, content: str) -> None:
        """
        Salva uma nova mensagem (User ou Assistant) na lista do Redis e renova o TTL.
        """
        if not session_id or not session_id.strip():
            return

        redis = await self.get_redis()
        key = self._get_session_key(session_id)

        # Representação estruturada da mensagem
        message_data = {
            "role": role,       # 'user' ou 'model' (que é o padrão usado pelo Gemini SDK)
            "content": content
        }
        message_json = json.dumps(message_data)

        try:
            # Dá um push no fim da lista (rpush)
            await redis.rpush(key, message_json)
            
            # Limita o tamanho da lista para manter apenas as últimas max_history_length mensagens (ltrim)
            # -max_history_length até -1 pega os últimos itens da lista
            await redis.ltrim(key, -self.max_history_length, -1)
            
            # Atualiza o tempo de expiração (TTL) para 30 minutos a partir de agora
            await redis.expire(key, self.session_ttl)
            log.info(f"Mensagem de '{role}' salva na sessão '{session_id}'. TTL renovado.")
        except Exception as e:
            log.error(f"Erro ao salvar mensagem no Redis: {e}")

    async def get_history(self, session_id: str) -> List[Dict[str, str]]:
        """
        Recupera as mensagens da sessão de forma ordenada.
        Retorna uma lista de dicionários contendo {"role": ..., "content": ...}.
        """
        if not session_id or not session_id.strip():
            return []

        redis = await self.get_redis()
        key = self._get_session_key(session_id)

        try:
            # Lê toda a lista do Redis de forma assíncrona (lrange 0 a -1)
            raw_messages = await redis.lrange(key, 0, -1)
            
            history = []
            for msg_str in raw_messages:
                history.append(json.loads(msg_str))
            
            return history
        except Exception as e:
            log.error(f"Erro ao recuperar histórico do Redis: {e}")
            return []

    async def clear_history(self, session_id: str) -> bool:
        """
        Remove todas as mensagens associadas a uma sessão do Redis (útil para reiniciar o chat).
        """
        if not session_id or not session_id.strip():
            return False

        redis = await self.get_redis()
        key = self._get_session_key(session_id)

        try:
            deleted = await redis.delete(key)
            log.info(f"Sessão '{session_id}' limpa do Redis.")
            return deleted > 0
        except Exception as e:
            log.error(f"Erro ao limpar histórico do Redis: {e}")
            return False

    async def close(self) -> None:
        """
        Encerra a conexão com o Redis de forma limpa.
        """
        if self._redis is not None:
            await self._redis.close()
            self._redis = None
            log.info("Conexão com o Redis fechada.")
