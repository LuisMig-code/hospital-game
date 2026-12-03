# Hospital Game — documentação

Jogo top-down feito em **Python + Pygame (pygame-ce)**. Cada partida gera, a partir de uma **seed**, uma dungeon de hospital com salas, corredores e portas. O personagem nasce no canto superior esquerdo, anda tile a tile, pode correr gastando estamina, abre e fecha portas e só enxerga o que está perto dele (névoa de guerra). Cada sala tem de 3 a 5 zumbis — o zumbi clássico, médicos, enfermeiras e cadeirantes, conforme o tema da sala — que saem do chão (ou levantam dele) quando o personagem os vê e ficam vagando pela sala.

## Índice

| Documento | Conteúdo |
|---|---|
| [arquitetura.md](arquitetura.md) | Módulos, loop do jogo e ordem de desenho |
| [sistemas.md](sistemas.md) | Geração da dungeon, portas, zumbis, combate, movimento, estamina, visão, câmera/zoom, renderização do mapa e efeitos visuais |
| [assets.md](assets.md) | Sprite sheet do personagem, tileset do hospital e como os recortes funcionam |
| [configuracao.md](configuracao.md) | Todas as constantes de `settings.py` |
| [testes.md](testes.md) | Como rodar os testes e o que cada um cobre |
| [historico.md](historico.md) | O que foi implementado em cada etapa |

## Como rodar

Requisitos: Python 3.14 (testado), `pygame-ce` (tem wheels para Python 3.14; o `pygame` clássico pode não ter) e `opencv-python-headless` (toca o vídeo do elevador na troca de andar; sem ele o jogo funciona, com uma tela escura no lugar do vídeo).

```bash
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe main.py            # seed aleatória
venv\Scripts\python.exe main.py 42         # seed específica
venv\Scripts\python.exe main.py hospital   # seed em texto também funciona
```

A mesma seed sempre gera a mesma dungeon (layout e variações visuais).

## Controles

| Tecla | Ação |
|---|---|
| WASD / setas | Andar (um tile por vez; segurando, anda contínuo). **Duas teclas juntas andam na diagonal** (ex.: W+A). Parado, apertar outra direção primeiro só vira; segurando, anda em seguida |
| Shift (segurar) | Correr — 2x mais rápido, gasta estamina |
| Espaço | Zumbi colado → **ataca**. Senão, na frente do **elevador de saída** → entra. Senão, parado em cima ou do lado de um **kit médico** → pega. Senão, porta à frente (ou embaixo) → abre/fecha. Senão → **ataca** com a faca na direção em que ele está virado (dano em área) |
| H | Usa um kit médico guardado (+2 de vida) |
| M | Abre/fecha o **mapa** do que já foi descoberto (pausa o jogo): salas com zumbis em vermelho claro, portas já abertas em verde e nunca abertas em carmesim |

Objetivo: cada andar começa com o personagem saindo de um **elevador**; ache o **elevador de saída** (numa sala longe) e aperte **Espaço** na frente dele para ir ao próximo andar (vida e kits continuam). Morrer começa uma run nova no andar 1.

Salas temáticas: cada sala é uma Recepção, Enfermaria, Emergência, Centro cirúrgico, Necrotério ou Depósito, com parede, porta, piso e **móveis com colisão** do tema (veja [sistemas.md](sistemas.md)).

Vida: o personagem tem **10**; zumbis a até 5 tiles vão atrás dele e cada golpe tira **2** e o empurra para longe do zumbi. Zumbi que sobrevive a um golpe da faca também é lançado 1 tile para longe. Vida 0 é **game over** e a mesma dungeon recomeça.
| Roda do mouse | Zoom contínuo e suave entre 1x e 2x (para cima aproxima) |
| R | Começar uma run nova (andar 1, seed aleatória) |
| G | Mostrar/esconder o grid |
| V | Ligar/desligar a névoa de guerra e a iluminação (mostra o mapa inteiro) |
| C | Ligar/desligar a **visão computacional**: marca os tiles onde a imagem mostra um zumbi (vermelho), uma porta (azul), um elevador (laranja) ou um kit médico (verde) |
| ESC | Sair |

## Estrutura de pastas

```
main.py              loop do jogo, câmera, zoom, névoa, HUD
settings.py          todas as constantes ajustáveis
dungeon.py           geração procedural (BSP) a partir da seed; spawn
doors.py             posicionamento das portas e abrir/fechar
player.py            movimento em grid, corrida, estamina, animação
zombies.py           zumbis: spawn por sala, surgir do chão, vagar, colisão, vida/morte
combat.py            combate: área de dano do golpe, acertos, números de dano
fov.py               campo de visão (linha de visão) e memória do explorado
lighting.py          névoa com bordas suaves e luz em volta do personagem
sprites.py           recorte dos sprite sheets (personagem andando/atacando e zumbi)
tileset.py           recorte do tileset do hospital e desenho do mapa
map_view.py          mapa do andar (tecla M) sobre o quadro de prancheta
cv_detector.py       visão computacional (tecla C): acha zumbis, portas, elevadores e kits nos pixels do quadro
models/              classificador treinado da visão computacional (zumbi_tiles.npz)
tools/cv_dataset.py  gera os dados de treino da visão (quadros do jogo + rótulos)
tools/cv_train.py    treina e avalia o classificador e grava models/zumbi_tiles.npz
tools/export_frames.py   exporta os recortes em PNG para conferência
tests/               testes unitários (unittest)
assets/personagem/   sprite sheet do personagem
assets/background/   tileset do hospital (pisos, paredes, portas)
assets/monster/      sprite sheets dos zumbis (clássico, médico, enfermeira, cadeirante)
docs/                esta documentação
```
