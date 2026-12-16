# Configuração (`settings.py`)

Todas as constantes ajustáveis ficam em `settings.py`.

Caminhos dos sheets: `CHARACTER_SHEET`, `ATTACK_SHEET`, `DAMAGE_SHEET`, `ZOMBIE_SHEET`, `MEDKIT_SHEET`, `PICKUP_SHEET`, `HEAL_SHEET`, `FLOOR_SHEET`, `WALL_SHEET`, `DOOR_SHEET`, `ELEVATOR_ARRIVE_SHEET`, `ELEVATOR_EXIT_SHEET`, `FLOOR_VIDEO`, `FLOOR_VIDEO_SOUND`, `MAP_BOARD` e `PROP_SHEETS` (os 3 sheets de props).

## Tela, grid e mapa

| Constante | Valor | Descrição |
|---|---|---|
| `TILE` | 32 | Tamanho de um tile em pixels |
| `SCREEN_W`, `SCREEN_H` | 1280, 720 | Tamanho da janela |
| `FPS` | 60 | Frames por segundo |
| `MAP_W`, `MAP_H` | 80, 60 | Tamanho do mapa em tiles |
| `ZOOM_MIN` | 1.0 | Zoom mais afastado (e inicial) |
| `ZOOM_MAX` | 2.0 | Zoom mais aproximado |
| `ZOOM_STEP` | 0.1 | Quanto cada clique da roda do mouse muda o zoom |
| `ZOOM_SMOOTHING` | 12 | Velocidade da transição suave (maior = chega mais rápido) |

## Cores e visual

| Constante | Valor | Descrição |
|---|---|---|
| `COLOR_FLOOR` | (60, 170, 80) | Piso quando o tileset não carrega |
| `COLOR_WALL` | (90, 90, 90) | Parede quando o tileset não carrega |
| `COLOR_WALL_TOP` | (35, 40, 42) | Topo/laterais das paredes |
| `COLOR_DOOR_CLOSED` | (120, 80, 40) | Porta fechada quando o tileset não carrega |
| `COLOR_DOOR_OPEN` | (50, 35, 20) | Porta aberta quando o tileset não carrega |
| `COLOR_GRID` | (0, 0, 0, 40) | Linhas do grid (RGBA) |
| `COLOR_BG` | (20, 20, 20) | Fundo fora do mapa |
| `COLOR_TEXT` | branco | Texto do HUD |
| `FLOOR_DECAL_CHANCE` | 0.22 | Chance de um bloco 3×3 de piso ter um detalhe do tema (sangue, rachadura...) |
| `WALL_DETAIL_CHANCE` | 0.18 | Chance de um detalhe de 2 colunas (janela, placa, luminária...) numa parede alta |
| `FURNITURE_DENSITY` | 0.24 | Fração máxima dos tiles de uma sala ocupada por móveis |

## Sombras e luz

| Constante | Valor | Descrição |
|---|---|---|
| `WALL_SHADOW_TOP` | 20 | Altura (px) da sombra no piso logo abaixo de uma parede |
| `WALL_SHADOW_SIDE` | 8 | Largura (px) da sombra no piso ao lado de uma parede |
| `WALL_SHADOW_ALPHA` | 150 | Intensidade máxima da sombra das paredes (0–255) |
| `PLAYER_SHADOW_ALPHA` | 130 | Intensidade da sombra sob o personagem |
| `OCCLUDER_ALPHA` | 150 | Opacidade da porta quando o personagem passa atrás dela |
| `LIGHT_EDGE_ALPHA` | 110 | Escurecimento na borda do raio de visão (0 = sem queda de luz) |
| `LIGHT_FLICKER` | True | Tremulação sutil da luz |
| `HUD_PANEL_ALPHA` | 150 | Opacidade do painel do rodapé (controles) |
| `HUD_BAR_H` | 52 | Altura da tarja do HUD no topo; o mundo é desenhado abaixo dela |
| `COLOR_HUD_BAR` | preto | Cor da tarja do HUD |
| `MAP_SCREEN_H` | 700 | Altura do quadro do mapa (M) na tela; a largura segue a proporção (~933) |
| `MAP_BLINK` | 0.5 | Segundos de cada piscada do personagem no mapa |
| `MAP_SHADE` | 170 | Escurecimento do jogo atrás do mapa (0–255) |
| `MAP_COLORS` | — | Cores do mapa: `floor` (sala limpa), `corridor`, `enemies` (sala com inimigos), `wall`, `door_opened` (verde), `door_new` (carmesim), `elevator_in`, `elevator_out`, `medkit`, `player`, `ink` (texto no quadro) |

## Visão

| Constante | Valor | Descrição |
|---|---|---|
| `VISION_RADIUS` | 8 | Raio de visão em tiles |
| `FOG_EXPLORED_ALPHA` | 160 | Escurecimento final do já descoberto (0 = nada, 255 = preto), já contando a luz |
| `COLOR_UNEXPLORED` | (0, 0, 0) | Cor do não descoberto |

## Jogador

| Constante | Valor | Descrição |
|---|---|---|
| `PLAYER_SPEED` | 195 (150 × 1,3) | Velocidade andando, em px/s |
| `RUN_MULT` | 2.0 | Multiplicador da velocidade ao correr |
| `PLAYER_SPRITE_HEIGHT` | 48 | Altura do sprite na tela |
| `ANIM_FPS` | 13 | Frames de animação por segundo (dobra correndo) |
| `TURN_DELAY` | 0.12 | Parado, ao apertar outra direção: só vira; segurando, anda depois desse tempo (s) |

## Estamina

| Constante | Valor | Descrição |
|---|---|---|
| `STAMINA_MAX` | 100 | Estamina máxima e inicial |
| `STAMINA_DRAIN` | 25 | Gasto por segundo correndo |
| `STAMINA_REGEN_WALK` | 10 | Recuperação por segundo andando |
| `STAMINA_REGEN_IDLE` | 20 | Recuperação por segundo parado |
| `STAMINA_RECOVER_TO_RUN` | 20 | Ao zerar, só volta a correr com essa estamina |

## Geração da dungeon (em `dungeon.py`)

| Constante | Valor | Descrição |
|---|---|---|
| `MIN_LEAF` | 14 | Tamanho mínimo de uma divisão da BSP (controla o número e o tamanho das salas) |
| `MIN_ROOM` | 6 | Tamanho mínimo de uma sala |
| `CORRIDOR_WIDTHS` | (2, 3) | Larguras possíveis dos corredores |

## Zumbis

| Constante | Valor | Descrição |
|---|---|---|
| `ZOMBIE_SIZE` | 64 | Tamanho do sprite na tela (quadro de 32 px escalado 2×) |
| `ZOMBIES_PER_ROOM` | (3, 5) | Mínimo e máximo de zumbis por sala |
| `ZOMBIE_SPEED` | 45 | Velocidade andando, em px/s |
| `ZOMBIE_IDLE_TIME` | (0.0, 0.0) | Tempo parado entre caminhadas, em segundos (0 = emendam uma caminhada na outra) |
| `ZOMBIE_WANDER_STEPS` | (1, 4) | Tiles andados em cada caminhada |
| `ZOMBIE_ANIM_FPS` | 6 | Quadros por segundo parado/andando |
| `ZOMBIE_EMERGE_FPS` | 8 | Quadros por segundo saindo do chão (8 quadros = 1 s) |

## Combate

| Constante | Valor | Descrição |
|---|---|---|
| `ATTACK_FPS` | 22 | Quadros por segundo do ataque (9 quadros ≈ 0,4 s) |
| `ATTACK_HIT_FRAME` | 5 | Quadro em que o golpe acerta |
| `ATTACK_DAMAGE` | (11, 6, 4) | Dano no impacto, colado no impacto e a 2 tiles do impacto |
| `ATTACK_REACH` | 2 | Alcance do golpe para a frente, a partir do personagem (tiles) |
| `ZOMBIE_HP` | 10 | Vida de cada zumbi |
| `ZOMBIE_DEATH_FPS` | 14 | Velocidade do zumbi afundando no chão ao morrer |
| `HIT_FLASH_TIME` | 0.12 | Segundos piscando ao levar dano |
| `HP_BAR_TIME` | 2.0 | Segundos mostrando a barra de vida depois de um golpe |
| `DAMAGE_TEXT_TIME` | 0.7 | Segundos do número de dano flutuando |

## Vida do personagem e ataque dos zumbis

| Constante | Valor | Descrição |
|---|---|---|
| `PLAYER_HP` | 10 | Vida do personagem |
| `ZOMBIE_DAMAGE` | 2 | Dano de cada golpe de zumbi |
| `ZOMBIE_CHASE_RADIUS` | 5 | Distância (tiles, Chebyshev) em que o zumbi persegue |
| `ZOMBIE_CHASE_SPEED` | 70 | Velocidade perseguindo, em px/s |
| `ZOMBIE_CHASE_SEARCH` | 6 | Quanto além do raio a busca do caminho pode ir |
| `ZOMBIE_ATTACK_WINDUP` | 0.4 | Segundos preparando o golpe |
| `ZOMBIE_ATTACK_COOLDOWN` | 1.0 | Segundos entre um golpe e o próximo preparo |
| `ZOMBIE_LUNGE` | 7 | Pixels que o zumbi avança ao bater (só visual) |
| `KNOCKBACK_TIME` | 0.15 | Duração do empurrão de 1 tile (personagem) |
| `ZOMBIE_HEIGHT` | 54 | Altura na tela dos zumbis novos (médico, enfermeira, cadeirante) em pé |
| `ZOMBIE_KINDS` | 4 tipos | Por tipo: `sheet`, `hp`, `speed`/`chase_speed` (px/s vagando/perseguindo), `diagonal` (fator da velocidade na diagonal), `damage`, `anim_fps`, `rise_fps` (surgir/levantar), `death_fps`, `corpse_time` (segundos do corpo sumindo). O `classic` usa as constantes `ZOMBIE_*` acima; valores em [sistemas.md](sistemas.md#tipos-de-zumbi) |
| `ZOMBIE_KNOCKBACK_TIME` | 0.15 | Duração do zumbi sendo lançado 1 tile pelo golpe do personagem |
| `HURT_FPS` | 12 | Quadros por segundo da animação de dano |
| `PLAYER_INVULN_TIME` | 1.0 | Segundos invulnerável (piscando) depois do dano |
| `HIT_SCREEN_FLASH` | 0.35 | Segundos da moldura vermelha ao levar golpe |
| `GAME_OVER_TIME` | 3.0 | Segundos de GAME OVER antes de recomeçar a mesma dungeon |

## Kit médico

| Constante | Valor | Descrição |
|---|---|---|
| `MEDKIT_ROOM_CHANCE` | 0.4 | Chance de uma sala ter um kit no chão |
| `MEDKIT_HEAL` | 2 | Vida recuperada por kit (até `PLAYER_HP`) |
| `MEDKIT_SIZE` | 26 | Largura do kit na tela (px) |
| `MEDKIT_ANIM_FPS` | 8 | Kit girando (8 quadros = 1 volta/s) |
| `MEDKIT_BOB` | 3 | Pixels que o kit sobe e desce flutuando |
| `PICKUP_FPS` | 14 | Animação de pegar e guardar (6 quadros ≈ 0,43 s) |
| `HEAL_FPS` | 12 | Animação de usar o kit (8 quadros ≈ 0,67 s) |
| `HEAL_FRAME` | 4 | Quadro em que a vida é recuperada |

## Elevadores e andares

| Constante | Valor | Descrição |
|---|---|---|
| `ELEVATOR_WIDTH` | 68 | Largura do elevador na tela (px, ~2 tiles) |
| `ELEVATOR_FPS` | 10 | Quadros por segundo das animações do elevador |
| `ELEVATOR_NEAR` | 3 | A até essa distância (tiles) a saída pulsa a luz |
| `ELEVATOR_WALK_TIME` | 0.5 | Segundos do personagem entrando no elevador |
| `FLOOR_FADE_TIME` | 1.2 | Segundos da tela escura com "Andar N" entre andares (só sem o vídeo) |
| `FLOOR_VIDEO_TEXT_TIME` | 2.0 | Últimos segundos do vídeo com "Andar N" aparecendo por cima |
| `FLOOR_VIDEO_VOLUME` | 0.8 | Volume do som do vídeo (0 a 1) |

## Visão computacional (tecla C)

| Constante | Valor | Descrição |
|---|---|---|
| `CV_MODEL` | `models/zumbi_tiles.npz` | Classificadores treinados (uma linha de pesos por classe, `tools/cv_train.py`); sem ele, C só avisa |
| `CV_INTERVAL` | 0.1 | Segundos entre duas análises do quadro |
| `CV_FADE` | 0.25 | Segundos para uma marca aparecer ou sumir (evita piscar) |
| `CV_COLORS` | zumbi (255, 70, 70), porta (70, 140, 255), elevador (255, 150, 40), kit (80, 220, 110) | Cor suave da marcação de cada classe: vermelho, azul, laranja e verde |
| `CV_ALPHA` | 80 | Opacidade máxima do preenchimento (a borda fina usa o dobro) |

A geometria da janela e dos atributos (`PAD_X`, `PAD_UP`, `CELL`, `BINS`, `HUE_BINS`) fica em `cv_detector.py`: mudar qualquer uma delas exige gerar o dataset e treinar de novo.

## Bot (tecla B)

| Constante | Valor | Descrição |
|---|---|---|
| `BOT_ENGAGE_RADIUS` | 2 | Zumbi visto a até isso (tiles, Chebyshev): o bot ataca antes de explorar |
| `BOT_GOAL_REACH` | 2 | O bot anda até ficar a isso de um tile da sala ainda não lido (e enxergando-o) |
| `BOT_STUCK_TIME` | 1.5 | Segundos sem sair do tile: passa a evitar o próximo tile do caminho (ou desiste do alvo, se já está no objetivo) |
| `BOT_STUCK_FORGET` | 3.0 | Por quantos segundos evita esse tile |
| `BOT_MAX_FAR_ATTACKS` | 3 | Golpes seguidos num zumbi a 2 tiles que não chega: passa a ignorá-lo |
| `BOT_IGNORE_TIME` | 3.0 | Por quantos segundos ignora esse zumbi |
| `BOT_ELEVATOR_ENGAGE` | 1 | Indo ao elevador de saída, só luta com zumbi a até isso (colado) |
| `BOT_HEAL_HP` | 4 | Vida até isso, com kit guardado e nenhum zumbi visto a até `ZOMBIE_CHASE_RADIUS`: usa o kit (H) |
| `BOT_KIT_CONFIRM` | 2 | Análises da visão computacional que precisam ver um kit para ele contar (e mais vezes visto que não visto com o tile à vista): filtra os falsos positivos |
| `BOT_PICKUP_TRIES` | 2 | Espaços em cima de um kit sem ele ser guardado: desiste dele |
| `BOT_EXIT_TRIES` | 2 | Espaços numa frente de elevador sem entrar: a frente é descartada |
| `BOT_DOOR_TRIES` | 3 | Espaços numa porta que não abre: a porta fica de lado |
| `BOT_DOOR_COOLDOWN` | 8.0 | Segundos que uma porta sem caminho, que não abriu ou travada fica de lado |
| `BOT_BACK_TRIES` | 3 | Voltas sem caminho até largar a porta do topo da pilha (uma tentativa a cada `BOT_STUCK_FORGET`) |
| `BOT_RETRY_ROUNDS` | 3 | Andar explorado sem achar a saída: quantas vezes esquece o que deu como perdido e tenta de novo |
| `BOT_PATH_COLOR` | (80, 220, 230) | Caminho e objetivo do bot na tela (ciano); também o X das portas resolvidas e o contorno da porta da travessia |
| `BOT_TODO_COLOR` | (255, 255, 255) | Contorno dos tiles da sala ainda não lidos |

## Gravação da tela (F9)

| Constante | Valor | Descrição |
|---|---|---|
| `REC_DIR` | `gravacoes/` | Pasta dos vídeos `.mp4` e logs `.jsonl` (fora do git) |
| `REC_FPS` | 30 | Quadros por segundo do vídeo (um quadro a cada 1/30 s de jogo) |
| `REC_QUEUE` | 120 | Quadros esperando para gravar; cheia, perde quadros em vez de travar |
