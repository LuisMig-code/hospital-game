"""Configurações globais do jogo."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
CHARACTER_SHEET = ASSETS / "personagem" / "Chibi Character Animation Sprite Sheet.png"
FLOOR_SHEET = ASSETS / "background" / "Seamless Grungy Hospital Floor Tileset.png"
WALL_SHEET = ASSETS / "background" / "Pixel Hospital Wall Tileset.png"
DOOR_SHEET = ASSETS / "background" / "Industrial Teal Door Tile Sprite Sheet.png"
ELEVATOR_ARRIVE_SHEET = ASSETS / "cenario" / "Haunted Elevator Sprite Sheet_chegada.png"
ELEVATOR_EXIT_SHEET = ASSETS / "cenario" / "Pixel Art Elevator Sprite Sheet_elevator out.png"
FLOOR_VIDEO = ASSETS / "cenario" / "Elevator_doors_opening_with_glow_50d001eb.mp4"   # troca de andar
FLOOR_VIDEO_SOUND = ASSETS / "cenario" / "elevator_video.wav"    # som do vídeo (tools/extract_video_audio.py)
MAP_BOARD = ASSETS / "background" / "Worn Pixel Art Hospital Map Board_map.png"   # quadro do mapa (M)
PROP_SHEETS = {
    "equip": ASSETS / "cenario" / "Detailed Hospital Equipment Sprite Sheet.png",
    "furn": ASSETS / "cenario" / "Hospital Furniture Sprite Sheet on Transparent Background.png",
    "weath": ASSETS / "cenario" / "Weathered Medical Facility Prop Sprite Sheet.png",
}
ZOMBIE_SHEET = ASSETS / "monster" / "zombie_spritesheet_32x32.png"
ATTACK_SHEET = ASSETS / "personagem" / "atack_spritsheet.png"
DAMAGE_SHEET = ASSETS / "personagem" / "damage.png"   # personagem levando dano (com e sem empurrão)
MEDKIT_SHEET = ASSETS / "items" / "medkit" / "Two-Row Green Medkit Sprite Sheet_stay.png"   # kit no chão
PICKUP_SHEET = ASSETS / "personagem" / "Chibi Medic Kit Animation Sprite Sheet.png"        # pegando o kit
HEAL_SHEET = ASSETS / "personagem" / "Chibi Medic Healing Animation Sprite Sheet.png"      # usando o kit

# Tela / grid
TILE = 32
SCREEN_W, SCREEN_H = 1280, 720
FPS = 60

# Zoom da câmera (roda do mouse, contínuo e suave)
ZOOM_MIN = 1.0                  # mais afastado (e zoom inicial)
ZOOM_MAX = 2.0                  # mais aproximado
ZOOM_STEP = 0.1                 # quanto cada "clique" da roda muda o zoom
ZOOM_SMOOTHING = 12             # velocidade da transição (maior = chega mais rápido)

# Mapa (em tiles)
MAP_W, MAP_H = 80, 60

# Cores
COLOR_FLOOR = (60, 170, 80)     # verde: dá para andar (fallback sem tileset)
COLOR_WALL = (90, 90, 90)       # cinza: não dá para andar (fallback sem tileset)
COLOR_WALL_TOP = (35, 40, 42)   # topo das paredes visto de cima
COLOR_DOOR_CLOSED = (120, 80, 40)  # porta fechada (fallback sem tileset)
COLOR_DOOR_OPEN = (50, 35, 20)     # porta aberta (fallback sem tileset)
COLOR_GRID = (0, 0, 0, 40)      # linhas do grid (com transparência)
COLOR_BG = (20, 20, 20)
COLOR_TEXT = (255, 255, 255)

# Variações do mapa (escolhidas pela seed)
FLOOR_DECAL_CHANCE = 0.22       # chance de um bloco 3x3 de piso ter um detalhe (sangue, rachadura...)
WALL_DETAIL_CHANCE = 0.18       # chance de um trecho de parede ter janela/placa/luminária...

# Sombras e luz
WALL_SHADOW_TOP = 20            # px de sombra no piso logo abaixo de uma parede
WALL_SHADOW_SIDE = 8            # px de sombra no piso ao lado de uma parede
WALL_SHADOW_ALPHA = 150         # intensidade máxima da sombra das paredes (0-255)
PLAYER_SHADOW_ALPHA = 130       # sombra (elipse) sob os pés do personagem
OCCLUDER_ALPHA = 150            # opacidade da porta quando o personagem passa atrás dela
LIGHT_EDGE_ALPHA = 110          # escurecimento na borda do raio de visão (0 = sem queda de luz)
LIGHT_FLICKER = True            # tremulação sutil da luz (lâmpada de hospital)
HUD_PANEL_ALPHA = 150           # opacidade do painel do rodapé (controles)
HUD_BAR_H = 52                  # altura da tarja do HUD no topo (o mundo é desenhado abaixo dela)
COLOR_HUD_BAR = (0, 0, 0)       # cor da tarja

# Mapa (tecla M): quadro centralizado na tela, jogo pausado
MAP_SCREEN_H = 700              # altura do quadro do mapa na tela (a largura segue a proporção)
MAP_BLINK = 0.5                 # segundos de cada piscada do ponto do personagem
MAP_SHADE = 170                 # escurecimento do jogo atrás do mapa (0-255)
MAP_COLORS = {
    "floor": (206, 222, 230),       # chão de sala limpa ("cor normal", azul-claro de planta)
    "corridor": (160, 180, 192),    # chão de corredor
    "enemies": (238, 140, 135),     # chão de sala que ainda tem zumbi vivo nascido nela
    "wall": (88, 104, 118),         # paredes exploradas (contorno das salas)
    "door_opened": (70, 200, 90),   # porta já aberta alguma vez (mesmo se fechada depois)
    "door_new": (160, 16, 36),      # porta nunca aberta (vermelho carmesim)
    "elevator_in": (150, 150, 150), # elevador de chegada
    "elevator_out": (245, 205, 60), # elevador de saída (depois de descoberto)
    "medkit": (60, 210, 80),        # kit médico visto e ainda no chão (cruz)
    "player": (255, 255, 255),      # personagem (ponto piscando)
    "ink": (38, 44, 34),            # texto escrito no quadro
}

# Visão (névoa de guerra)
VISION_RADIUS = 8               # raio de visão em tiles
FOG_EXPLORED_ALPHA = 160        # escurecimento do já descoberto fora da visão (0-255)
COLOR_UNEXPLORED = (0, 0, 0)

# Jogador
PLAYER_SPEED = 150 * 1.3        # pixels por segundo (andando) — 195 px/s
RUN_MULT = 2.0                  # correndo (Shift) anda 2x mais rápido
PLAYER_SPRITE_HEIGHT = 48       # altura do sprite na tela (1.5 tile)
ANIM_FPS = 13                   # frames de animação por segundo (2x correndo)
TURN_DELAY = 0.12               # parado: apertar outra direção só vira; segurando, anda depois disso

# Estamina
STAMINA_MAX = 100
STAMINA_DRAIN = 25              # gasto por segundo correndo (100 -> 0 em 4 s)
STAMINA_REGEN_IDLE = 20         # recuperação por segundo parado
STAMINA_REGEN_WALK = 10         # recuperação por segundo andando normal
STAMINA_RECOVER_TO_RUN = 20     # ao zerar, fica "cansado" até recuperar isso

# Zumbis
ZOMBIE_SIZE = 64                # quadro de 32 px escalado 2x (pixel art nítida; ~ altura do personagem)
ZOMBIES_PER_ROOM = (3, 5)       # mínimo e máximo de zumbis por sala
ZOMBIE_SPEED = 45               # pixels por segundo (bem mais lento que o jogador)
ZOMBIE_IDLE_TIME = (0.0, 0.0)   # segundos parado entre caminhadas (0 = emenda uma caminhada na outra)
ZOMBIE_WANDER_STEPS = (1, 4)    # tiles andados em cada caminhada
ZOMBIE_ANIM_FPS = 6             # animação parado/andando
ZOMBIE_EMERGE_FPS = 8           # animação saindo do chão (8 quadros = 1 s)

# Combate
ATTACK_FPS = 22                 # 9 quadros de ataque ≈ 0,4 s
ATTACK_HIT_FRAME = 5            # quadro em que o golpe acerta (começo do rastro)
ATTACK_DAMAGE = (11, 6, 4)      # dano no impacto, colado no impacto, a 2 tiles do impacto
ATTACK_REACH = 2                # alcance do golpe à frente do personagem (em tiles)
ZOMBIE_HP = 10                  # vida de cada zumbi
ZOMBIE_DEATH_FPS = 14           # zumbi afundando no chão ao morrer (surgir ao contrário)
HIT_FLASH_TIME = 0.12           # segundos piscando ao levar dano
HP_BAR_TIME = 2.0               # segundos mostrando a barra de vida depois de um golpe
DAMAGE_TEXT_TIME = 0.7          # segundos do número de dano flutuando

# Vida do personagem e ataque dos zumbis
PLAYER_HP = 10                  # vida do personagem
ZOMBIE_DAMAGE = 2               # dano de cada golpe de zumbi
ZOMBIE_CHASE_RADIUS = 5         # zumbis a até 5 tiles (Chebyshev) perseguem o personagem
ZOMBIE_CHASE_SPEED = 70         # pixels por segundo perseguindo (vagando: ZOMBIE_SPEED)
ZOMBIE_CHASE_SEARCH = 6         # o caminho é procurado até essa distância além do raio
ZOMBIE_ATTACK_WINDUP = 0.4      # segundos preparando o golpe, colado no personagem
ZOMBIE_ATTACK_COOLDOWN = 1.0    # segundos entre um golpe e o próximo preparo
ZOMBIE_LUNGE = 7                # pixels que o zumbi avança ao dar o golpe (só visual)
KNOCKBACK_TIME = 0.15           # segundos do empurrão de 1 tile ao levar um golpe
ZOMBIE_KNOCKBACK_TIME = 0.15    # segundos do zumbi sendo lançado 1 tile ao levar golpe do personagem
HURT_FPS = 12                   # animação de dano (6 quadros com empurrão = 0,5 s)
PLAYER_INVULN_TIME = 1.0        # segundos invulnerável (piscando) depois do dano
HIT_SCREEN_FLASH = 0.35         # segundos do vermelho nas bordas da tela ao levar golpe
GAME_OVER_TIME = 3.0            # segundos de "GAME OVER" antes de recomeçar a mesma dungeon

# Tipos de zumbi. "classic" é o zumbi de 32 px (sai de um buraco no chão);
# os outros vêm de sheets de 6 linhas (parado, 4 caminhadas, morte): começam
# caídos e levantam (a morte ao contrário); ao morrer, caem e o corpo some.
#   hp: vida | speed / chase_speed: px/s vagando / perseguindo
#   diagonal: fator da velocidade nos passos diagonais (cadeira de rodas vira mal)
#   damage: dano do golpe | anim_fps: parado/andando | rise_fps: surgir/levantar
#   death_fps: morrer | corpse_time: segundos do corpo sumindo depois de cair
ZOMBIE_HEIGHT = 54              # altura na tela dos zumbis novos em pé (o personagem tem 48)
ZOMBIE_KINDS = {
    "classic": dict(sheet=ZOMBIE_SHEET, hp=ZOMBIE_HP, speed=ZOMBIE_SPEED, chase_speed=ZOMBIE_CHASE_SPEED,
                    diagonal=1.0, damage=ZOMBIE_DAMAGE, anim_fps=ZOMBIE_ANIM_FPS,
                    rise_fps=ZOMBIE_EMERGE_FPS, death_fps=ZOMBIE_DEATH_FPS, corpse_time=0.0),
    "doctor": dict(sheet=ASSETS / "monster" / "Zombie Doctor Pixel Sprite Sheet.png",
                   hp=10, speed=45, chase_speed=70, diagonal=1.0, damage=2,
                   anim_fps=9, rise_fps=8, death_fps=10, corpse_time=1.2),
    "nurse": dict(sheet=ASSETS / "monster" / "Zombie Nurse Pixel Sprite Sheet.png",
                  hp=7, speed=55, chase_speed=85, diagonal=1.0, damage=2,
                  anim_fps=11, rise_fps=10, death_fps=10, corpse_time=1.2),
    "wheelchair": dict(sheet=ASSETS / "monster" / "Pixel Zombie Wheelchair Animation Sheet.png",
                       hp=14, speed=30, chase_speed=95, diagonal=0.6, damage=2,
                       anim_fps=9, rise_fps=7, death_fps=10, corpse_time=1.2),
}

# Kit médico
MEDKIT_ROOM_CHANCE = 0.4        # chance de uma sala ter um kit no chão
MEDKIT_HEAL = 2                 # vida recuperada por kit (até PLAYER_HP)
MEDKIT_SIZE = 26                # largura do kit na tela, em px
MEDKIT_ANIM_FPS = 8             # kit girando (8 quadros = 1 volta por segundo)
MEDKIT_BOB = 3                  # px que o kit sobe e desce flutuando
PICKUP_FPS = 14                 # animação de pegar e guardar o kit (6 quadros ≈ 0,43 s)
HEAL_FPS = 12                   # animação de usar o kit (8 quadros ≈ 0,67 s)
HEAL_FRAME = 4                  # quadro da animação em que a vida é recuperada (começa o brilho)

# Salas temáticas e móveis
FURNITURE_DENSITY = 0.24        # fração máxima dos tiles de uma sala ocupada por móveis

# Elevadores e andares
ELEVATOR_WIDTH = 68             # largura do elevador na tela (px, ~2 tiles)
ELEVATOR_FPS = 10               # quadros por segundo das animações do elevador
ELEVATOR_NEAR = 3               # tiles: perto disso a saída fica com a luz pulsando
ELEVATOR_WALK_TIME = 0.5        # segundos do personagem entrando no elevador
FLOOR_FADE_TIME = 1.2           # segundos da tela escura com "Andar N" entre andares (sem o vídeo)
FLOOR_VIDEO_TEXT_TIME = 2.0     # últimos segundos do vídeo com "Andar N" aparecendo por cima
FLOOR_VIDEO_VOLUME = 0.8        # volume do som do vídeo (0 a 1)

# Visão computacional (tecla C): marca os tiles onde a imagem mostra zumbi, porta, elevador ou kit
CV_MODEL = ROOT / "models" / "zumbi_tiles.npz"   # classificador treinado (tools/cv_train.py)
CV_INTERVAL = 0.1               # segundos entre duas análises do quadro
CV_FADE = 0.25                  # segundos para a marcação aparecer/sumir (sem piscar)
CV_COLORS = {                   # cor suave da marcação de cada classe (cv_detector.CLASSES)
    "zumbi": (255, 70, 70),         # vermelho
    "porta": (70, 140, 255),        # azul
    "elevador": (255, 150, 40),     # laranja
    "kit": (80, 220, 110),          # verde
}
CV_ALPHA = 80                   # opacidade máxima do preenchimento (0-255)

# Bot (tecla B): lê a sala inteira com a visão computacional, atacando antes os zumbis perto
BOT_ENGAGE_RADIUS = 2           # zumbi visto a até isso (tiles, Chebyshev): ataca antes de explorar
BOT_GOAL_REACH = 2              # anda até ficar a isso (tiles) do tile da sala ainda não lido
BOT_STUCK_TIME = 1.5            # segundos sem sair do tile: evita o próximo tile do caminho
BOT_STUCK_FORGET = 3.0          # por quantos segundos evita esse tile
BOT_MAX_FAR_ATTACKS = 3         # golpes seguidos num zumbi a 2 tiles que não chega: passa a ignorá-lo
BOT_IGNORE_TIME = 3.0           # por quantos segundos
BOT_ELEVATOR_ENGAGE = 1         # indo ao elevador de saída: só luta com zumbi colado
BOT_HEAL_HP = 4                 # vida <= isso, com kit guardado e sem zumbi perto: usa o kit (H)
BOT_PICKUP_TRIES = 2            # Espaços num kit que não vem: desiste dele
BOT_KIT_CONFIRM = 2             # análises que precisam ver o kit para ele contar (falso positivo da visão)
BOT_EXIT_TRIES = 2              # Espaços numa frente de elevador que não entra: tenta outra
BOT_DOOR_TRIES = 3              # Espaços numa porta que não abre: deixa para depois
BOT_DOOR_COOLDOWN = 8.0         # segundos que uma porta sem caminho (ou travada) fica de lado
BOT_BACK_TRIES = 3              # voltas sem caminho até desistir da porta do topo da pilha
BOT_RETRY_ROUNDS = 3            # andar explorado sem achar a saída: rodadas de nova tentativa
BOT_PATH_COLOR = (80, 220, 230)    # caminho planejado (ciano)
BOT_TODO_COLOR = (255, 255, 255)   # contorno dos tiles da sala ainda não lidos

# Gravação da tela (F9; no modo bot liga sozinha): vídeo MP4 + log .jsonl
REC_DIR = ROOT / "gravacoes"
REC_FPS = 30                    # quadros por segundo do vídeo
REC_QUEUE = 120                 # quadros esperando para gravar (cheia: perde quadros, não trava)
