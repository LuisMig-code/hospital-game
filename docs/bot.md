# Bot que joga sozinho — algoritmo completo

Este documento explica **como o bot pensa**:
- de onde vem cada informação;
- como ele decide o que é uma sala e o que conta como "lido";
- como escolhe para onde andar e quando luta;
- como percorre o andar inteiro (**busca em profundidade pelas portas**);
- quando pega kits, quando se cura e como vai ao elevador;
- como sai de situações travadas e como tudo fica gravado.

O resumo para quem só quer usar está em [sistemas.md](sistemas.md#bot-explorar-o-andar--tecla-b-botpy-mainpy). As constantes estão em [configuracao.md](configuracao.md#bot-tecla-b).

Etapa atual: **jogar o andar**. O bot lê cada sala, pega os kits, atravessa as portas em profundidade, voltando quando um caminho acaba, e entra no elevador de saída assim que a visão computacional o encontra. No andar novo, recomeça.

## Índice
1. [Como usar](#como-usar)
2. [O que o bot pode saber](#o-que-o-bot-pode-saber)
3. [Prioridades de cada quadro](#prioridades-de-cada-quadro)
4. [A sala como o bot a conhece](#1-a-sala-como-o-bot-a-conhece-room_region)
5. [O que já foi lido](#2-o-que-já-foi-lido-covered)
6. [Os alvos](#3-os-alvos)
7. [Para onde andar](#4-para-onde-andar-find_path--view_goal)
8. [Quando a sala está lida](#5-quando-a-sala-está-lida)
9. [Explorar o andar: DFS pelas portas](#explorar-o-andar-dfs-pelas-portas)
10. [Kits médicos e cura](#kits-médicos-e-cura)
11. [Elevador de saída](#elevador-de-saída)
12. [Combate](#combate-sempre-primeiro)
13. [Destravar](#destravar)
14. [Estados](#estados)
15. [Como as teclas chegam ao jogo](#como-as-teclas-chegam-ao-jogo)
16. [O que aparece na tela](#o-que-aparece-na-tela)
17. [Gravação e log](#gravação-e-log)
18. [Referência das funções](#referência-das-funções-botpy)
19. [Testes e resultados](#testes-e-resultados)
20. [Travamentos: causas e correções](#travamentos-causas-e-correções)
21. [Limitações e próximos passos](#limitações-e-próximos-passos)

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
| O personagem | `tile`, `target` (tile de destino no meio do passo), `facing`, `hp`, `medkits` (kits guardados), `busy`, `dead` | o jogador sabe onde está, para onde olha e vê a vida e os kits no HUD |

O bot **nunca** lê `game.horde` (os zumbis de verdade) nem `game.medkits` (os kits no chão). As portas do mapa servem para o caminho, para limitar a sala e para **confirmar** uma porta que a visão computacional achou: a porta só vira aresta do grafo se o tile visto é porta no mapa (filtra falso positivo). Se a busca acabar sem achar a saída, o bot passa a usar também as portas que apareceram na tela e a visão não marcou (reserva).

## Prioridades de cada quadro

`Game.frame` chama `RoomBot.update(game, dt)` antes da lógica do jogo. O bot devolve as teclas daquele quadro, escolhendo a **primeira** coisa a fazer nesta ordem:

```mermaid
flowchart TD
    A[update] --> B{andar novo?}
    B -- sim --> R[reset]
    B -- não --> C
    R --> C{phase == play<br/>e vivo?}
    C -- não --> W[esperando]
    C -- sim --> D[junta análise nova<br/>covered ∪= cv_seen]
    D --> E{ocupado?}
    E -- sim --> N[nenhuma tecla]
    E -- não --> F{zumbi visto a ≤ 2?<br/>indo ao elevador: ≤ 1}
    F -- sim --> G[combate]
    F -- não --> H{vida ≤ 4, kit guardado,<br/>nenhum zumbi a ≤ 5?}
    H -- sim --> HE[H: usa o kit]
    H -- não --> I{elevador de saída<br/>visto e com caminho?}
    I -- sim --> IE[vai até a frente<br/>e aperta Espaço]
    I -- não --> J{nó atual lido?}
    J -- não --> JE[anda até ver os alvos]
    J -- sim --> K{kit confirmado<br/>no nó?}
    K -- sim --> KE[vai até o kit<br/>e aperta Espaço]
    K -- não --> L[DFS: porta nova,<br/>voltar ou fim]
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

O nó entra em `read_tiles` (os nós já visitados), `rooms_read` sobe 1 e o bot mostra uma vez por nó (evento `sala_lida`):

> Sala lida — P portas · E elevador · K kits · Z zumbis à vista

`summary()` conta o que a visão computacional achou:
- **portas** e **elevadores**: tiles achados a até 2 tiles da região (eles ficam nas paredes), agrupados em vizinhos (`tile_groups`), porque cada um ocupa 2 tiles;
- **kits**: kits confirmados (ver [Kits](#kits-médicos-e-cura)) dentro da região;
- **zumbis**: zumbis da última análise dentro da região.

O nó é identificado pelo menor tile da região (`min(region)`), então a mensagem não se repete. Daí o bot pega os kits do nó e segue para a busca em profundidade.

## Explorar o andar: DFS pelas portas

### O andar é um grafo

```
   ┌─────────┐   p1   ┌────────────────┐   p2   ┌───────┐
   │ sala A  ├───D────┤ corredor 1     ├───D────┤ sala B│
   │ (início)│        └──────┬─────────┘        └───────┘
   └─────────┘               D p3
                        ┌────┴────┐   p4   ┌──────────────┐
                        │ sala C  ├───D────┤ sala D (saída)│
                        └─────────┘        └──────────────┘
```

- **Nó**: uma região de `room_region`, ou seja, chão ligado sem passar por porta. Pode ser uma sala, um corredor, ou uma sala e um corredor juntos quando o corredor entra por uma abertura sem porta. Os corredores também são lidos inteiros, para o bot ver todas as portas que dão neles.
- **Aresta**: uma porta (2 tiles na linha da parede). O bot só conhece as portas que a visão computacional marcou (`found["porta"]`) e que o mapa confirma (`dungeon.door_at`).
- **Visitado**: o nó já foi lido inteiro, ou seja, os tiles dele estão em `read_tiles`.

### O algoritmo

É uma busca em profundidade (DFS) com uma **pilha** das portas atravessadas:

```
ao terminar de ler o nó atual (e pegar os kits dele):
    portas = portas da visão, coladas no nó, ainda não resolvidas
    se há alguma:
        escolhe a de caminho mais curto e atravessa      → empilha a porta
    senão, se a pilha não está vazia:
        desempilha a porta do topo e volta por ela       (backtracking)
    senão:
        procura porta não resolvida colada em qualquer nó já lido
        se não há: liga a reserva (portas da tela que a visão não marcou)
        se nem assim: nova rodada (até 3), esquecendo o que foi dado como perdido
        depois das rodadas: andar_explorado (para)
```

Uma porta fica **resolvida** (`tried`, guardada pelo menor tile dela) quando:
- foi atravessada;
- o outro lado já é um nó visitado. Isso é uma aresta para trás, e a DFS não entra de novo. Isso é visto antes de escolher a porta, se o tile depois dela já foi lido, ou logo depois de abrir, quando o outro lado aparece.

Uma porta sem caminho, que não abre depois de `BOT_DOOR_TRIES` Espaços ou em que o bot travou fica **de lado** por `BOT_DOOR_COOLDOWN` (8 s) e pode ser tentada de novo depois.

### Atravessar uma porta

`door_crossings(dungeon, região, tile_da_porta)` dá os jeitos de atravessar: **A**, o tile da região colado na porta (4 direções), e a direção de A para a porta. O lado de lá é `beyond_door(dungeon, A, direção)`, o primeiro tile depois da porta. Ele pula portas coladas: duas salas com as paredes encostadas podem ter duas portas seguidas.

```
  sala lida      porta    outro nó
  . . . A   →    D D   →   B . . .
```

1. **Ir até A**: caminho pelo BFS de sempre (`_go`).
2. **Em A, parado**: se a porta à frente está **fechada**, vira para ela (parado, apertar a direção só vira) e aperta **Espaço**, que abre. Uma porta **aberta** nunca recebe Espaço, porque isso a fecharia.
3. Com a porta aberta, se o lado de lá já é um nó visitado, a porta fica resolvida e o bot não atravessa.
4. **Passar reto**: segura a tecla da direção. A tecla segurada emenda os passos. Se houver outra porta fechada logo depois, o bot para, vira e abre essa também.
5. **Chegou**: o personagem está no nó do outro lado (a região de `beyond_door`), fora de qualquer porta. Se saiu da região de A por outro caminho, porque foi a um elevador, a travessia é `interrompida` e a porta continua por resolver. A porta vai para `tried` e para a **pilha** (evento `atravessou`), e o bot começa a ler o nó novo.

### Voltar (backtracking)

Sem porta nova no nó, o bot desempilha a porta do topo (evento `voltando`) e anda até o A dela pelo BFS, passando pela porta que já está aberta. Se ela (ou outra no caminho) se fechou, o bot a **reabre**: vira e aperta Espaço. Ao pisar em qualquer tile da região de onde veio, a volta termina (evento `voltou`) e a DFS continua dali: o nó já está lido, então ele vai direto para a próxima porta dele.

Sem caminho para voltar, a porta **continua na pilha** e o bot tenta de novo depois de `BOT_STUCK_FORGET` (3 s), o tempo de vencerem os tiles evitados. Só depois de `BOT_BACK_TRIES` (3) vezes ela é largada.

O HUD mostra `voltando (n)`, com `n` = profundidade da pilha.

### Fim sem saída

Com a pilha vazia e sem porta pendente em nenhum nó lido, o bot liga a **reserva** uma vez (evento `reserva`): as portas que apareceram na tela e a visão não marcou passam a valer.

Todo andar tem saída, então chegar aqui quer dizer que algo foi dado como perdido cedo demais. O bot faz até `BOT_RETRY_ROUNDS` (3) **novas rodadas** (evento `nova_rodada`): esquece as portas resolvidas e de lado, os alvos inalcançáveis, os tiles evitados e as frentes de elevador descartadas, e procura de novo. Porta entre dois nós já lidos volta a ser resolvida na hora, sem custo. Depois das rodadas, o estado vira `andar_explorado` e aparece "Andar explorado — N salas, saída não achada".

## Kits médicos e cura

### Confirmar o kit

A visão computacional às vezes marca um kit onde não há (falso positivo, por um quadro). Por isso o bot conta, para cada tile que já foi marcado como kit e a cada análise:
- **visto**: a análise marcou o kit ali;
- **não visto**: o tile estava à vista (`cv_seen`), não estava embaixo do personagem, e a análise não marcou kit.

Um kit é **confirmado** (`kits_confirmed()`) com pelo menos `BOT_KIT_CONFIRM` (2) análises vendo e mais vezes visto que não visto.

### Pegar

Depois de ler o nó inteiro, o bot vai até cada kit confirmado dentro dele, **para em cima** e aperta **Espaço**. O `Game.action` pega o kit que está embaixo ou colado. No quadro seguinte, o bot confere se `player.medkits` subiu:
- subiu: kit **pego** (evento `kit`, `pego`);
- não subiu: tenta de novo. Depois de `BOT_PICKUP_TRIES` (2), **desiste** do kit;
- sem caminho até ele: desiste (`sem_caminho`).

### Curar

Com vida ≤ `BOT_HEAL_HP` (4), pelo menos um kit guardado, vida abaixo do máximo e **nenhum zumbi visto a até `ZOMBIE_CHASE_RADIUS` (5)**, o bot aperta **H** (evento `cura`). A cura leva ~0,7 s e um golpe no meio a cancela sem gastar o kit, por isso só com a área limpa. Com um zumbi por perto, o combate vem antes.

## Elevador de saída

A visão computacional marca os dois elevadores, o de chegada e o de saída, sem saber qual é qual. O bot separa os dois sozinho (`elevator_groups`):
- ao começar o andar, guarda o tile onde o personagem saiu do elevador (`start`). A parede logo acima, `start` e o tile à direita dele, é o elevador de **chegada**;
- os tiles de elevador da visão viram grupos. O grupo que encosta na chegada é ignorado; os outros são candidatos à **saída** (evento `elevador`, `visto`).

As **frentes** (`elevator_fronts`) são o chão descoberto e andável logo abaixo de cada tile do elevador. Quando há frente com caminho:
- ir até ela passa na frente de ler salas, pegar kits e da DFS (estado `elevador`);
- no caminho, o bot só luta com zumbi **colado** (`BOT_ELEVATOR_ENGAGE` = 1). Os que estão a 2 tiles ficam para trás;
- na frente, parado, vira **para cima** e aperta **Espaço**. Sem virar, um elevador falso ao lado de uma porta faria o Espaço mexer nela. A ordem do `Game.action` é: zumbi colado → ataca; senão, na frente da saída → entra. Entrando, a fase vira `exit`, o bot espera, e no andar novo começa do zero.

Tile de elevador que no mapa é porta é descartado: a visão às vezes confunde os dois.

Se o Espaço não fez entrar (a visão errou o tile em um), a frente conta uma tentativa. Com `BOT_EXIT_TRIES` (2), ela é descartada e o bot tenta outra. Elevador à vista mas sem caminho conhecido não atrapalha: o bot segue a DFS até o caminho aparecer.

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

O Espaço segue a ordem de `Game.action`: zumbi colado → ataca; senão, elevador de saída à frente → entra; senão, kit → pega; senão, porta à frente ou embaixo → abre/fecha; senão → ataca. Com o zumbi **colado**, o ataque vence, desde que o zumbi exista mesmo. Com o zumbi **a 2 tiles**, não:
- **porta** à frente ou embaixo do personagem: o Espaço abriria/fecharia a porta;
- **elevador** visto logo acima do personagem: o Espaço entraria no elevador.

Nesses casos o bot **não aperta nada** e espera o zumbi chegar perto.

Com um zumbi falso colado, o Espaço também cairia na porta. Por isso:
- **o personagem não é zumbi.** A visão às vezes marca o próprio personagem. Cada análise leva junto os tiles em que ele estava na captura (`Game.cv_me`: o tile, o destino do passo e o tile onde está desenhado), e o bot os tira dos zumbis;
- **porta à frente ou embaixo**: só ataca se a análise anterior também viu um zumbi ali (a até 1 tile). Custa no máximo uma análise de espera;
- se mesmo assim o Espaço mexeu na porta, não havia zumbi: ele é ignorado por `BOT_IGNORE_TIME` (evento `zumbi_falso`).

### Zumbi que não chega

Zumbi a 2 tiles que não se aproxima (preso atrás de um móvel, por exemplo) levaria golpes para sempre. Depois de `BOT_MAX_FAR_ATTACKS` (3) golpes seguidos nele, o bot o **ignora** por `BOT_IGNORE_TIME` (3 s) (evento `ignora_zumbi`) e volta a explorar. A contagem zera quando não há ameaça.

## Destravar

Cada situação que pode prender o bot tem uma saída:

| Situação | Como percebe | O que faz | Evento |
|---|---|---|---|
| Algo invisível no caminho (zumbi que a visão não viu, colisão) | `BOT_STUCK_TIME` (1,5 s) no mesmo tile, com caminho | o próximo tile do caminho fica proibido (`stuck`) por `BOT_STUCK_FORGET` (3 s) e o caminho é refeito | `travado` |
| Chegou ao objetivo mas o alvo não é lido | `at_goal`, parado no tile de onde planejou, por `BOT_STUCK_TIME` | os alvos a até `BOT_GOAL_REACH + 1` dali (ou todos, se nenhum) viram inalcançáveis | `inalcancavel` |
| Nenhum caminho até os alvos | `find_path` devolve `None` mesmo sem desviar de zumbis | todos os alvos atuais viram inalcançáveis | `inalcancavel` |
| Porta sem caminho, que não abre ou parado no meio da travessia | `find_path` sem caminho; `BOT_DOOR_TRIES` Espaços; `2 × BOT_STUCK_TIME` parado | a porta fica de lado por `BOT_DOOR_COOLDOWN` (8 s) | `porta` (`sem_caminho`, `nao_abriu`, `travado`) |
| Porta que se fechou no caminho | só há caminho passando por uma porta fechada | vira para ela e abre; se não abre em `BOT_DOOR_TRIES`, evita o tile por `BOT_STUCK_FORGET` | `porta` (`reabrindo`) |
| Volta sem caminho | `find_path` sem caminho até a porta do topo | fica na pilha; tenta de novo em `BOT_STUCK_FORGET`, até `BOT_BACK_TRIES` vezes | `voltando` (`sem_caminho`) |
| Nada mais a explorar e sem saída | pilha vazia, sem porta, reserva já ligada | até `BOT_RETRY_ROUNDS` novas rodadas | `nova_rodada` |
| Kit que não vem | `player.medkits` não subiu depois do Espaço | depois de `BOT_PICKUP_TRIES`, desiste do kit | `kit` (`desistiu`) |
| Frente do elevador que não funciona | a fase não virou `exit` depois do Espaço | depois de `BOT_EXIT_TRIES`, descarta a frente | `elevador` (`frente_ruim`) |

Inalcançáveis **saem dos alvos**, então não seguram o fim da sala. O resumo `sala_lida` informa quantos foram.

O relógio do "parado" (`base`, `base_since`) recomeça a cada tile novo e é zerado no combate e enquanto o personagem está ocupado (golpe, kit), para que esse tempo não conte como travado. Antes disso, o bot desistia da sala logo depois de lutar.

## Estados

```mermaid
stateDiagram-v2
    [*] --> esperando
    esperando --> explorando: phase play e vivo
    explorando --> coletando: nó lido, kit confirmado
    explorando --> porta: nó lido, porta nova
    coletando --> porta: kits pegos
    porta --> explorando: atravessou (nó novo)
    explorando --> voltando: nó lido, sem porta nova
    voltando --> porta: voltou, porta nova
    voltando --> voltando: voltou, nó sem porta nova
    voltando --> andar_explorado: pilha vazia, sem porta
    explorando --> elevador: saída vista
    porta --> elevador: saída vista
    voltando --> elevador: saída vista
    elevador --> esperando: entrou (andar novo)
```

`combate` e `usando kit` podem interromper qualquer estado e, ao acabarem, o bot volta ao que estava fazendo: a travessia e a volta em curso ficam guardadas.

| Estado | HUD | O bot |
|---|---|---|
| `esperando` | `BOT: esperando` | não aperta nada (chegada, saída, morte) |
| `combate` | `BOT: combate` | vira e ataca |
| `curando` | `BOT: usando kit` | aperta H |
| `elevador` | `BOT: indo ao elevador` | anda até a frente da saída e aperta Espaço |
| `explorando` | `BOT: explorando lidos/total · salas n` | anda até ver os alvos do nó |
| `coletando` | `BOT: pegando kit` | anda até o kit e aperta Espaço |
| `porta` | `BOT: abrindo porta` | vai até A, abre e atravessa |
| `voltando` | `BOT: voltando (n)` | volta pela porta do topo da pilha |
| `andar_explorado` | `BOT: andar explorado` | parado; só luta |

`lidos/total` vem de `progress()`: `|região ∩ covered|` / `|região ∪ alvos|`. O total inclui a fronteira, então cresce enquanto a sala aparece. `salas n` é `rooms_read`, os nós lidos no andar.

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
- O bot nunca aperta Shift (não corre). H só com a vida baixa (ver [Curar](#curar)).

## O que aparece na tela

Desenhado por `Game.draw_bot` **depois** da análise da visão computacional, então nunca entra nela:
- contorno branco discreto (`BOT_TODO_COLOR`) nos tiles da região **ainda não lidos**;
- pontos ciano (`BOT_PATH_COLOR`) no caminho e um quadrado no objetivo;
- um X ciano discreto nas portas já resolvidas pela DFS;
- contorno ciano forte na porta da travessia ou da volta em curso;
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
| `decisao` | o objetivo do caminho mudou | `tile`, `estado`, `alvo`, `faltam` (alvos), `sala` (tamanho da região) |
| `ataque` | Espaço em combate | `tile`, `direcao`, `zumbi`, `dano_esperado`, `vida` |
| `ignora_zumbi` | zumbi a 2 que não chega | `zumbi` |
| `zumbi_falso` | o Espaço do golpe mexeu numa porta | `zumbi`, `porta`, `aberta` |
| `travado` | parado com caminho | `tile`, `evita` |
| `inalcancavel` | desistiu de alvos | `tiles` |
| `sala_lida` | nó lido | `tiles`, `inalcancaveis`, `salas_lidas`, `portas`, `elevadores`, `kits`, `zumbis` |
| `porta` | DFS escolheu, abriu ou largou uma porta | `resultado` (`escolhida`, `abrindo`, `reabrindo`, `ja_visitada`, `sem_caminho`, `nao_abriu`, `travado`, `interrompida`), `porta` (menor tile), `lado`, `direcao` |
| `atravessou` | chegou do outro lado | `porta`, `tile`, `pilha` (profundidade) |
| `voltando` | desempilhou uma porta para voltar | `tile`, `porta`, `pilha` (ou `resultado: sem_caminho` e `vez`) |
| `voltou` | chegou ao nó de onde veio | `tile`, `pilha` |
| `reserva` | pilha vazia sem porta: passa a usar as portas que a visão não marcou | `tile` |
| `nova_rodada` | esquece o que deu como perdido e tenta de novo | `n`, `tile` |
| `andar_explorado` | nada mais a explorar e sem saída | `salas_lidas`, `portas` |
| `kit` | resultado de pegar um kit | `resultado` (`pego`, `desistiu`, `sem_caminho`), `tile` ou `tiles` |
| `cura` | apertou H | `tile`, `vida`, `kits` |
| `elevador` | saída vista ou tentada | `resultado` (`visto`, `tentativa`, `frente_ruim`), `tiles` ou `tile` |

Exemplo (encurtado):

```json
{"t": 0.0, "quadro": 0, "evento": "gravacao", "seed": "42", "video": "2026-12-05_14-32-10_seed42.mp4"}
{"t": 2.1, "quadro": 63, "evento": "analise", "n": 1, "tile": [3, 4], "vida": 10, "zumbis": [[6, 5]], "porta": 2, "elevador": 2, "kit": 0, "lidos": 41}
{"t": 2.1, "quadro": 63, "evento": "decisao", "tile": [3, 4], "alvo": [5, 7], "faltam": 18, "sala": 54}
{"t": 3.4, "quadro": 102, "evento": "ataque", "tile": [4, 5], "direcao": "right", "zumbi": [5, 5], "dano_esperado": 11, "vida": 10}
{"t": 8.6, "quadro": 258, "evento": "sala_lida", "tiles": 180, "inalcancaveis": 0, "salas_lidas": 1, "portas": 3, "elevadores": 1, "kits": 1, "zumbis": 1}
{"t": 11.3, "quadro": 339, "evento": "kit", "resultado": "pego", "tile": [12, 15]}
{"t": 11.3, "quadro": 339, "evento": "porta", "resultado": "escolhida", "porta": [13, 9], "lado": [12, 10], "direcao": "right"}
{"t": 12.5, "quadro": 375, "evento": "porta", "resultado": "abrindo", "porta": [13, 9], "tile": [12, 10]}
{"t": 12.7, "quadro": 381, "evento": "atravessou", "porta": [13, 9], "tile": [14, 10], "pilha": 1}
{"t": 49.6, "quadro": 1488, "evento": "elevador", "resultado": "visto", "tiles": [[62, 49], [63, 49]]}
{"t": 50.3, "quadro": 1509, "evento": "elevador", "resultado": "tentativa", "tile": [63, 50]}
```

Para depurar: ache no log o evento suspeito (um `travado`, um `inalcancavel`), pegue o `quadro` e abra o vídeo nesse ponto.

```powershell
Get-Content gravacoes\*.jsonl | Select-String '"evento": "(travado|inalcancavel|sala_lida|porta|voltando|elevador)"'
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
| `closed_door(dungeon, tile)` | → `bool` | o tile é de uma porta fechada |
| `find_path(dungeon, explored, start, is_goal, blocked, limit, doors)` | → `list` / `[]` / `None` | BFS 8 direções sem cortar quina; com `doors`, passa reto por portas fechadas |
| `attack_direction(player, zombie, facing)` | → `(direção, dano)` | golpe de maior dano; empate fica na direção atual |
| `sees(dungeon, a, b)` | → `bool` | linha de visão (regra do `fov`) |
| `view_goal(dungeon, targets, reach)` | → função `goal(tile)` | perto de um alvo **e** vendo-o |
| `ring(tiles, radius)` | → `set` | tiles e tudo a até `radius` (Chebyshev) |
| `tile_groups(tiles)` | → `list` de `frozenset` | grupos de tiles vizinhos (8 direções): uma porta, um elevador |
| `door_crossings(dungeon, region, door_tile)` | → `[(A, direção)]` | de que tile da região atravessar a porta, e em que direção |
| `beyond_door(dungeon, a, step)` | → tile | primeiro tile depois da(s) porta(s) |
| `elevator_groups(tiles, arrival_wall)` | → `(chegada, saídas)` | separa o elevador de chegada dos de saída |
| `elevator_fronts(group, dungeon, explored)` | → `set` | chão andável logo abaixo do elevador |
| `RoomBot(log)` | | o bot; `log` recebe os eventos (no jogo, `recorder.log`) |
| `RoomBot.update(game, dt)` | → `BotInput` | o laço de cada quadro |
| `RoomBot.reset(reason)` | | zera o estado |
| `RoomBot.summary()` | → `dict` | portas, elevadores, kits e zumbis da sala |
| `RoomBot.progress()` | → `(lidos, total)` | para o HUD |
| `RoomBot.label()` | → `str` | texto do estado no HUD |
| `RoomBot.kits_confirmed()` | → `set` | kits vistos em análises suficientes |
| `RoomBot._go(game, here, goal, key, new, doors)` | → `BotInput` / `None` (chegou) / `NOPATH` | anda até um objetivo; usado por ler, kits, portas, volta e elevador |
| `RoomBot._dfs`, `_choose_door`, `_cross`, `_go_back` | → `BotInput` | busca em profundidade: escolher, atravessar e voltar |

Estado interno do `RoomBot` (útil ao depurar):

| Campo | O que guarda |
|---|---|
| `state` | `esperando`, `combate`, `curando`, `elevador`, `explorando`, `coletando`, `porta`, `voltando`, `andar_explorado` |
| `start`, `arrival_wall` | onde o personagem saiu do elevador; a parede do elevador de chegada |
| `covered` | tiles já lidos pela visão computacional |
| `cv_count` | última análise já contada |
| `zombies`, `zombies_before` | zumbis da última análise e da anterior |
| `found` | portas, elevadores e kits acumulados |
| `region`, `targets` | sala atual e alvos que faltam |
| `path`, `goal` | caminho e objetivo |
| `_go_key`, `_planned_from` | para onde o caminho leva (`ler`, `kit`, `elevador`, `("porta", p)`, `("volta", p)`); de onde foi calculado |
| `unreachable` | alvos abandonados |
| `stuck` | tile → até quando evitar |
| `base`, `base_since` | tile atual e desde quando está nele |
| `attacks`, `ignore` | golpes em zumbi longe; zumbi → até quando ignorar |
| `done_regions`, `rooms_read` | nós já anunciados como lidos; quantos |
| `read_tiles` | união dos nós lidos (nó visitado) |
| `stack` | pilha da DFS: uma porta por travessia (`A`, `dir`, `key`, `parent`) |
| `tried`, `door_cool` | portas resolvidas; portas de lado até um instante |
| `crossing`, `back` | travessia em curso; volta em curso |
| `door_hit`, `presses` | golpe junto de uma porta, a conferir; Espaços por porta reaberta |
| `back_wait`, `rounds` | até quando esperar para voltar de novo; novas rodadas feitas |
| `map_doors` | reserva ligada (portas da tela que a visão não marcou) |
| `kit_seen`, `kits_done`, `kit_tries` | contagem visto/não visto por kit; kits pegos ou largados; tentativas |
| `exit_seen`, `exit_bad`, `exit_tries`, `exit_target` | saídas já vistas; frentes descartadas; tentativas; indo ao elevador |

## Testes e resultados

`tests/test_bot.py` e `tests/test_recorder.py` (detalhes em [testes.md](testes.md)):
- região, fronteira, caminho (quina, móveis, zumbis, porta fechada, linha de visão) e direção do golpe, em mapas pequenos desenhados com texto;
- o bot com uma visão computacional falsa: vira e ataca; zumbi a 3 não impede explorar; sala vista inteira dá `sala_lida`; espera fora do jogo;
- o grafo (travessia das portas, elevadores) e a DFS com uma visão computacional falsa: abre e atravessa, não atravessa para nó visitado, volta pela pilha, termina sem saída; kits confirmados, elevador com prioridade, cura;
- no jogo de verdade (seed 42, sem janela, análise síncrona com `cv_sync`): lê a sala inicial inteira antes de sair, atravessa portas e entra no elevador de saída em até 120 s de jogo, sem morrer.

`tools/bot_eval.py` em 18 seeds (0 a 5, 7, 9 a 17, 42 e "hospital"):

| seed | tempo de jogo | salas visitadas | kits pegos | golpes |
|---|---|---|---|---|
| 0 | 107 s | 7/8 | 3 | 0 |
| 1 | 110 s | 9/12 | 2 | 0 |
| 2 | 96 s | 8/11 | 2 | 0 |
| 3 | 58 s | 7/12 | 2 | 0 |
| 4 | 50 s | 5/9 | 1 | 0 |
| 5 | 141 s | 12/12 | 4 | 0 |
| 7 | 113 s | 10/11 | 3 | 0 |
| 9 | 78 s | 7/10 | 2 | 0 |
| 10 | 68 s | 8/13 | 3 | 0 |
| 11 | 150 s | 11/12 | 3 | 0 |
| 12 | 48 s | 6/13 | 3 | 0 |
| 13 | 74 s | 8/9 | 1 | 1 |
| 14 | 75 s | 8/11 | 0 | 0 |
| 15 | 62 s | 7/12 | 1 | 0 |
| 16 | 212 s | 10/13 | 3 | 0 |
| 17 | 89 s | 8/9 | 4 | 0 |
| 42 | 39 s | 4/9 | 1 | 0 |
| hospital | 109 s | 9/12 | 2 | 0 |

Todas pegaram o elevador de saída, em 39 a 212 s de jogo, com um golpe levado no total (seed 13). Em 3 andares seguidos (`--andares 3`), as seeds 21 e "hospital" chegaram ao andar 4 em 221 s e 260 s de jogo, sem levar golpe (a "hospital" juntou 10 kits no caminho). Antes do filtro de kits, a seed 42 levava 50 s, porque o bot perdia tempo indo atrás de kits falsos.

## Travamentos: causas e correções

`tools/bot_stuck.py` roda um andar por seed e, **a cada 10 s de jogo**, compara o tile do personagem com o da amostra anterior. Igual = parado. Com 30 s parado, a seed conta como **travada**. A ferramenta usa 60 quadros/s e entrega cada análise 3 quadros depois da captura. O `bot_eval.py` a entrega no mesmo quadro, e por isso não tinha mostrado o problema.

### O que acontecia

Os 3 travamentos conhecidos (uma gravação do jogo e 2 de 10 seeds sorteadas) têm a mesma sequência:

1. O personagem atravessa uma porta, e a visão marca **ele mesmo** como zumbi no tile da porta.
2. O resultado chega alguns quadros depois, com ele já do outro lado. O bot vê um "zumbi" colado atrás, vira e aperta Espaço.
3. Não há zumbi, então o Espaço cai na regra seguinte de `Game.action` e **fecha a porta**.
4. Na hora de voltar, a porta fechada conta como "sem caminho". O bot descartava a pilha inteira, uma porta por quadro.
5. Sem pilha e sem porta alcançável, o estado virava `andar_explorado`, que não tinha volta.

| seed | porta fechada | ficou parado em | nós lidos |
|---|---|---|---|
| 945705 (gravação) | (22, 25) aos 12 s | (40, 13), dos 49 s até o bot ser desligado aos 65 s | 5 |
| 753909 | (26, 18) aos 23 s | (31, 18), dos 35 s em diante | 5 |
| 902823 | (71, 52) aos 209 s, depois de abrir e fechar 3 vezes em 3 quadros | (72, 52), dos 209 s em diante | 11 |

A 945705 não travou de novo na ferramenta, com atrasos de 1 a 8 quadros: depende do instante exato de cada análise. A causa dela vem do log da gravação.

### O que mudou

| Passo | Correção |
|---|---|
| 1 e 2 | os tiles do próprio personagem na captura (`Game.cv_me`) saem dos zumbis |
| 3 | junto de uma porta, só ataca zumbi visto em 2 análises; se o Espaço mexeu na porta, ignora o zumbi |
| 4 | porta fechada no caminho é reaberta; a volta sem caminho fica na pilha |
| 5 | até 3 novas rodadas antes de `andar_explorado` |

Também apareceram elevadores falsos em cima ou ao lado de portas, em que o Espaço abria e fechava a porta: tile de porta não conta mais como elevador, e o bot vira para cima antes de tentar entrar.

Na seed 416503 apareceu outro erro, que não travava mas escondia a saída: o bot abria uma porta, largava a travessia para ir a um elevador falso e, ao chegar lá, contava a porta como **atravessada**. Agora a travessia só vale se ele está no nó do outro lado da porta; senão é `interrompida` e a porta continua por resolver.

### Antes e depois

| seed | antes | depois |
|---|---|---|
| 902823 | **travou** aos 209 s | elevador, 151 s |
| 76441 | elevador, 96 s | elevador, 83 s |
| 34644 | elevador, 132 s | elevador, 98 s |
| 308160 | elevador, 110 s | elevador, 118 s |
| 19347 | elevador, 76 s | elevador, 66 s |
| 497777 | elevador, 109 s | elevador, 108 s |
| 561917 | elevador, 122 s | elevador, 128 s |
| 753909 | **travou** aos 35 s | elevador, 129 s |
| 416503 | elevador, 167 s | elevador, 155 s |
| 925325 | elevador, 78 s | elevador, 76 s |

Em 10 seeds sorteadas depois das correções (446293, 876914, 442275, 785206, 693845, 433882, 904060, 763062, 478314, 679175), todas pegaram o elevador, em 46 a 137 s, sem nenhuma parada. Nessas 20 rodadas nenhuma porta foi fechada por engano. Para testar a reabertura, cada porta foi fechada de propósito logo depois da travessia nas seeds 902823, 753909 e 416503: o bot reabriu 12 portas no total e terminou as três.

### Ainda possível

Dois pontos do combate não têm limite de tempo. Nenhum causou travamento nos testes, então ficaram como estão:
- zumbi falso **colado**, longe de portas, marcado em todas as análises: o bot bateria nele sem parar;
- zumbi a 2 tiles que não chega, com uma porta ou um elevador por perto: o bot espera.

## Limitações e próximos passos

- **Depende da visão computacional.** Zumbi que o detector não vê não é atacado (pode travar o caminho, e aí entra o `travado`); kit escurecido pela névoa às vezes não aparece no resumo.
- **Não corre** (Shift) e só cura com a área limpa.
- **Lê tudo antes de sair.** Cada nó é lido inteiro antes da próxima porta, mesmo os corredores; é o que garante achar todas as portas, mas custa tempo. Uma melhoria possível: preferir portas na direção ainda não explorada do andar.
- **DFS, não o caminho mais curto.** Ao voltar, o bot refaz o caminho pela pilha. Com o grafo inteiro conhecido, uma busca em largura entre nós poderia encurtar as voltas.
- **Elevador só pela visão.** Se a visão não marca o elevador de saída (névoa, ângulo), o bot passa por ele e continua a DFS; ele só entra quando a visão o vê.
- **Porta como limite.** Uma porta aberta continua sendo limite da sala (a região não atravessa `door_at`), o que é o desejado.
