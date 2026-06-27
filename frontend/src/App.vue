<script setup>
import Chat from './components/Chat.vue'

// Função para gerar posições e tempos randômicos para as estrelas piscantes
const getStarStyle = (index) => {
  const top = Math.random() * 100
  const left = Math.random() * 100
  const size = Math.random() * 2 + 1
  const delay = Math.random() * 8
  const duration = Math.random() * 5 + 3
  return {
    top: `${top}%`,
    left: `${left}%`,
    width: `${size}px`,
    height: `${size}px`,
    animationDelay: `${delay}s`,
    animationDuration: `${duration}s`
  }
}

// Função para gerar as órbitas dos meteoros/estrelas cadentes de forma densa
const getShootingStarStyle = (index) => {
  const top = Math.random() * 85 // Distribuído por quase toda a tela verticalmente
  const left = Math.random() * 70 + 15 // Maior espalhamento horizontal
  const delay = Math.random() * 25 + (index * 2.2) // Atrasos bem divididos para passagens constantes
  const duration = Math.random() * 2 + 1.8 // Velocidade rápida e fluida
  return {
    top: `${top}%`,
    left: `${left}%`,
    animationDelay: `${delay}s`,
    animationDuration: `${duration}s`
  }
}
</script>

<template>
  <div class="app-container">
    <!-- Orbes brilhantes de fundo (Nebulosas) -->
    <div class="glow-orb orb-1"></div>
    <div class="glow-orb orb-2"></div>
    
    <!-- Elementos Celestes Star Wars em CSS Nativo -->
    <!-- 1. Death Star no topo direito -->
    <div class="celestial death-star"></div>
    
    <!-- 2. Sóis Gêmeos de Tatooine na lateral direita -->
    <div class="tatooine-suns">
      <div class="sun-1"></div>
      <div class="sun-2"></div>
    </div>
    
    <!-- 3. Planeta Bespin com anéis na base esquerda -->
    <div class="celestial planet-saturn">
      <div class="ring"></div>
    </div>

    <!-- Naves Espaciais Minimalistas em CSS Nativo -->
    <!-- 4. Esquadrão TIE (Líder) na lateral superior esquerda -->
    <div class="starship tie-fighter tie-leader">
      <div class="tie-body"></div>
    </div>
    <!-- 5. Esquadrão TIE (Ala) -->
    <div class="starship tie-fighter tie-wingman">
      <div class="tie-body"></div>
    </div>

    <!-- 6. Imperial Star Destroyer (Super Distante) -->
    <div class="starship star-destroyer"></div>

    <!-- 7. Millennium Falcon na lateral inferior esquerda -->
    <div class="starship millennium-falcon">
      <div class="falcon-body"></div>
    </div>

    <!-- 8. X-Wing na lateral inferior direita -->
    <div class="starship x-wing">
      <div class="x-body"></div>
    </div>

    <!-- Estrelas Piscantes Nativas -->
    <div class="stars-layer">
      <div 
        v-for="n in 80" 
        :key="'star-'+n" 
        class="star" 
        :style="getStarStyle(n)"
      ></div>
    </div>
    
    <!-- Chuva de Meteoros Nativos (Aumentado para 24 meteoros) -->
    <div class="meteor-shower">
      <div 
        v-for="n in 24" 
        :key="'meteor-'+n" 
        class="meteor" 
        :style="getShootingStarStyle(n)"
      ></div>
    </div>
    
    <Chat />
  </div>
</template>

<style scoped>
.app-container {
  width: 100vw;
  height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  position: relative;
  overflow: hidden;
}

/* Orbes de nebulosa */
.glow-orb {
  position: absolute;
  border-radius: 50%;
  filter: blur(140px);
  pointer-events: none;
  opacity: 0.18;
  z-index: 0;
  animation: float 25s ease-in-out infinite alternate;
}

.orb-1 {
  width: 600px;
  height: 600px;
  background: radial-gradient(circle, #3b82f6 0%, transparent 75%);
  top: -10%;
  left: 15%;
}

.orb-2 {
  width: 550px;
  height: 550px;
  background: radial-gradient(circle, #a855f7 0%, transparent 75%);
  bottom: -5%;
  right: 15%;
  animation-delay: -12s;
}

/* Elementos Celestes Fictícios em CSS */
.celestial {
  position: absolute;
  pointer-events: none;
  z-index: 0;
  opacity: 0.22;
}

/* Estrela da Morte (Death Star) */
.death-star {
  top: 10%;
  right: 8%;
  width: 70px;
  height: 70px;
  border-radius: 50%;
  background: linear-gradient(135deg, #3a3b45 0%, #15161b 100%);
  border: 1px solid rgba(255, 255, 255, 0.05);
  box-shadow: inset -12px -12px 24px rgba(0, 0, 0, 0.95),
              0 0 15px rgba(255, 255, 255, 0.02);
  position: relative;
}

.death-star::after {
  content: '';
  position: absolute;
  top: 50%;
  left: 0;
  width: 100%;
  height: 1px;
  background: rgba(255, 255, 255, 0.08);
  transform: translateY(-50%);
}

.death-star::before {
  content: '';
  position: absolute;
  top: 22%;
  left: 22%;
  width: 15px;
  height: 15px;
  border-radius: 50%;
  background: #14151a;
  box-shadow: inset 1px 1px 3px rgba(255, 255, 255, 0.15), 
              inset -2px -2px 5px rgba(0, 0, 0, 0.9);
}

/* Sóis Gêmeos de Tatooine */
.tatooine-suns {
  position: absolute;
  top: 35%;
  right: 6%;
  display: flex;
  gap: 12px;
  pointer-events: none;
  z-index: 0;
  opacity: 0.25;
}

.sun-1, .sun-2 {
  border-radius: 50%;
  pointer-events: none;
}

.sun-1 {
  width: 40px;
  height: 40px;
  background: radial-gradient(circle, #f97316 0%, rgba(249, 115, 22, 0.2) 60%, transparent 100%);
  box-shadow: 0 0 25px rgba(249, 115, 22, 0.2);
}

.sun-2 {
  width: 26px;
  height: 26px;
  margin-top: 14px;
  background: radial-gradient(circle, #ef4444 0%, rgba(239, 68, 68, 0.2) 60%, transparent 100%);
  box-shadow: 0 0 20px rgba(239, 68, 68, 0.15);
}

/* Planeta Bespin */
.planet-saturn {
  bottom: 12%;
  left: 8%;
  width: 65px;
  height: 65px;
  border-radius: 50%;
  background: linear-gradient(135deg, #2b303c 0%, #121318 100%);
  border: 1px solid rgba(255, 255, 255, 0.05);
  box-shadow: inset -8px -8px 16px rgba(0, 0, 0, 0.8), 
              0 0 20px rgba(59, 130, 246, 0.05);
  display: flex;
  align-items: center;
  justify-content: center;
}

.ring {
  position: absolute;
  width: 110px;
  height: 12px;
  border: 1.5px solid rgba(255, 255, 255, 0.15);
  border-radius: 50%;
  transform: rotate(-15deg);
  box-shadow: 0 0 8px rgba(255, 255, 255, 0.05);
}

/* Naves Espaciais Flutuantes */
.starship {
  position: absolute;
  pointer-events: none;
  z-index: 0;
  opacity: 0.14;
}

/* TIE Fighter */
.tie-fighter {
  width: 24px;
  height: 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.tie-fighter::before,
.tie-fighter::after {
  content: '';
  width: 2px;
  height: 100%;
  background: #94a3b8;
  border-radius: 1px;
}

.tie-body {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #64748b;
  position: relative;
}

.tie-body::after {
  content: '';
  position: absolute;
  top: 50%;
  left: -5px;
  width: 18px;
  height: 2px;
  background: #94a3b8;
  transform: translateY(-50%);
  z-index: -1;
}

/* Esquadrão TIE - Líder */
.tie-leader {
  top: 25%;
  left: 10%;
  animation: drift-tie 35s ease-in-out infinite alternate;
}

/* Esquadrão TIE - Ala */
.tie-wingman {
  top: 29%;
  left: 15%;
  transform: scale(0.6);
  animation: drift-tie-wingman 35s ease-in-out infinite alternate;
  animation-delay: -2s;
  opacity: 0.09;
}

/* Imperial Star Destroyer */
.star-destroyer {
  top: 14%;
  left: 28%;
  width: 48px;
  height: 24px;
  background: #334155;
  clip-path: polygon(0% 50%, 100% 12%, 85% 50%, 100% 88%);
  animation: drift-destroyer 50s linear infinite alternate;
  opacity: 0.08;
}

/* Ponte de Comando do Destroyer */
.star-destroyer::before {
  content: '';
  position: absolute;
  top: 25%;
  right: 15%;
  width: 8px;
  height: 6px;
  background: #1e293b;
  clip-path: polygon(15% 0%, 85% 0%, 100% 100%, 0% 100%);
}

/* Millennium Falcon */
.millennium-falcon {
  bottom: 18%;
  left: 20%;
  width: 24px;
  height: 30px;
  animation: drift-falcon 42s ease-in-out infinite alternate;
}

.falcon-body {
  width: 24px;
  height: 22px;
  border-radius: 50%;
  background: #cbd5e1;
  position: relative;
  box-shadow: inset -3px -3px 6px rgba(0,0,0,0.5);
}

.falcon-body::before {
  content: '';
  position: absolute;
  top: -6px;
  left: 4px;
  width: 16px;
  height: 10px;
  background: #cbd5e1;
  clip-path: polygon(0% 100%, 30% 0%, 70% 0%, 100% 100%, 75% 100%, 50% 50%, 25% 100%);
}

.falcon-body::after {
  content: '';
  position: absolute;
  top: 6px;
  right: -3px;
  width: 4px;
  height: 7px;
  background: #94a3b8;
  border-radius: 2px;
}

/* X-Wing */
.x-wing {
  bottom: 25%;
  right: 18%;
  width: 20px;
  height: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  animation: drift-xwing 40s ease-in-out infinite alternate;
}

.x-wing::before,
.x-wing::after {
  content: '';
  position: absolute;
  width: 2px;
  height: 100%;
  background: #94a3b8;
}

.x-wing::before {
  transform: rotate(45deg);
}

.x-wing::after {
  transform: rotate(-45deg);
}

.x-body {
  width: 14px;
  height: 3px;
  background: #cbd5e1;
  border-radius: 1px;
  z-index: 2;
  position: relative;
}

/* Animações de flutuação */
@keyframes drift-tie {
  0% { transform: translate(0, 0) rotate(0deg); }
  50% { transform: translate(30px, -15px) rotate(5deg); }
  100% { transform: translate(-10px, 15px) rotate(-3deg); }
}

@keyframes drift-tie-wingman {
  0% { transform: translate(0, 0) rotate(0deg); }
  50% { transform: translate(25px, -12px) rotate(4deg); }
  100% { transform: translate(-8px, 12px) rotate(-2deg); }
}

@keyframes drift-destroyer {
  0% { transform: translate(0, 0) rotate(0deg); }
  100% { transform: translate(-20px, 10px) rotate(-2deg); }
}

@keyframes drift-falcon {
  0% { transform: translate(0, 0) rotate(-10deg) scale(0.95); }
  50% { transform: translate(25px, 20px) rotate(-5deg) scale(1); }
  100% { transform: translate(-15px, -10px) rotate(-15deg) scale(0.95); }
}

@keyframes drift-xwing {
  0% { transform: translate(0, 0) rotate(0deg); }
  50% { transform: translate(-30px, 30px) rotate(-8deg); }
  100% { transform: translate(20px, -15px) rotate(4deg); }
}

/* Camada de estrelas */
.stars-layer {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
}

.star {
  position: absolute;
  background-color: #ffffff;
  border-radius: 50%;
  opacity: 0;
  box-shadow: 0 0 5px #ffffff, 0 0 10px rgba(255, 255, 255, 0.5);
  animation: twinkle infinite ease-in-out;
}

@keyframes twinkle {
  0%, 100% { 
    opacity: 0; 
    transform: scale(0.8);
  }
  50% { 
    opacity: 0.95;
    transform: scale(1.2);
  }
}

/* Chuva de Meteoros (Estrelas Cadentes) */
.meteor-shower {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
  transform: rotate(-35deg);
}

.meteor {
  position: absolute;
  height: 2px;
  background: linear-gradient(-45deg, #ffffff, rgba(59, 130, 246, 0.4), rgba(255, 255, 255, 0));
  filter: drop-shadow(0 0 8px rgba(59, 130, 246, 0.8));
  opacity: 0;
  animation: shoot infinite linear;
}

@keyframes shoot {
  0% {
    width: 0px;
    transform: translateX(0);
    opacity: 0;
  }
  4% {
    width: 100px;
    opacity: 1;
  }
  16% {
    width: 150px;
    opacity: 0;
    transform: translateX(-500px);
  }
  100% {
    width: 0;
    transform: translateX(-500px);
    opacity: 0;
  }
}

@keyframes float {
  0% {
    transform: translate(0, 0) scale(1);
  }
  100% {
    transform: translate(50px, 30px) scale(1.1);
  }
}
</style>
