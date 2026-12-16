# Histórico de desenvolvimento

Registro do que foi implementado em cada etapa, da mais recente para a mais antiga. Ao adicionar algo novo, inclua uma entrada aqui e atualize os outros documentos afetados.

## 2026-12-15 — Travamentos do bot: detecção, causa e correção — branch `cv-implementation`
- Novo `tools/bot_stuck.py`: roda seeds sorteadas ou escolhidas, compara a posição a cada 10 s de jogo e, se o personagem ficou parado, salva a seed, o estado do bot e a tela. As seeds ficam em `tools/bot_seeds_travadas.json`.
- De 10 seeds sorteadas, 2 travaram (753909 e 902823), pela mesma causa de uma gravação do jogo (945705). A visão marcava o próprio personagem como zumbi ao cruzar uma porta, e o Espaço do "ataque" **fechava a porta**. Na volta, o bot achava que não havia caminho, descartava a pilha e parava em `andar_explorado`.
- Correções:
  - os tiles do personagem na captura (`Game.cv_me`) não contam como zumbi;
  - junto de uma porta, o bot só ataca zumbi visto em 2 análises seguidas, e ignora o que fez o Espaço mexer na porta;
  - porta fechada no caminho é reaberta, e a volta sem caminho fica na pilha;
  - `andar_explorado` só depois de 3 novas rodadas;
  - porta cuja travessia foi largada no meio não conta mais como atravessada (escondia a saída na seed 416503);
  - elevador marcado em cima de uma porta é ignorado, e o bot vira para cima antes de tentar entrar.
- Depois: as mesmas 10 seeds e outras 10 sorteadas pegaram o elevador, sem nenhuma parada. Detalhes em [bot.md](bot.md#travamentos-causas-e-correções).
- Constantes novas `BOT_BACK_TRIES` e `BOT_RETRY_ROUNDS`. 12 testes novos em `tests/test_bot.py`.

## 2026-12-14 — Bot explora o andar (DFS pelas portas), pega kits e entra no elevador — branch `cv-implementation`
- O bot (`bot.py`) não para mais na primeira sala. O andar vira um **grafo**:
  - os nós são as regiões separadas por portas (sala, corredor, ou os dois), e cada uma é lida inteira;
  - as arestas são as portas que a visão computacional acha e o mapa confirma.
- Uma **busca em profundidade** percorre o grafo:
  - vai até o tile em frente à porta mais perto ainda não tentada, vira, abre com Espaço (só se estiver fechada) e passa reto;
  - empilha a porta e, sem porta nova, volta pela do topo da pilha;
  - porta que dá num nó já lido não é atravessada;
  - pilha vazia sem porta pendente: usa as portas da tela que a visão não marcou e, se nem assim, "Andar explorado".
- Depois de ler um nó, pega os **kits** que a visão achou nele: para em cima, aperta Espaço e confere pelo contador. Um kit só conta se aparecer em 2 análises, para ignorar os falsos positivos da visão.
- Com vida ≤ 4, kit guardado e nenhum zumbi a até 5 tiles, usa o kit (**H**).
- **Elevador de saída** visto pela visão, com caminho: prioridade máxima. O bot separa a chegada (acima de onde nasceu) da saída, vai até a frente e aperta Espaço; no caminho só luta com zumbi colado. No andar novo, recomeça.
- Na tela: X nas portas já resolvidas e contorno na porta da travessia. O HUD mostra o estado (`explorando lidos/total · salas n`, `abrindo porta`, `voltando (n)`, `pegando kit`, `indo ao elevador`...). Eventos novos no log: `porta`, `atravessou`, `voltando`, `voltou`, `kit`, `cura`, `elevador`, `reserva` e `andar_explorado`.
- Novo `tools/bot_eval.py`: roda o bot sem janela em várias seeds e mostra o andar alcançado, o tempo, as salas, os kits e os golpes. Em 18 seeds, o bot pegou o elevador em todas (um golpe levado no total); em 3 andares seguidos, duas seeds chegaram ao andar 4.
- Constantes novas `BOT_ELEVATOR_ENGAGE`, `BOT_HEAL_HP`, `BOT_KIT_CONFIRM`, `BOT_PICKUP_TRIES`, `BOT_EXIT_TRIES`, `BOT_DOOR_TRIES` e `BOT_DOOR_COOLDOWN`. Novos testes do grafo, da DFS, dos kits, do elevador e da cura; o teste de integração agora vai até o elevador.
- Corrigido: o desenho do bot quebrava o jogo quando ele ficava sem caminho.

## 2026-12-05 — Documentação do bot — branch `cv-implementation`
- Novo [bot.md](bot.md) com o algoritmo do bot passo a passo:
  - o que ele pode saber;
  - o laço de cada quadro (diagrama);
  - a sala por flood fill, o que conta como lido e a fórmula dos alvos;
  - o objetivo com linha de visão, o BFS e quando o caminho é refeito;
  - o combate e os cuidados com o Espaço;
  - as três formas de destravar;
  - os estados (diagrama) e como as teclas chegam ao jogo;
  - o formato do log com um exemplo;
  - a referência das funções e do estado interno;
  - as limitações.
- `README.md` ganhou o link para o novo documento no índice. A tabela de controles, que estava partida ao meio por três parágrafos, foi consertada.
- `sistemas.md` agora aponta para o novo documento.

## 2026-12-05 — Bot que lê a sala e gravação da tela — branch `cv-implementation`
- **B** liga um bot (`bot.py`) que joga no lugar do teclado. Ele anda pela sala onde está até que todo tile dela tenha estado visível numa análise da visão computacional, e então mostra "Sala lida". Antes de explorar, sempre ataca zumbis a até 2 tiles: vira para a direção de maior dano e aperta Espaço.
- O bot vê zumbis, portas, elevadores e kits **só pela visão computacional**. Paredes, móveis e portas, para o caminho, vêm do mapa, mas só nos tiles já descobertos. Ele não lê a horda nem os kits.
- Caminho por BFS (8 direções, sem cortar quina), até um tile que **enxerga** o alvo. Se trava, evita o tile por um tempo; alvos sem caminho são abandonados e registrados no log.
- O jogo guarda, a cada análise, os tiles vistos e inteiros na imagem (`Game.cv_seen`) e conta as análises (`cv_count`). `cv_sync` faz a análise na hora, para os testes.
- **F9** grava a tela (`recorder.py`): vídeo `.mp4` a 30 quadros/s (thread + `cv2.VideoWriter`) e um log `.jsonl` com as análises, decisões, ataques e o fim da sala, com tempo e número do quadro. Ficam em `gravacoes/`, fora do git. `main.py --bot` começa com o bot e gravando; `--gravar` só grava.
- HUD: `BOT: explorando lidos/total`, `combate` ou `sala lida` e `● REC`. Na tela: os tiles da sala ainda não lidos, o caminho e o objetivo do bot. Os controles no rodapé ganharam B e F9.
- Novos `tests/test_bot.py` e `tests/test_recorder.py` e constantes `BOT_*` e `REC_*`.

## 2026-12-02 — Visão computacional: portas, elevadores e kits — branch `cv-implementation`
- A tecla **C** também marca **portas** em azul (os 2 tiles, aberta ou fechada), **elevadores** em laranja (os 2 tiles de parede, chegada e saída) e **kits médicos** em verde, olhando só os pixels.
- Um SVM linear por classe sobre os mesmos atributos HOG + cor (`cv_detector.CLASSES`). O modelo guarda os pesos, viés e limiar de cada classe. `CV_COLOR` virou `CV_COLORS`. O HUD mostra `CV: Z · P · E · K`.
- O gerador de dados abre e fecha portas, sorteia a animação dos elevadores e visita de propósito as salas com elevador e com kit (100 andares). Com a névoa, portas, elevadores e kits contam nos tiles já descobertos (escurecidos).
- No teste, em andares nunca vistos (precisão / revocação): zumbi 0,94 / 0,93; porta 0,98 / 0,95; elevador 0,97 / 0,98; kit 0,98 / 0,88. O kit escurecido pela névoa é o mais difícil (revocação 0,67).

## 2026-12-02 — Visão computacional (tecla C) — branch `cv-implementation`
- **C** liga um detector de zumbis que olha **só os pixels** do quadro desenhado e pinta de **vermelho suave** os tiles onde vê um zumbi. Funciona com e sem névoa e em qualquer zoom.
- Novo `cv_detector.py`. Cada tile visível vira uma janela de 48×80 px (o tile e o corpo acima dele), com atributos HOG e de cor. Um SVM linear decide se há zumbi. A análise roda numa thread a cada 0,1 s, e as marcas entram e saem suavemente.
- Treino com quadros gerados pelo próprio jogo e rotulados pelas posições dos zumbis (só no treino): `tools/cv_dataset.py` (80 andares) e `tools/cv_train.py` (hard negatives, limiar pela validação, teste em andares nunca vistos). O modelo `models/zumbi_tiles.npz` vai no repositório. No teste: precisão 0,95, revocação 0,93 por tile.
- `draw_world` foi dividido: `render_view()` monta o quadro (usado também pelo gerador de dados), e as marcas são pintadas depois da análise.
- Novas constantes `CV_*`, `tests/test_cv.py`, e `dataset/` no `.gitignore`. O HOG e o SVM ficaram em numpy, porque o OpenCV 5 não traz mais `HOGDescriptor` nem `cv2.ml`.

## 2026-11-12 — Mapa (tecla M)
- **M** abre o mapa do que já foi descoberto, sobre o quadro de prancheta (`Worn Pixel Art Hospital Map Board_map.png`), e pausa o jogo; M ou ESC fecham.
- Salas que ainda têm zumbi vivo nascido nelas em **vermelho claro**, salas limpas na cor normal; portas já abertas alguma vez em **verde**, nunca abertas em **carmesim**; elevadores (a saída em amarelo depois de descoberta), kits vistos e o personagem piscando.
- Painel do quadro: título com o andar, salas limpas/descobertas no círculo, legenda nas 5 linhas e "[M] fechar".
- Zumbi ganhou `home` (sala onde nasceu) e porta ganhou `opened`; os eventos do loop foram para `Game.handle_event` e o quadro para `Game.frame`.

## 2026-11-12 — Zumbis médico, enfermeira e cadeirante
- 3 tipos novos de zumbi, com sheets próprios (`assets/monster/`), misturados ao zumbi clássico. Começam caídos e **levantam do chão** quando vistos (a morte ao contrário); ao morrer, **caem** e o corpo some aos poucos.
- Atributos por tipo (`ZOMBIE_KINDS`): enfermeira frágil e rápida (vida 7), médico como o clássico, cadeirante resistente (vida 14), lento vagando e rápido perseguindo em linha reta (mais lento na diagonal).
- O tipo é sorteado pelo tema da sala (`Theme.zombies`): enfermeiras na Enfermaria/Emergência, médicos no Centro cirúrgico/Necrotério, cadeirantes na Recepção/Enfermaria, o clássico no Depósito. As posições dos zumbis não mudaram.
- Parados, os tipos novos ficam virados para o lado em que andaram; o dano do golpe vem do tipo.

## 2026-11-11 — Caixas sempre fechadas
- O caixote aberto (`crate_open`, com brilho de loot) saiu do Depósito: todas as caixas aparecem fechadas. Ele fica no catálogo para o futuro sistema de loot.

## 2026-11-11 — Tarja do HUD no topo
- O HUD saiu de cima do mapa: agora é uma **tarja preta** de 52 px no topo (`HUD_BAR_H`), e o mundo é desenhado só abaixo dela (a câmera centraliza o personagem nessa área).
- Esquerda: barras de vida e estamina e os kits; meio: a mensagem temporária (nome da sala, kit guardado...); direita: andar e abatidos e, menor, seed, tile e zoom.

## 2026-11-11 — Pegar kit do lado
- O Espaço também pega um kit médico **colado** no personagem (8 direções, sem quina de parede), não só embaixo dele; o personagem vira para o kit. Preferência: embaixo, à frente, depois os outros lados.

## 2026-11-11 — Vídeo na troca de andar
- Depois que as portas da saída fecham, toca em tela cheia o vídeo do elevador (portas abrindo para a luz, ~7,9 s, com som), com "Andar N" aparecendo no fim; Espaço/Enter pulam.
- Quadros lidos com OpenCV (`opencv-python-headless`, nova dependência); som extraído para `elevator_video.wav` por `tools/extract_video_audio.py`. Sem OpenCV, volta a tela escura de antes.

## 2026-11-11 — Elevadores e andares
- O andar começa com o personagem saindo do **elevador de chegada** (animação das portas abrindo com ele dentro); o spawn é a frente desse elevador.
- O **elevador de saída** fica numa sala sorteada entre as mais longe; pulsa a luz com o personagem perto. **Espaço** na frente dele: portas abrem, ele entra, portas fecham, "Andar N" e o próximo andar começa, **mantendo vida e kits**.
- Game over (e a tecla R) começam uma **run nova**: seed aleatória, andar 1. HUD mostra o andar.
- Sheets do elevador recortados (chegada e saída); o vídeo `.mp4` não é usado.

## 2026-11-11 — Camas maiores
- Camas de pé passam a 2×2 tiles (52 px de largura, ~2,4 tiles de altura no desenho) e camas deitadas/quebrada a 3×2 (88–90 px). Nas laterais da Enfermaria ficam só criados-mudos, suportes de soro e gaveteiros.

## 2026-11-11 — Estantes maiores
- Estantes (cheia, com sangue, vazia) aumentadas como os armários: 2 tiles de largura e ~2 tiles de altura, só na parede de cima. A estante quebrada (no chão do Depósito) também ficou um pouco maior. Nas laterais entram gaveteiros, caixas e caixotes.

## 2026-11-11 — Armários maiores
- Armários altos (de vidro, de metal, enferrujado), lockers e armários baixos aumentados: agora ocupam 2 tiles de largura e os altos ficam com ~2 tiles de altura, mais altos que o personagem. Por isso só vão encostados na parede de cima (nas laterais só entram móveis de 1 tile).

## 2026-11-11 — Salas temáticas, cenário novo e móveis com colisão
- Piso, paredes e portas trocados pelos sheets novos (o `hospital-tiles.png` deixou de ser usado): piso em blocos 3×3 com 32 variações, 6 estilos de parede com pilares, janelas e detalhes, portas duplas por tema.
- 6 temas de sala: **Recepção** (sempre a do spawn), **Enfermaria**, **Emergência**, **Centro cirúrgico**, **Necrotério** e **Depósito**, cada um com parede, porta, piso e móveis próprios; o nome aparece no HUD ao entrar.
- ~95 props recortados dos 3 sheets de cenário: móveis encostados nas paredes, grupos no meio das salas grandes, alguns soltos e detalhes no chão. Densidade moderada (≤ 24% da sala), nunca perto de portas ou do spawn e **nunca fechando passagem**.
- **Colisão**: personagem e zumbis não atravessam móveis; os móveis não bloqueiam a visão. O personagem passa por trás dos móveis (desenho ordenado pela base).

## 2026-11-11 — Kit médico
- 3 sprites novas recortadas: kit girando (com brilho), personagem pegando e guardando o kit, personagem usando o kit.
- Cada sala tem **40%** de chance de ter um kit **flutuando** no chão.
- **Espaço** em cima do kit pega e guarda (sem limite), mas **atacar tem preferência**: com zumbi colado (8 direções) o Espaço ataca — inclusive com porta à frente.
- **H** usa um kit: animação de cura e **+2 de vida** no brilho; golpe antes disso cancela sem gastar. HUD mostra "Kits: N".

## 2026-11-10 — Zumbis enxergam mais longe
- Raio de perseguição dos zumbis aumentado de 3 para **5 tiles** (`ZOMBIE_CHASE_RADIUS`).

## 2026-11-10 — Zumbi lançado pelo golpe
- Zumbi que sobrevive ao golpe do personagem é **lançado 1 tile para o lado oposto** a ele (8 direções, 0,15 s); parede, porta fechada ou outro zumbi atrás seguram. Cancela o passo e o preparo do golpe do zumbi.

## 2026-11-10 — Vida, zumbis atacando e game over
- Personagem com **10 de vida** (barra Vida no HUD).
- Zumbis a até **3 tiles** perseguem o personagem (busca de caminho curta, 8 direções, podem sair da sala por portas abertas; porta fechada segura) e, colados nele, preparam e dão um golpe de **2 de dano** (intervalo de 1 s). Longe, voltam a vagar onde estão.
- Ao levar golpe: animação de dano de `damage.png` (agora recortado), **empurrão de 1 tile** para o lado oposto ao zumbi (sem empurrão contra parede/zumbi: dano curto), sem controle durante o dano e **1 s invulnerável piscando**; número `-2` e moldura vermelha na tela.
- Vida 0: o personagem cai, **GAME OVER** e a mesma dungeon recomeça depois de 3 s.
- Espaço não fecha porta com zumbi dentro.

## 2026-11-10 — Zumbis na diagonal
- Zumbis passam a sortear entre 8 direções (retas e diagonais) ao vagar, com a mesma regra de não cortar quina e a mesma velocidade em px/s; na diagonal usam o sprite horizontal.

## 2026-11-10 — Movimento na diagonal
- Duas teclas juntas (W+A, W+D, S+A, S+D) andam na diagonal, tile a tile, na mesma velocidade em px/s.
- A diagonal não corta quina; bloqueada, o personagem desliza pelo eixo livre (ex.: W+A rente a uma parede à esquerda → sobe).
- Na diagonal usa o sprite horizontal; ataque e portas continuam nas 4 direções.

## 2026-11-10 — Zumbis sem pausa
- `ZOMBIE_IDLE_TIME` zerado: os zumbis emendam uma caminhada na outra. Cercados, tentam de novo a cada 0,1–0,3 s.

## 2026-11-10 — Ataque no Espaço e zumbis mais ativos
- O ataque passou para o **Espaço**, o mesmo botão das portas: com uma porta à frente (ou embaixo do personagem) o Espaço abre/fecha; senão, ataca. Clique esquerdo e J não atacam mais.
- Zumbis ficam parados no máximo **1 s** (antes 1–4 s) antes de voltar a andar.

## 2026-11-10 — Virar antes de andar e alcance do golpe
- Parado, apertar outra direção primeiro só **vira** o personagem; segurando a tecla ele anda depois de 0,12 s (`TURN_DELAY`). Na mesma direção, ou já andando, segue sem pausa.
- Golpe: alcance para a frente reduzido de 3 para **2 tiles** a partir do personagem (`ATTACK_REACH`); lados e trás iguais.

## 2026-11-10 — Parado olhando para onde andava
- Ao parar, o personagem continua virado para a direção em que andava (antes sempre voltava a olhar de frente). Poses paradas `idle_right/left/up` vêm do 1º quadro de cada caminhada.

## 2026-11-10 — Ataque e combate
- Sprite de ataque com faca recortada (`atack_spritsheet.png`): 9 quadros por direção, contorno magenta removido, alinhada com o personagem parado; esquerda = direita espelhada.
- **Clique esquerdo / J** ataca na direção em que o personagem está virado; durante o ataque ele não anda.
- Dano em área centrado no tile à frente: **11** no impacto, **6** colado nele, **4** a 2 tiles. Só acerta quem o personagem vê.
- Zumbis com **10 de vida**: piscam e mostram barra de vida ao levar dano; ao morrer afundam no chão (surgir ao contrário) e contam em "Abatidos".
- Números de dano flutuando; controles num painel no rodapé.
- `damage.png` adicionado ao projeto, ainda sem uso (zumbis ainda não atacam).

## 2026-11-09 — Zoom pela roda do mouse
- Teclas `+`/`-` substituídas pela **roda do mouse**: zoom contínuo de 1x a 2x (0,1 por clique, frações em touchpad), com transição suave.
- Zooms fracionários escalados com `smoothscale`; 1x e 2x continuam nítidos.

## 2026-11-09 — Recuperação de estamina 2x mais rápida
- Andando: de +5/s para **+10/s**; parado: de +10/s para **+20/s** (o gasto correndo continua −25/s).

## 2026-11-09 — Zumbis
- Sprite do zumbi recortada (`assets/monster/zombie_spritesheet_32x32.png`): parado, andando nas 4 direções e saindo do chão; fundo magenta e franja roxa removidos; escala 2×.
- 3 a 5 zumbis enterrados por sala; saem do chão quando o personagem os vê pela primeira vez.
- Depois vagam pela própria sala: andam 1–4 tiles numa direção aleatória e ficam 1–4 s parados.
- Zumbis bloqueiam o personagem (e uns aos outros); ainda sem dano.
- Personagem e zumbis desenhados ordenados por profundidade, com sombra.

## 2026-11-09 — Correção: corte reto na iluminação
- A escuridão da luz só cobria um quadrado em volta do personagem (~10 tiles para cada lado); além dele as áreas exploradas ficavam mais claras, criando um corte reto por volta dos 12 tiles. Agora a tela inteira recebe a escuridão da borda e a névoa das áreas exploradas é compensada para manter o mesmo brilho.

## 2026-11-09 — Melhorias visuais
- Sombras das paredes no piso (degradê no topo e nas laterais dos tiles encostados em parede).
- Sombra sob os pés do personagem.
- Profundidade nas portas: passando atrás de uma porta da parede de cima, ela fica por cima do personagem, semitransparente.
- Névoa com bordas suaves (`lighting.FogLayer`) no lugar dos quadrados tile a tile.
- Luz em volta do personagem que escurece até a borda da visão, com tremulação sutil de lâmpada.
- HUD com painel semitransparente, texto com sombra e barra de estamina arredondada.

## 2026-11-07 — Spawn no canto superior esquerdo e portas
- O personagem nasce no chão mais próximo do canto superior esquerdo.
- **Portas duplas** em todas as entradas das salas (cima, baixo, laterais), começando fechadas; **Espaço** abre/fecha a porta à frente.
- Porta fechada bloqueia passagem e visão; ao abrir, a visão é recalculada.
- Visão: paredes vizinhas de chão visível também aparecem (a parede inteira de uma sala fica visível, não só os primeiros tiles).

## 2026-11-07 — Remoção do círculo de visão
- Círculo branco em volta do personagem removido (o alcance continua 8 tiles, só não é mais desenhado).

## 2026-11-07 — Visão maior, círculo de visão, zoom e documentação
- Raio de visão aumentado de 5 para **8 tiles**.
- **Círculo** semitransparente em volta do personagem mostrando o alcance da visão (some com V).
- Zoom de 0,5x removido; agora só 1x e 2x.
- Documentação criada em `docs/`.

## 2026-11-07 — Tileset do hospital (`2407356`)
- `tileset.py`: recorte automático das 10 peças do `hospital-tiles.png` e remoção do contorno roxo.
- Piso de azulejo contínuo (3×3 placas) com manchas de sangue ocasionais.
- Paredes frontais com 2 tiles de altura, pilares nas pontas, ventilações e faixas variadas; parede baixa onde a parede tem 1 tile de espessura.
- A visão revela a metade de cima das paredes altas.
- Grid desenhado só sobre o piso.

## 2026-11-07 — Base do jogo (`9820838`)
- Dungeon procedural por seed (BSP): salas e corredores; depois ajustada para corredores com 2–3 tiles de largura e salas maiores.
- Grid de 32×32 px; inicialmente verde (chão) e cinza (parede).
- Recorte do sprite sheet do personagem (idle e 4 direções).
- Velocidade 30% maior (195 px/s).
- Movimento **tile a tile** (nunca para entre dois tiles).
- Corrida com Shift (2x) e **estamina**: −25/s correndo, +5/s andando, +10/s parado; cansaço até 20 ao zerar.
- Zoom com `+`/`-`.
- **Névoa de guerra** com linha de visão (paredes bloqueiam) e memória do que já foi explorado.

## Próximos passos sugeridos
- Usar as portas simples (`door_single_*`) — hoje todas as portas têm 2 tiles.
- Zumbis perseguirem e atacarem o personagem (vida do personagem, usando a sprite `damage.png`).
