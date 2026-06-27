<script setup>
import { ref, onMounted, nextTick } from 'vue'
import axios from 'axios'
import { marked } from 'marked'

// Renderizador customizado do marked para links
const renderer = new marked.Renderer()
renderer.link = (tokenOrHref, title, text) => {
  let href = ''
  let linkText = ''
  let linkTitle = ''
  
  if (typeof tokenOrHref === 'object' && tokenOrHref !== null) {
    href = tokenOrHref.href || ''
    linkText = tokenOrHref.text || ''
    linkTitle = tokenOrHref.title || ''
  } else {
    href = tokenOrHref || ''
    linkTitle = title || ''
    linkText = text || ''
  }
  
  // Se o link vier sem protocolo (ex: www.amazon.com), adiciona https://
  let cleanHref = href.trim()
  if (cleanHref && !/^https?:\/\//i.test(cleanHref)) {
    cleanHref = 'https://' + cleanHref
  }
  
  return `<a href="${cleanHref}" ${linkTitle ? `title="${linkTitle}"` : ''} target="_blank" rel="noopener noreferrer">${linkText}</a>`
}

marked.use({ renderer })

marked.setOptions({
  breaks: true,
  gfm: true
})

const messages = ref([])
const userInput = ref('')
const isLoading = ref(false)
const chatContainer = ref(null)
const textareaInput = ref(null)
const currentSessionId = ref('')
const chatHistoryList = ref([])

// Salva a lista de sessões no LocalStorage do navegador
const saveSessions = () => {
  localStorage.setItem('shopping_chat_sessions', JSON.stringify(chatHistoryList.value))
}

// Cria uma nova sessão no frontend
const createNewSession = () => {
  const newId = crypto.randomUUID ? crypto.randomUUID() : Math.random().toString(36).substring(2, 15)
  
  // Desmarca a sessão ativa anterior
  chatHistoryList.value.forEach(s => s.active = false)
  
  const newSession = {
    id: newId,
    title: 'Nova Conversa',
    active: true,
    created_at: new Date().toISOString()
  }
  
  chatHistoryList.value.unshift(newSession)
  saveSessions()
  
  currentSessionId.value = newId
  messages.value = [
    {
      role: 'assistant',
      content: 'Olá! Sou Grogu seu assistente de compras virtual. Como posso ajudar você a encontrar o que procura hoje?'
    }
  ]
  
  nextTick(() => {
    scrollToBottom()
  })
}

// Seleciona uma sessão e carrega seu histórico de mensagens do cache do Redis
const selectSession = async (id) => {
  chatHistoryList.value.forEach(s => {
    s.active = s.id === id
  })
  saveSessions()
  
  currentSessionId.value = id
  isLoading.value = true
  
  try {
    const response = await axios.get(`http://127.0.0.1:8000/assistant/chat/${id}/history`)
    const history = response.data.history
    
    if (history && history.length > 0) {
      messages.value = history.map(m => ({
        role: m.role === 'model' ? 'assistant' : m.role,
        content: m.content
      }))
    } else {
      messages.value = [
        {
          role: 'assistant',
          content: 'Olá! Sou Grogu seu assistente de compras virtual. Como posso ajudar você a encontrar o que procura hoje?'
        }
      ]
    }
  } catch (error) {
    console.error("Erro ao carregar histórico do Redis:", error)
    messages.value = [
      {
        role: 'assistant',
        content: 'Não foi possível recuperar o histórico de mensagens do cache do Redis. A sessão ativa foi mantida.'
      }
    ]
  } finally {
    isLoading.value = false
    scrollToBottom()
  }
}

// Exclui uma sessão da barra lateral e limpa a memória no cache do Redis
const deleteSession = async (id) => {
  try {
    await axios.delete(`http://127.0.0.1:8000/assistant/chat/${id}`)
  } catch (error) {
    console.error("Erro ao excluir histórico no backend:", error)
  }
  
  const index = chatHistoryList.value.findIndex(s => s.id === id)
  if (index !== -1) {
    chatHistoryList.value.splice(index, 1)
    saveSessions()
    
    // Se a sessão excluída for a atual, seleciona outra ou cria uma nova
    if (currentSessionId.value === id) {
      if (chatHistoryList.value.length > 0) {
        selectSession(chatHistoryList.value[0].id)
      } else {
        createNewSession()
      }
    }
  }
}

const scrollToBottom = async () => {
  await nextTick()
  if (chatContainer.value) {
    chatContainer.value.scrollTop = chatContainer.value.scrollHeight
  }
}

const adjustTextareaHeight = () => {
  const ta = textareaInput.value
  if (ta) {
    ta.style.height = 'auto'
    ta.style.height = Math.min(ta.scrollHeight, 150) + 'px'
  }
}

const sendMessage = async () => {
  const text = userInput.value.trim()
  if (!text) return

  messages.value.push({ role: 'user', content: text })
  userInput.value = ''
  isLoading.value = true
  
  // Atualiza o título da conversa na barra lateral se for a primeira mensagem
  const activeSession = chatHistoryList.value.find(s => s.active)
  if (activeSession && activeSession.title === 'Nova Conversa') {
    const words = text.split(' ')
    activeSession.title = words.slice(0, 4).join(' ') + (words.length > 4 ? '...' : '')
    saveSessions()
  }
  
  await nextTick()
  if (textareaInput.value) {
    textareaInput.value.style.height = 'auto'
  }
  
  scrollToBottom()

  try {
    const response = await axios.post('http://127.0.0.1:8000/assistant/chat', {
      message: text,
      session_id: currentSessionId.value
    })
    
    messages.value.push({ role: 'assistant', content: response.data.response })
  } catch (error) {
    console.error("Erro ao enviar mensagem:", error)
    messages.value.push({ role: 'assistant', content: 'Desculpe, ocorreu um erro ao se comunicar com o servidor.' })
  } finally {
    isLoading.value = false
    scrollToBottom()
  }
}

// Inicializa ou carrega as sessões do LocalStorage ao montar o componente
onMounted(() => {
  const saved = localStorage.getItem('shopping_chat_sessions')
  if (saved) {
    try {
      chatHistoryList.value = JSON.parse(saved)
    } catch (e) {
      chatHistoryList.value = []
    }
  }
  
  if (chatHistoryList.value.length === 0) {
    createNewSession()
  } else {
    const active = chatHistoryList.value.find(s => s.active) || chatHistoryList.value[0]
    selectSession(active.id)
  }
})
</script>

<template>
  <div class="chat-wrapper">
    <!-- Barra Lateral de Histórico (Estilo Apple macOS) -->
    <aside class="chat-sidebar">
      <button class="new-chat-btn" @click="createNewSession">
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <line x1="12" y1="5" x2="12" y2="19"></line>
          <line x1="5" y1="12" x2="19" y2="12"></line>
        </svg>
        Novo chat
      </button>

      <div class="history-container">
        <span class="history-label">Recentes</span>
        <div class="history-list">
          <div 
            v-for="item in chatHistoryList" 
            :key="item.id"
            :class="['history-item', { active: item.active }]"
            @click="selectSession(item.id)"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
            </svg>
            <span class="item-title">{{ item.title }}</span>
            <button class="delete-session-btn" @click.stop="deleteSession(item.id)" title="Excluir conversa">
              <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="3 6 5 6 21 6"></polyline>
                <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
              </svg>
            </button>
          </div>
        </div>
      </div>

      <div class="sidebar-footer">
        <div class="user-profile">
          <div class="user-avatar">EB</div>
          <div class="user-info">
            <span class="user-name">Eduardo Bezerra</span>
            <span class="user-plan">Plano Free</span>
          </div>
        </div>
      </div>
    </aside>

    <!-- Área Principal de Bate-Papo -->
    <div class="chat-main-area">
      <header class="chat-header">
        <div class="header-info">
          <div class="assistant-logo">
            <img src="/bot-avatar.jpg" alt="Bot Logo" />
          </div>
          <div>
            <h2>Grogu</h2>
            <span class="status-text">Online</span>
          </div>
        </div>
      </header>

      <div class="chat-messages" ref="chatContainer">
        <div 
          v-for="(msg, index) in messages" 
          :key="index"
          :class="['message-row', msg.role]"
        >
          <div v-if="msg.role === 'assistant'" class="avatar-container">
            <img src="/bot-avatar.jpg" alt="AI Avatar" class="bot-avatar" />
          </div>
          
          <div :class="['message-bubble', msg.role]">
            <div 
              v-if="msg.role === 'assistant'" 
              class="message-content markdown-body" 
              v-html="marked.parse(msg.content)"
            ></div>
            <div v-else class="message-content user-raw-text">
              {{ msg.content }}
            </div>
          </div>
        </div>
        
        <div v-if="isLoading" class="message-row assistant">
          <div class="avatar-container">
            <img src="/bot-avatar.jpg" alt="AI Avatar" class="bot-avatar" />
          </div>
          <div class="message-bubble assistant loading">
            <span class="dot"></span>
            <span class="dot"></span>
            <span class="dot"></span>
          </div>
        </div>
      </div>

      <div class="chat-input-container">
        <div class="chat-input-area">
          <textarea 
            ref="textareaInput"
            v-model="userInput" 
            @keydown.enter.exact.prevent="sendMessage"
            @input="adjustTextareaHeight"
            rows="1"
            placeholder="Fale com o assistente..." 
            :disabled="isLoading"
          ></textarea>
          <button @click="sendMessage" :disabled="isLoading || !userInput.trim()">
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <line x1="22" y1="2" x2="11" y2="13"></line>
              <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
            </svg>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.chat-wrapper {
  display: flex;
  flex-direction: row;
  width: 95%;
  max-width: 1280px; /* Largura estendida para acomodar imagens confortavelmente */
  height: 94vh;
  max-height: 940px; /* Altura estendida para melhor legibilidade */
  background: var(--chat-bg);
  border-radius: 28px;
  
  /* Apple Dark System Material */
  backdrop-filter: blur(40px) saturate(220%);
  -webkit-backdrop-filter: blur(40px) saturate(220%);
  border: 1px solid rgba(255, 255, 255, 0.11);
  box-shadow: 
    0 35px 70px -15px rgba(0, 0, 0, 0.45), 
    inset 0 1px 0 0 rgba(255, 255, 255, 0.12);
              
  overflow: hidden;
}

/* Barra Lateral Estilo Apple */
.chat-sidebar {
  width: 260px;
  border-right: 1px solid var(--border-color);
  background: rgba(0, 0, 0, 0.18); /* Fundo um pouco mais escuro para profundidade */
  display: flex;
  flex-direction: column;
  padding: 24px 16px;
}

.new-chat-btn {
  width: 100%;
  padding: 12px 16px;
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  background: rgba(255, 255, 255, 0.05);
  color: var(--text-primary);
  font-weight: 500;
  font-size: 0.9rem;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  transition: all 0.2s ease;
}

.new-chat-btn:hover {
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(255, 255, 255, 0.18);
  transform: translateY(-1px);
}

.history-container {
  flex: 1;
  margin-top: 28px;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
}

.history-label {
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-secondary);
  margin-left: 8px;
  margin-bottom: 12px;
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.history-item {
  width: 100%;
  padding: 10px 12px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  gap: 10px;
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.2s ease;
}

.history-item svg {
  opacity: 0.7;
}

.item-title {
  font-size: 0.88rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.history-item:hover {
  background: rgba(255, 255, 255, 0.04);
  color: var(--text-primary);
}

.history-item.active {
  background: rgba(255, 255, 255, 0.08);
  color: var(--text-primary);
}

.delete-session-btn {
  margin-left: auto;
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: transparent;
  color: var(--text-secondary);
  display: flex;
  justify-content: center;
  align-items: center;
  opacity: 0;
  border: none;
  cursor: pointer;
  padding: 0;
  transition: all 0.2s ease;
}

.history-item:hover .delete-session-btn {
  opacity: 0.6;
}

.history-item:hover .delete-session-btn:hover {
  opacity: 1;
  background: rgba(239, 68, 68, 0.15) !important;
  color: #ef4444 !important;
}

.sidebar-footer {
  border-top: 1px solid var(--border-color);
  padding-top: 18px;
}

.user-profile {
  display: flex;
  align-items: center;
  gap: 12px;
}

.user-avatar {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: linear-gradient(135deg, #3b82f6 0%, #8b5cf6 100%);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
  font-size: 0.9rem;
  box-shadow: 0 2px 8px rgba(59, 130, 246, 0.3);
}

.user-info {
  display: flex;
  flex-direction: column;
}

.user-name {
  font-size: 0.88rem;
  font-weight: 500;
  color: var(--text-primary);
}

.user-plan {
  font-size: 0.7rem;
  color: var(--text-secondary);
}

/* Área Principal de Chat */
.chat-main-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  height: 100%;
}

.chat-header {
  padding: 20px 28px;
  border-bottom: 1px solid var(--border-color);
  background: transparent;
}

.header-info {
  display: flex;
  align-items: center;
  gap: 14px;
}

.assistant-logo {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  overflow: hidden;
  border: 1px solid var(--border-color);
  box-shadow: 0 2px 8px rgba(0,0,0,0.2);
}

.assistant-logo img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.header-info h2 {
  font-size: 1.05rem;
  font-weight: 600;
  color: var(--text-primary);
  letter-spacing: -0.01em;
}

.status-text {
  font-size: 0.75rem;
  color: #34d399;
  font-weight: 500;
}

.chat-messages {
  flex: 1;
  padding: 28px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 24px;
  background: transparent;
}

.message-row {
  display: flex;
  gap: 14px;
  width: 100%;
  animation: popIn 0.45s cubic-bezier(0.34, 1.56, 0.64, 1) both;
  transform-origin: left bottom;
}

.message-row.user {
  justify-content: flex-end;
  transform-origin: right bottom;
}

.avatar-container {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  overflow: hidden;
  flex-shrink: 0;
  border: 1px solid var(--border-color);
  box-shadow: 0 2px 6px rgba(0,0,0,0.15);
}

.bot-avatar {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.message-bubble {
  max-width: 85%; /* Expandido para dar mais espaço de leitura horizontal */
  line-height: 1.6;
  font-size: 0.95rem;
}

.message-bubble.user {
  background-color: var(--user-bubble);
  color: var(--user-text);
  padding: 12px 20px;
  border-radius: 20px;
  border-bottom-right-radius: 4px;
  border: 1px solid var(--border-color);
  box-shadow: 0 4px 12px rgba(0,0,0,0.15);
}

.message-bubble.assistant {
  color: var(--assistant-text);
  padding: 6px 0px;
  width: 100%;
}

.message-content {
  word-break: break-word;
}

.user-raw-text {
  white-space: pre-wrap;
}

/* Estilos de Renderização do Markdown */
:deep(.markdown-body) h1, 
:deep(.markdown-body) h2, 
:deep(.markdown-body) h3 {
  margin-top: 20px;
  margin-bottom: 10px;
  font-weight: 600;
  color: #ffffff;
}

/* Links em geral dentro do Markdown */
:deep(.markdown-body) a {
  color: #38bdf8; /* Azul celeste vibrante de alto contraste */
  text-decoration: none;
  font-weight: 500;
  transition: all 0.2s ease;
}

:deep(.markdown-body) a:hover {
  color: #7dd3fc;
  text-decoration: underline;
}

/* Imagens dos Produtos - Tamanho Compactado Premium */
:deep(.markdown-body) img {
  max-width: 140px;
  max-height: 140px;
  width: auto;
  height: auto;
  object-fit: contain;
  border-radius: 12px;
  background-color: #ffffff; /* Fundo branco para destacar imagens transparentes */
  padding: 10px;
  margin: 12px 0;
  display: block;
  border: 1px solid rgba(255, 255, 255, 0.12);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25);
}

/* Botões de Compra (Links específicos fora do título) */
:deep(.markdown-body) p a[href*="amazon.com"],
:deep(.markdown-body) li a[href*="amazon.com"] {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.12);
  padding: 8px 16px;
  border-radius: 10px;
  color: #f97316 !important; /* Laranja da Amazon */
  font-size: 0.85rem;
  font-weight: 600;
  text-decoration: none !important;
  transition: all 0.2s ease;
  margin: 8px 0;
  box-shadow: 0 2px 6px rgba(0,0,0,0.15);
}

:deep(.markdown-body) p a[href*="amazon.com"]:hover,
:deep(.markdown-body) li a[href*="amazon.com"]:hover {
  background: rgba(249, 115, 22, 0.12);
  border-color: rgba(249, 115, 22, 0.35);
  color: #ff9800 !important;
  transform: translateY(-1px);
  box-shadow: 0 4px 14px rgba(249, 115, 22, 0.2);
}

:deep(.markdown-body) p {
  margin-bottom: 12px;
}

:deep(.markdown-body) ul, 
:deep(.markdown-body) ol {
  margin-left: 20px;
  margin-bottom: 12px;
}

:deep(.markdown-body) li {
  margin-bottom: 6px;
}

:deep(.markdown-body) strong {
  color: #ffffff;
  font-weight: 600;
}

.chat-input-container {
  padding: 20px 28px 28px 28px;
  background: transparent;
}

.chat-input-area {
  background: var(--input-bg);
  border: 1px solid var(--border-color);
  border-radius: 24px;
  display: flex;
  align-items: flex-end;
  padding: 8px 14px 8px 20px;
  transition: all 0.25s ease;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.chat-input-area:focus-within {
  border-color: var(--input-focus);
  box-shadow: 0 0 0 1px var(--input-focus), 0 4px 20px rgba(0,0,0,0.25);
  background: rgba(30, 31, 37, 0.85);
}

textarea {
  flex: 1;
  background: transparent;
  border: none;
  outline: none;
  color: var(--text-primary);
  font-size: 0.95rem;
  line-height: 1.5;
  padding: 8px 0;
  resize: none;
  max-height: 150px;
}

textarea::placeholder {
  color: #6b7280;
}

button {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  border: none;
  background-color: transparent;
  color: var(--text-secondary);
  display: flex;
  justify-content: center;
  align-items: center;
  transition: all 0.2s;
  margin-bottom: 2px;
}

button:hover:not(:disabled) {
  color: #ffffff;
  background-color: rgba(255, 255, 255, 0.08);
}

button:disabled {
  color: #4b5563;
  cursor: not-allowed;
}

/* Loading dots */
.loading {
  display: flex;
  gap: 6px;
  align-items: center;
  padding: 12px 0;
}

.dot {
  width: 6px;
  height: 6px;
  background-color: #9ca3af;
  border-radius: 50%;
  animation: bounce 1.4s infinite ease-in-out both;
}

.dot:nth-child(1) { animation-delay: -0.32s; }
.dot:nth-child(2) { animation-delay: -0.16s; }

@keyframes bounce {
  0%, 80%, 100% { transform: scale(0.2); }
  40% { transform: scale(1); }
}

@keyframes popIn {
  0% {
    opacity: 0;
    transform: translateY(24px) scale(0.88);
  }
  75% {
    transform: translateY(-2px) scale(1.02);
  }
  100% {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}
</style>
