# Bot que joga sozinho — algoritmo completo

Este documento explica **como o bot pensa**: de onde vem cada informação, como ele decide a sala, o que conta como "lido", como escolhe para onde andar, quando luta, como sai de situações travadas e como tudo fica gravado. O resumo para quem só quer usar está em [sistemas.md](sistemas.md#bot-leitura-da-sala--tecla-b-botpy-mainpy). As constantes estão em [configuracao.md](configuracao.md#bot-tecla-b).

Etapa atual: **ler a sala inteira** onde o personagem está e parar. Ir para as outras salas é a próxima etapa.

## Índice
1. [Como usar](#como-usar)
2. [O que o bot pode saber](#o-que-o-bot-pode-saber)
3. [O laço de cada quadro](#o-laço-de-cada-quadro)
4. [A sala como o bot a conhece](#1-a-sala-como-o-bot-a-conhece-room_region)
5. [O que já foi lido](#2-o-que-já-foi-lido-covered)
6. [Os alvos](#3-os-alvos)
7. [Para onde andar](#4-para-onde-andar-find_path--view_goal)
8. [Quando a sala está lida](#5-quando-a-sala-está-lida)
9. [Combate](#combate-sempre-primeiro)
10. [Destravar](#destravar)
11. [Estados](#estados)
12. [Como as teclas chegam ao jogo](#como-as-teclas-chegam-ao-jogo)
13. [O que aparece na tela](#o-que-aparece-na-tela)
14. [Gravação e log](#gravação-e-log)
15. [Referência das funções](#referência-das-funções-botpy)
16. [Testes e resultados](#testes-e-resultados)
17. [Limitações e próximos passos](#limitações-e-próximos-passos)

## Como usar

```bash
venv\Scripts\python.exe main.py --bot 42   # seed 42, bot e gravação já ligados
venv\Scripts\python.exe main.py --gravar   # joga normalmente, gravando
```

| Tecla | O que faz |
|---|---|
| **B** | Liga/desliga o bot. Liga junto a visão computacional (C), porque é por ela que o bot enxerga. Sem o modelo treinado, só avisa |
| **C** | Desligar a visão computacional desliga também o bot |
| **F9** | Começa/termina a gravação (`gravacoes/*.mp4` + `*.jsonl`) |

Com o bot ligado, o teclado de movimento, o Espaço e o H não valem: as teclas vêm do bot. As outras teclas (B, C, F9, M, V, G, zoom, R, ESC) continuam com você.

## O que o bot pode saber

O bot joga **como uma pessoa olhando a tela**. A regra é:

| Informação | De onde vem | Por quê |
|---|---|---|
| Zumbis, portas, elevadores, kits | **só** da visão computacional: `game.cv_found` (tiles que o detector marcou nos pixels) | é o que a imagem mostra; o bot erra quando o detector erra |
| Paredes, piso, móveis, portas (para o caminho) | do mapa (`game.dungeon`), mas **só nos tiles já descobertos** (`game.vision.explored`) | é o que já apareceu na tela; tile preto é desconhecido |
| O que foi "lido" | `game.cv_seen` (tiles visíveis **e** inteiros na imagem de cada análise) | ver abaixo |
| O personagem | `tile`, `target` (tile de destino no meio do passo), `facing`, `hp`, `busy`, `dead` | o jogador sabe onde está e para onde olha |

O bot **nunca** lê `game.horde` (os zumbis de verdade) nem `game.medkits`. As portas do mapa só servem para o caminho e para limitar a sala; o **número de portas** do resumo vem da visão computacional.

## O laço de cada quadro

`Game.frame` chama `RoomBot.update(game, dt)` antes da lógica do jogo. O bot devolve as teclas daquele quadro.

```mermaid
flowchart TD
    A[update] --> B{andar novo?}
    B -- sim --> R[reset]
    B -- não --> C
    R --> C{phase == play<br/>e vivo?}
    C -- não --> W[esperando<br/>nenhuma tecla]
    C -- sim --> D[junta análise nova<br/>covered ∪= cv_seen]
    D --> E{personagem<br/>ocupado?}
    E -- sim --> N[nenhuma tecla]
    E -- não --> F{zumbi visto<br/>a ≤ 2 tiles?}
    F -- sim --> G[combate:<br/>vira e aperta Espaço]
    F -- não --> H[região, fronteira, alvos]
    H --> I{sobrou alvo?}
    I -- não --> J[sala_lida]
    I -- sim --> K[caminho até ver o alvo<br/>segura a tecla do passo]
```

Detalhes do começo do laço:
- **Andar novo.** Se `game.dungeon` mudou (troca de andar ou run nova), o bot zera tudo (`reset("andar novo")`).
- **Esperando.** Fora da fase `play` (chegada do elevador, vídeo da troca de andar, saída) ou com o personagem morto, o bot fica em `esperando` e não aperta nada.
- **Ocupado.** Com `player.busy` (atacando, levando dano, empurrado), o bot não aperta nada. O golpe precisa terminar.
- **`here`.** O tile de referência é `player.target or player.tile`: no meio de um passo, o bot já pensa a partir do tile para onde está indo. Isso deixa o passo seguinte emendar sem pausa.

## 1. A sala como o bot a conhece (`room_region`)

É um **flood fill em 4 direções** a partir de `here`. Um tile entra na região se:
- **já foi descoberto** (está em `vision.explored`, ou seja, já apareceu na tela);
- é **chão** (`dungeon.is_floor`). Tile de móvel conta: o móvel bloqueia o passo, mas o tile é da sala;
- **não é porta** (`dungeon.door_at`). As portas fecham a sala; sem isso, o flood fill vazaria para o corredor.

```
##########        R = região (a partir de @)
#RRRR#...#        D = porta: não entra, e o outro lado também não
#R@mRD...#        m = móvel: entra
#RRRRD...#
#RRRR#...#
##########
```

Se o personagem está numa porta ou fora do chão, a região é só o tile dele.

A região **cresce** conforme o personagem anda e descobre mais da sala. Ela é recalculada a cada quadro de exploração.

## 2. O que já foi lido (`covered`)

"Lido" quer dizer: **a visão computacional analisou uma imagem em que esse tile aparecia à vista**.

A cada análise (a cada `CV_INTERVAL` = 0,1 s), o jogo calcula `seen_in_view(cam, size)`:
- os tiles em `vision.visible` (na linha de visão do personagem, sem névoa);
- que estão **inteiros** dentro da imagem analisada. Isso importa no zoom 2x, em que o raio de visão (8 tiles) passa da borda da tela, e meio tile cortado não conta.

Esse conjunto vai junto com a imagem para a thread da análise. Quando a análise fica pronta, ele vira `game.cv_seen` e `game.cv_count` sobe 1. O bot percebe que `cv_count` mudou (`_see`) e acumula:

```
covered ∪= cv_seen
```

Na mesma hora o bot atualiza:
- `zombies` = os zumbis desta análise (substitui, porque zumbis andam);
- `found[porta|elevador|kit]` ∪= o que a análise achou (acumula, porque essas coisas não se mexem).

O tile só conta depois que a análise **terminou**. Um tile que passou pela tela entre duas análises não está lido.

## 3. Os alvos

```
alvos = (região − covered) ∪ fronteira(região) − inalcançáveis
```

- **região − covered**: tiles da sala já descobertos que nenhuma análise leu.
- **fronteira** (`frontier`): vizinhos em 4 direções da região que **ainda não foram descobertos**. Se existe algum, a sala pode continuar além do que já apareceu, por exemplo além do raio de visão (8 tiles). A fronteira faz o bot andar até ver a sala inteira.
- **inalcançáveis**: alvos que o bot desistiu de ler (ver [Destravar](#destravar)).

Paredes descobertas não são fronteira (estão em `explored`), então a fronteira some quando a sala inteira, com as paredes em volta, já apareceu.

## 4. Para onde andar (`find_path` + `view_goal`)

### O objetivo: um lugar de onde se **vê** o alvo

`view_goal(dungeon, alvos, BOT_GOAL_REACH)` devolve uma função `goal(tile)` que é verdade quando:
- o tile está a até `BOT_GOAL_REACH` (2) de algum alvo, pela mesma régua circular do campo de visão (`fov.in_radius`);
- **e** desse tile se enxerga o alvo: todos os tiles da linha entre os dois deixam ver através (`sees`, que usa a mesma linha `fov._line` do campo de visão).

Por que exigir a linha de visão? Sem ela, o bot parava perto de um alvo que estava atrás de uma quina, a 2 tiles mas sem vê-lo, e nunca o lia (aconteceu nas seeds 1 e 3).

Como a visão alcança 8 tiles, o alvo normalmente é lido **muito antes** de o bot chegar ao objetivo. O objetivo é só a garantia de que, chegando lá, o alvo vai aparecer.

### O caminho: BFS

`find_path(dungeon, explored, here, goal, blocked)` é uma **busca em largura** (todos os passos custam 1), a partir de `here`:
- **8 direções**, sem cortar quina: a diagonal só vale se os dois tiles retos do lado estão livres (`zombies.can_step`, a mesma regra do personagem e dos zumbis);
- só por tiles **descobertos** e **andáveis** (sem parede, móvel ou porta fechada);
- fora de `blocked` = tiles dos **zumbis vistos** + tiles **travados**;
- para no **primeiro** tile em que `goal(tile)` é verdade. Como é BFS, é o objetivo mais perto em número de passos;
- limite de 4000 tiles visitados.

Resultado:
- lista de tiles do caminho (sem `here`);
- `[]` se `here` já é um objetivo (o bot já enxerga um alvo de perto);
- `None` se não há caminho.

Se não há caminho desviando dos zumbis, tenta de novo **sem** desviar deles (o zumbi pode sair). Se ainda assim não há, todos os alvos atuais viram **inalcançáveis** (evento `inalcancavel`).

### Quando o caminho é refeito

A cada quadro de exploração, o caminho é recalculado se:
- chegou uma **análise nova** (zumbis e alvos mudaram), ou
- **não há caminho**, ou
- o bot **mudou de tile** desde o último cálculo (`_planned_from != here`).

Na prática, o bot replaneja a cada tile e a cada 0,1 s. Ele sempre segue para o alvo mais próximo, que muda conforme a sala aparece e vai sendo lida.

### O passo

O próximo tile do caminho dá o passo `(dx, dy)`, e `step_keys` aperta as teclas: `D`/`A` para x, `S`/`W` para y; a diagonal aperta duas. As teclas ficam seguradas também no meio do passo, então o personagem emenda o próximo sem pausa (a mesma regra de quem segura a tecla).

## 5. Quando a sala está lida

Quando a lista de alvos fica **vazia**:
- todo tile da região foi lido (ou foi declarado inalcançável);
- não há fronteira: a sala apareceu inteira.

O estado vira `sala_lida`, e o bot mostra uma vez por sala:

> Sala lida — P portas · E elevador · K kits · Z zumbis à vista

`summary()` conta o que a visão computacional achou:
- **portas** e **elevadores**: tiles achados a até 2 tiles da região (eles ficam nas paredes), agrupados em vizinhos (`_groups`), porque cada um ocupa 2 tiles;
- **kits**: tiles de kit dentro da região;
- **zumbis**: zumbis da última análise dentro da região.

A sala é identificada pelo menor tile da região (`min(region)`), então a mensagem não se repete. Depois disso, o bot fica parado e **só luta**.

## Combate: sempre primeiro

Antes de explorar, o bot procura **ameaças**: zumbis da última análise a até `BOT_ENGAGE_RADIUS` (2) tiles de `here`, em Chebyshev (`max(|dx|, |dy|)`), que não estejam sendo ignorados.

Havendo ameaça:
1. o estado vira `combate` e o caminho é descartado (depois, replaneja do zero);
2. se o personagem está no meio de um passo, o bot **solta as teclas** e espera ele parar;
3. escolhe o zumbi **mais perto** (empate: o menor tile, para ser estável);
4. `attack_direction` testa as 4 direções: para cada uma, o ponto de impacto é o tile à frente, e `combat.damage_map(impacto, tile)` diz quanto dano cai no tile do zumbi. Fica a de **maior dano**; no empate, a direção atual (não perde tempo virando). Todo tile a até 2 do personagem é alcançável por alguma direção;
5. se o personagem não está virado para ela, aperta só a tecla dessa direção. Parado, isso **só vira** (regra do `TURN_DELAY`), sem andar;
6. já virado, aperta **Espaço** (evento `ataque`).

### Cuidados com o Espaço

O Espaço segue a ordem de `Game.action`: zumbi colado → ataca; senão, elevador de saída à frente → entra; senão, kit → pega; senão, porta à frente ou embaixo → abre/fecha; senão → ataca. Com o zumbi **colado**, o ataque sempre vence. Com o zumbi **a 2 tiles**, não:
- **porta** à frente ou embaixo do personagem: o Espaço abriria/fecharia a porta;
- **elevador** visto logo acima do personagem: o Espaço entraria no elevador.

Nesses casos o bot **não aperta nada** e espera o zumbi chegar perto.

### Zumbi que não chega

Zumbi a 2 tiles que não se aproxima (preso atrás de um móvel, por exemplo) levaria golpes para sempre. Depois de `BOT_MAX_FAR_ATTACKS` (3) golpes seguidos nele, o bot o **ignora** por `BOT_IGNORE_TIME` (3 s) (evento `ignora_zumbi`) e volta a explorar. A contagem zera quando não há ameaça.

## Destravar

Três situações podem prender o bot, e cada uma tem uma saída:

| Situação | Como percebe | O que faz | Evento |
|---|---|---|---|
| Algo invisível no caminho (zumbi que a visão não viu, colisão) | `BOT_STUCK_TIME` (1,5 s) no mesmo tile, com caminho | o próximo tile do caminho fica proibido (`stuck`) por `BOT_STUCK_FORGET` (3 s) e o caminho é refeito | `travado` |
| Chegou ao objetivo mas o alvo não é lido | `at_goal`, parado no tile de onde planejou, por `BOT_STUCK_TIME` | os alvos a até `BOT_GOAL_REACH + 1` dali (ou todos, se nenhum) viram inalcançáveis | `inalcancavel` |
| Nenhum caminho até os alvos | `find_path` devolve `None` mesmo sem desviar de zumbis | todos os alvos atuais viram inalcançáveis | `inalcancavel` |

Inalcançáveis **saem dos alvos**, então não seguram o fim da sala. O resumo `sala_lida` informa quantos foram.

O relógio do "parado" (`base`, `base_since`) recomeça a cada tile novo e é zerado no combate, para que o tempo lutando não conte como travado (antes disso, o bot desistia da sala logo depois de lutar).

## Estados

```mermaid
stateDiagram-v2
    [*] --> esperando
    esperando --> explorando: phase play e vivo
    explorando --> combate: zumbi a ≤ 2
    combate --> explorando: sem ameaça
    explorando --> sala_lida: sem alvos
    sala_lida --> combate: zumbi a ≤ 2
    combate --> sala_lida: sem ameaça e sem alvos
    explorando --> esperando: chegada, morte
    sala_lida --> esperando: andar novo (reset)
```

| Estado | HUD | O bot |
|---|---|---|
| `esperando` | `BOT: esperando` | não aperta nada |
| `combate` | `BOT: combate` | vira e ataca |
| `explorando` | `BOT: explorando lidos/total` | anda até ver os alvos |
| `sala_lida` | `BOT: sala lida` | parado; só luta |

`lidos/total` vem de `progress()`: `|região ∩ covered|` / `|região ∪ alvos|`. O total inclui a fronteira, então cresce enquanto a sala aparece.

## Como as teclas chegam ao jogo

```
RoomBot.update ─► BotInput(keys, space, heal)
                      │
Game.frame ───────────┤ keys  → Game.step(dt, keys)   (no lugar de pygame.key.get_pressed())
                      │ space → Game.action()
                      └ heal  → Game.use_medkit()
```

- `Keys` é um `dict` que devolve `False` para tecla ausente, igual ao `get_pressed()`.
- O bot passa pelas **mesmas regras** do jogador: virar antes de andar, não cortar quina, estamina, a ordem do Espaço. Ele não move o personagem direto.
- O bot nunca aperta Shift (não corre) nem H (`heal` fica para a próxima etapa).

## O que aparece na tela

Desenhado por `Game.draw_bot` **depois** da análise da visão computacional, então nunca entra nela:
- contorno branco discreto (`BOT_TODO_COLOR`) nos tiles da região **ainda não lidos**;
- pontos ciano (`BOT_PATH_COLOR`) no caminho e um quadrado no objetivo;
- HUD com o estado e o progresso, e `● REC` em vermelho quando grava.

## Gravação e log

`recorder.py` (`ScreenRecorder`) grava um par de arquivos com o mesmo nome em `gravacoes/` (fora do git):

```
gravacoes/2026-12-05_14-32-10_seed42.mp4
gravacoes/2026-12-05_14-32-10_seed42.jsonl
```

### Vídeo

- A janela inteira, como você vê: mundo, marcas da visão computacional, caminho do bot, HUD.
- `REC_FPS` (30) quadros por segundo **de jogo**: `capture(screen, dt)` acumula `dt` e guarda um quadro a cada 1/30 s. Se o jogo atrasa, não empilha quadros repetidos.
- No quadro, só a cópia dos pixels (`pygame.image.tobytes`, rápida). Converter para BGR e gravar (`cv2.VideoWriter`, codec `mp4v`) fica numa **thread**.
- Fila de `REC_QUEUE` (120) quadros: se o disco não acompanha, o quadro é perdido, mas o jogo não trava.
- Sem OpenCV, só o log é gravado.
- `stop()` espera a fila esvaziar e fecha o vídeo. Sair com ESC ou fechar a janela também para a gravação.

### Log `.jsonl`

Um objeto JSON por linha. Toda linha tem:
- `t`: segundos desde o começo da gravação (tempo de jogo);
- `quadro`: quantos quadros o vídeo já tem. Para achar o momento no vídeo: `quadro / 30` segundos.

| Evento | Quando | Campos |
|---|---|---|
| `gravacao` | começo | `seed`, `video` |
| `run` | run nova | `seed` |
| `andar` | andar novo | `andar`, `seed`, `salas` |
| `bot` | B | `ligado` |
| `reset` | bot zerado | `motivo` (`início`, `andar novo`) |
| `analise` | cada análise nova da visão computacional | `n`, `tile`, `vida`, `zumbis` (tiles), `porta`/`elevador`/`kit` (acumulados), `lidos` |
| `decisao` | o objetivo do caminho mudou | `tile`, `alvo`, `faltam` (alvos), `sala` (tamanho da região) |
| `ataque` | Espaço em combate | `tile`, `direcao`, `zumbi`, `dano_esperado`, `vida` |
| `ignora_zumbi` | zumbi a 2 que não chega | `zumbi` |
| `travado` | parado com caminho | `tile`, `evita` |
| `inalcancavel` | desistiu de alvos | `tiles` |
| `sala_lida` | fim da sala | `tiles`, `inalcancaveis`, `portas`, `elevadores`, `kits`, `zumbis` |

Exemplo (encurtado):

```json
{"t": 0.0, "quadro": 0, "evento": "gravacao", "seed": "42", "video": "2026-12-05_14-32-10_seed42.mp4"}
{"t": 2.1, "quadro": 63, "evento": "analise", "n": 1, "tile": [3, 4], "vida": 10, "zumbis": [[6, 5]], "porta": 2, "elevador": 2, "kit": 0, "lidos": 41}
{"t": 2.1, "quadro": 63, "evento": "decisao", "tile": [3, 4], "alvo": [5, 7], "faltam": 18, "sala": 54}
{"t": 3.4, "quadro": 102, "evento": "ataque", "tile": [4, 5], "direcao": "right", "zumbi": [5, 5], "dano_esperado": 11, "vida": 10}
{"t": 9.8, "quadro": 294, "evento": "sala_lida", "tiles": 60, "inalcancaveis": 0, "portas": 2, "elevadores": 1, "kits": 1, "zumbis": 0}
```

Para depurar: ache no log o evento suspeito (um `travado`, um `inalcancavel`), pegue o `quadro` e abra o vídeo nesse ponto.

```powershell
Get-Content gravacoes\*.jsonl | Select-String '"evento": "(travado|inalcancavel|sala_lida)"'
```

## Referência das funções (`bot.py`)

As funções de cima não dependem de janela (só das constantes de teclas do pygame) e são testadas isoladamente.

| Função / classe | Entrada → saída | Papel |
|---|---|---|
| `Keys` | `dict` | teclado virtual; tecla ausente = `False` |
| `step_keys(step)` | `(dx, dy)` → `Keys` | teclas de um passo; diagonal = duas |
| `BotInput` | `keys`, `space`, `heal` | o que o bot aperta no quadro |
| `room_region(dungeon, explored, start)` | → `set` de tiles | flood fill 4 direções: chão descoberto, sem portas |
| `frontier(region, explored)` | → `set` | vizinhos não descobertos da região |
| `find_path(dungeon, explored, start, is_goal, blocked, limit)` | → `list` / `[]` / `None` | BFS 8 direções sem cortar quina |
| `attack_direction(player, zombie, facing)` | → `(direção, dano)` | golpe de maior dano; empate fica na direção atual |
| `sees(dungeon, a, b)` | → `bool` | linha de visão (regra do `fov`) |
| `view_goal(dungeon, targets, reach)` | → função `goal(tile)` | perto de um alvo **e** vendo-o |
| `ring(tiles, radius)` | → `set` | tiles e tudo a até `radius` (Chebyshev) |
| `_groups(tiles)` | → `int` | quantos grupos de tiles vizinhos (8 direções) |
| `RoomBot(log)` | | o bot; `log` recebe os eventos (no jogo, `recorder.log`) |
| `RoomBot.update(game, dt)` | → `BotInput` | o laço de cada quadro |
| `RoomBot.reset(reason)` | | zera o estado |
| `RoomBot.summary()` | → `dict` | portas, elevadores, kits e zumbis da sala |
| `RoomBot.progress()` | → `(lidos, total)` | para o HUD |

Estado interno do `RoomBot` (útil ao depurar):

| Campo | O que guarda |
|---|---|
| `state` | `esperando`, `combate`, `explorando`, `sala_lida` |
| `covered` | tiles já lidos pela visão computacional |
| `cv_count` | última análise já contada |
| `zombies` | zumbis da última análise |
| `found` | portas, elevadores e kits acumulados |
| `region`, `targets` | sala atual e alvos que faltam |
| `path`, `goal` | caminho e objetivo |
| `_planned_from`, `at_goal` | de onde o caminho foi calculado; se já está num objetivo |
| `unreachable` | alvos abandonados |
| `stuck` | tile → até quando evitar |
| `base`, `base_since` | tile atual e desde quando está nele |
| `attacks`, `ignore` | golpes em zumbi longe; zumbi → até quando ignorar |
| `done_regions` | salas já anunciadas como lidas |

## Testes e resultados

`tests/test_bot.py` e `tests/test_recorder.py` (detalhes em [testes.md](testes.md)):
- região, fronteira, caminho (quina, móveis, zumbis, porta fechada, linha de visão) e direção do golpe, em mapas pequenos desenhados com texto;
- o bot com uma visão computacional falsa: vira e ataca; zumbi a 3 não impede explorar; sala vista inteira dá `sala_lida`; espera fora do jogo;
- no jogo de verdade (seed 42, sem janela, análise síncrona com `cv_sync`): lê a sala inicial inteira em até 60 s de jogo, sem morrer.

Rodado à mão em 23 seeds (0 a 13, 21, 34, 42, 55, 89, 144, 233, 377 e "hospital"): todas chegaram a `sala_lida` com **todo** tile de chão do retângulo da sala lido, em 1 a 33 s de jogo, abatendo até 8 zumbis. Só na seed 2 o personagem levou um golpe.

## Limitações e próximos passos

- **Depende da visão computacional.** Zumbi que o detector não vê não é atacado (pode travar o caminho, e aí entra o `travado`); kit escurecido pela névoa às vezes não aparece no resumo.
- **Não se cura** (H) e **não corre** (Shift).
- **Para na sala.** Depois de `sala_lida`, fica parado. Próxima etapa: escolher uma porta, sair, ler a próxima sala e, por fim, achar o elevador de saída.
- **Porta como limite.** Uma porta aberta continua sendo limite da sala (a região não atravessa `door_at`), o que é o desejado.
