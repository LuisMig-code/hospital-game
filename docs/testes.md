# Testes

Os testes usam `unittest` (biblioteca padrão) e rodam sem abrir janela (e sem som: `test_controls.py` usa `SDL_AUDIODRIVER=dummy`). `test_tileset.py` usa `SDL_VIDEODRIVER=dummy`.

```bash
venv\Scripts\python.exe -m unittest discover tests        # todos
venv\Scripts\python.exe -m unittest discover tests -v     # com nome de cada teste
venv\Scripts\python.exe -m unittest tests.test_fov        # um arquivo
```

## O que cada arquivo cobre

### `tests/test_dungeon.py`
- A mesma seed gera o mesmo grid (número e texto); seeds diferentes geram grids diferentes.
- `normalize_seed`: `"123"` vira 123 e textos são estáveis.
- Em 200 seeds (com todas as portas abertas): mais de 3 salas, **todo o chão sem móvel é alcançável** a partir do spawn (flood fill) e a borda é sempre parede.
- Em 200 seeds: **não existe passagem de 1 tile de largura** no layout (todo tile de chão faz parte de algum bloco 2×2 de chão, sem contar os móveis).
- O spawn é a frente do elevador de chegada, na sala mais perto (pelo caminho) do canto de cima à esquerda que tem lugar para ele.

### `tests/test_doors.py`
- Todas as seeds têm portas, e há portas nos 4 lados no conjunto das seeds.
- Toda porta tem 2 tiles contíguos de chão na linha da parede, parede nas pontas, sala de um lado e corredor do outro.
- Portas começam fechadas e a posição é determinística.
- Fechada não é andável e esconde o corredor atrás; aberta deixa passar e ver.
- `try_toggle`: abre, fecha, recusa fechar com o personagem em cima ou indo para a porta, e não faz nada longe de portas.

### `tests/test_player.py`
- Soltando a tecla no meio de um passo, o personagem termina **exatamente no centro de um tile** e nunca entra em parede.
- A velocidade é 150 × 1,3 px/s.
- Correndo, percorre 2x a distância de andando.
- Estamina: gasta 25/s correndo, zera e deixa o personagem cansado (não corre até recuperar 20), recupera 10/s andando e 20/s parado, e não passa de 100.

- Diagonal: W+A/W+D/S+A/S+D andam na diagonal e terminam no centro do tile, com sprite horizontal; mesma velocidade em px/s; desliza na parede; não corta quina (parede no tile reto ou no diagonal); zumbi no destino bloqueia, nos retos não; teclas opostas se anulam; regra de virar; numa dungeon real nunca entra em parede nem corta quina.
- Virar antes de andar: toque rápido em outra direção só vira; segurando, anda após `TURN_DELAY`; na mesma direção anda na hora; trocando de direção andando, segue sem pausa.
- Ataque: o golpe acerta **uma vez**, no quadro 5, no tile à frente; durante o ataque não anda nem vira; pedido no meio de um passo começa ao chegar no tile; pedidos durante o ataque não empilham.

- Parado: continua virado para a direção em que andava (`idle_<direção>`; de frente, `idle`).
- Golpe de zumbi (`take_hit`): tira 2; empurra 1 tile para o lado oposto (reto e diagonal) e termina no centro do tile; parede atrás ou zumbi atrás → sem empurrão e dano curto; diagonal bloqueada desliza pelo eixo livre; no meio de um passo parte do tile desenhado; cancela o ataque e trava os controles durante o dano; invulnerável durante o dano e por 1 s depois; vida 0 → morto, caído no quadro 4, sem controle.
- Kit médico: pegar trava os controles durante a animação e só funciona parado; H cura 2 no quadro do brilho e gasta 1 kit; não passa de 10; sem kit ou vida cheia não faz nada; pedido no meio de um passo começa ao chegar; golpe antes da cura cancela sem gastar; golpe cancela a animação de pegar; usando o kit não ataca.
- Sprite de dano: 6 quadros com empurrão e 4 sem, nas 4 direções, de pé na altura do personagem.

### `tests/test_combat.py`
- Área do golpe nas 4 direções: impacto 11, 7 tiles com 6 (os 8 vizinhos do impacto menos o personagem), 11 com 4 (o anel de 16 sem a fileira a 3 tiles à frente), nada além de 2 tiles à frente.
- Dano por distância: no impacto morre, colado fica com 4, a 2 fica com 6; 6 + 4 mata.
- Não levam dano: enterrado, fora da visão, morrendo.
- Morrendo: para de bloquear, afunda (quadros de 7 a 0), sai da horda e conta como abatido.
- Piscar e barra de vida ligam no golpe e somem depois; números de dano sobem e somem.
- Zumbi lançado: quem sobrevive voa 1 tile para longe do personagem (reto e diagonal), termina no centro do tile no tempo certo; quem morre não é lançado; parede ou zumbi atrás seguram; no meio de um passo parte do tile desenhado; morrendo durante o voo, para ali.
- Sprite de ataque: 9 quadros por direção, altura igual à do `idle`, `attack_left` é o espelho de `attack_right`, sem contorno magenta.

### `tests/test_controls.py`
- Espaço olhando para uma porta: abre/fecha e não ataca; sem porta por perto: ataca; dentro de uma porta aberta: não fecha nem ataca; com zumbi na porta: não fecha.
- Ordem do Espaço: kit embaixo → pega (some do chão, conta 1, animação de pegar); kit do lado (reto ou diagonal) → pega e o personagem vira para ele; kit a 2 tiles → não pega (ataca); com kit embaixo e do lado, pega o de baixo; zumbi colado (de lado ou na diagonal) → ataca e não pega; zumbi longe ou enterrado não impede pegar; sem kit nem porta → ataca; ocupado → nada; zumbi na porta → a porta não fecha e o Espaço ataca. H: "Sem kit médico", "Vida cheia", e cura +2 com o número verde.
- Tipos de zumbi: o golpe tira o dano do zumbi que bateu (e mostra "-N" com esse valor); o mundo desenha os 4 tipos sem quebrar.
- Game over: golpe de zumbi tira vida e acende a moldura vermelha; vida 0 → depois de `GAME_OVER_TIME` começa uma run nova (outra seed, andar 1, vida cheia, sem kits) no spawn.
- Elevadores: na chegada o personagem fica escondido e sem controle (nem anda nem ataca) e depois o elevador fecha; Espaço na frente da saída entra (e não ataca), Espaço durante a saída não faz nada, e a sequência (com o vídeo) leva ao andar 2 com outra seed mantendo vida e kits; o vídeo avança ~24 quadros por segundo em tela cheia e pode ser pulado; sem OpenCV, a troca usa a tela escura; com zumbi colado na frente da saída, ataca; longe da saída não entra; a luz da saída pulsa com o personagem perto; `new_run` volta ao andar 1.

### `tests/test_elevators.py`
- Em 100 seeds: os dois elevadores existem, ficam em 2 tiles de parede alta na parede de cima da sala, com a frente andável, sem móvel e longe de portas.
- O spawn é a frente da chegada; a saída fica noutra sala, alcançável, entre a metade mais longe (ou mais perto só se nenhuma longe tiver lugar) — e longe em mais de 90% das seeds; posição determinística.
- Animação: toca uma vez e para no último quadro, ao contrário começa do último, em loop dá a volta.
- Sprites: quantidade de quadros de cada animação, 68 px de largura, entre 2 e 3 tiles de altura.

### `tests/test_fov.py`
- A origem é sempre visível; nada fora do raio é visível.
- Em sala aberta, o círculo inteiro é visível.
- Uma parede esconde o que está atrás, mas ela mesma é visível; salas atrás de paredes ficam escondidas.
- A face de uma parede alta revela o tile de cima; uma porta na parede de cima também.
- Olhando rente a uma parede, a fileira inteira dela no alcance fica visível.
- Andando, `explored` só cresce e `visible` respeita o raio.

### `tests/test_lighting.py`
- `FogLayer`: começa toda preta; visível fica transparente; ao sair da visão fica escurecido (alpha compensado pela luz) e nunca volta a preto.
- `render` cobre a tela inteira, é transparente no centro de um tile visível, opaco no não descoberto e tem valores intermediários na fronteira (borda suave).
- Máscara de luz: centro claro, borda com a escuridão configurada, escurecendo do centro para fora.
- Sem emenda: dentro e fora do quadrado da máscara a escuridão é a mesma, mesmo com o personagem perto do canto da tela.
- Luz da borda + névoa compensada dão exatamente `FOG_EXPLORED_ALPHA` nos tiles descobertos.
- Tremulação: desligada fica sempre no nível 0; ligada varia de nível.

### `tests/test_items.py`
- Em 150 seeds: no máximo 1 kit por sala, em chão, longe do spawn, sem encostar em porta e fora dos tiles dos zumbis; ~40% das salas com kit; mesma seed → mesmos kits.
- Sprites: 6 quadros de pegar e 8 de usar nas 4 direções, de pé na altura do personagem; kit no chão com 8 quadros, 26 px de largura; ícone de 20 px.

### `tests/test_zombies.py`
- Em 60 seeds: cada sala com espaço tem de 3 a 5 zumbis, em tiles distintos de chão dentro da sala, todos enterrados e a mais de 2 tiles do spawn; a mesma seed gera os mesmos zumbis.
- Ficam enterrados enquanto não são vistos; ao entrar na visão, saem do chão e depois começam a andar; zumbis de outras salas continuam enterrados.
- Simulando 60 s com o personagem longe: nunca saem da sala, dois zumbis nunca ocupam o mesmo tile, nenhum entra no tile do personagem, e se movem (mais da metade sai do tile inicial).
- Também andam na diagonal, sempre para um tile vizinho, sem cortar quina, com sprite horizontal e a mesma velocidade em px/s.
- Sem pausa entre caminhadas: andam mais de 90% do tempo; parada mais longa só quando cercados (≤ 0,3 s).
- Zumbi enterrado não bloqueia o personagem; fora do chão, bloqueia. Não acorda com o personagem em cima.
- Perseguição: começa a `ZOMBIE_CHASE_RADIUS` tiles (5) e não a 6; chega colado e bate com preparo e intervalo certos; passa por porta aberta mas não por fechada; contorna parede; não bate através de quina; longe do personagem volta a vagar na sala em que está; personagem morto, zumbi enterrado ou morrendo não perseguem. Numa dungeon real, com o personagem parado perto: batem nele sem ninguém entrar no tile dele ou de outro zumbi.
- Sprite: quantidade de quadros por animação, tamanho 64×64, nenhum pixel magenta/roxo sobrando.
- Tipos novos (sprites): cada um com `idle`/`walk_*` de 8 quadros, `death`/`emerge` de 6 (`emerge` = `death` ao contrário) e os `idle_*`; altura em pé ≈ `ZOMBIE_HEIGHT`; cantos transparentes; o corpo não salta de lugar entre os quadros das caminhadas.
- Tipos (atributos): vida, dano e velocidades vêm do tipo (o `classic` usa as constantes `ZOMBIE_*`); a enfermeira morre com 7; o cadeirante é mais lento vagando, mais rápido perseguindo em linha reta e mais lento na diagonal; tipo novo levanta do chão e, morrendo, cai (quadros em ordem), o corpo some aos poucos e vira `dead` depois de `corpse_time`; parado, fica virado para o lado em que andou.
- Tipos (spawn, 150 seeds): os 4 aparecem; o mais comum é a enfermeira nas Enfermarias, o médico nos Centros cirúrgicos e o clássico nos Depósitos; tipos determinísticos e as posições não mudam com os pesos.

### `tests/test_map.py`
- Porta: abrir marca `opened`, fechar mantém; porta nunca tocada fica `opened=False`.
- Situação das salas: sala com zumbi vivo nascido nela (até enterrado) tem inimigos; sem zumbis, limpa; zumbi que saiu perseguindo ainda conta para a sala de origem; morto, não conta.
- Desenho: tile não descoberto mantém o quadro; chão de sala limpa na cor normal e de sala com inimigos em vermelho claro; corredor e parede nas cores deles; porta já aberta verde, nunca aberta carmesim, não descoberta não aparece; elevador de saída e kit só depois de vistos; resumo e legenda desenham; o mapa cabe na grade do quadro e o quadro na tela.
- Jogo: M não abre na chegada nem morto; abre e fecha jogando; aberto, o jogo fica pausado (zumbi, tempo e estamina parados) e volta ao fechar; ESC fecha o mapa sem sair (sem o mapa, sai); Espaço e H são ignorados; R fecha o mapa e começa uma run nova.

### `tests/test_zoom.py`
- Começa em 1x; limites 1x e 2x.
- A roda muda o alvo em `ZOOM_STEP` por clique, aceita frações (touchpad) e não passa dos limites; dez cliques dão exatamente 2.0.
- A transição é suave: começa a mudar no primeiro quadro, sem pular de uma vez, só cresce, sem passar do alvo e sem saltos grandes; termina exatamente no alvo.
- Evento `MOUSEWHEEL` muda o alvo; o desenho funciona em zooms fracionários, e a área visível é a tela abaixo da tarja do HUD ÷ zoom.
- Tarja do HUD: o topo (`HUD_BAR_H` px) fica preto fora dos textos e barras, e o mundo preenche tudo abaixo dela; a câmera centraliza o personagem na área do mundo.

### `tests/test_cv.py`
- Geometria: tiles que aparecem na imagem (inclusive pedaços e câmera negativa em mapa pequeno) e janela 48×80 com o tile embaixo, no meio.
- Atributos: formato, ordem dos tiles e valores finitos. O mesmo pedaço do mundo dá os mesmos atributos com a câmera em outro lugar.
- Sem modelo: o detector fica desligado e não marca nada em nenhuma classe.
- O modelo do repositório tem as 4 classes (zumbi, porta, elevador, kit), um limiar por classe e uma cor em `CV_COLORS` para cada.
- Em 4 andares que não foram usados no treino, **para cada classe**: revocação e precisão ≥ 0,8 (só tiles dentro da imagem).
- Um andar sem zumbis (com e sem névoa) fica sem vermelho, e pelo menos metade das portas à vista é achada.
- Tecla C: liga e desliga (sem modelo, só avisa); as marcas de cada (classe, tile) chegam ao máximo em `CV_FADE` e somem aos poucos, cada classe por conta própria; o HUD desenha a contagem por classe; desligar apaga as marcas. A análise roda em segundo plano e o resultado é recolhido no quadro seguinte.

Para treinar o detector de novo (por exemplo, depois de mudar sprites ou atributos):

```bash
venv\Scripts\python.exe tools/cv_dataset.py        # ~2 min, gera dataset/cv_tiles.npz
venv\Scripts\python.exe tools/cv_train.py          # ~2 min, grava models/zumbi_tiles.npz e mostra as métricas
```

### `tests/test_bot.py`
- Sala como o bot a conhece: para nas portas, inclui os móveis, usa só os tiles descobertos e tem fronteira enquanto a sala não apareceu inteira.
- Caminho: não corta quina, desvia de móveis, zumbis e porta fechada, e não passa por tile não descoberto. O objetivo precisa enxergar o alvo (parede no meio não vale).
- Golpe: todo tile a até 2 do personagem é alcançado pela direção escolhida, com o dano do `damage_map`.
- Grafo: `door_crossings` acha o tile de onde atravessar e a direção, dos 4 lados e dos dois lados da porta; `beyond_door` dá o tile depois da porta; `tile_groups` junta os 2 tiles de uma porta; `elevator_groups` separa o elevador de chegada do de saída; `elevator_fronts` só aceita chão andável.
- Com uma visão computacional falsa:
  - zumbi colado faz o bot virar e depois apertar Espaço, sem andar; zumbi a 3 tiles não impede de explorar;
  - sala toda vista conta como lida, com a mensagem; fora do jogo normal (chegada do elevador), nada;
  - DFS: com a porta fechada, vira, aperta Espaço e, aberta, passa reto sem Espaço; do outro lado, sem porta nova, desempilha e volta; porta para um nó já lido não é atravessada; voltando, anda até a porta de onde veio; tudo lido e sem saída dá `andar_explorado`;
  - kits: um kit visto numa análise só é ignorado; confirmado, o bot vai até ele, aperta Espaço em cima e confere pelo contador;
  - elevador de saída visto passa na frente de ler a sala; na frente dele, vira para cima e Espaço;
  - vida 3 com kit e sem zumbi: H; com zumbi a 3 tiles, não.
- Travamentos (um teste por causa, ver [bot.md](bot.md#travamentos-causas-e-correções)):
  - zumbi marcado no tile do próprio personagem não vira ataque; junto de uma porta, só ataca na segunda análise; se o Espaço mexeu na porta, o zumbi é ignorado;
  - porta fechada na volta é reaberta, e a volta sem caminho fica na pilha;
  - o caminho por porta fechada é reto; uma nova rodada solta as portas dadas como resolvidas; elevador marcado numa porta é ignorado;
  - travessia largada no meio para ir a um elevador não conta como porta atravessada.
- A regra dos 10 s de `tools/bot_stuck.py`: parado, em círculo e andando.
- No jogo de verdade (seed 42, sem janela, análise síncrona): B liga o bot e a C. Em até 120 s de jogo, ele lê a sala inicial inteira (todos os tiles de chão do retângulo) antes de sair dela, atravessa portas, lê pelo menos 2 nós e entra no elevador de saída, sem morrer. B desliga. Leva ~30 s.

### `tools/bot_eval.py` (medição, não é teste unitário)
Roda o bot sem janela em várias seeds e mostra, por seed, o andar alcançado, o tempo de jogo, as salas visitadas, kits, curas, golpes, mortes e o estado final. `--log` mostra os eventos do bot.

```bash
venv\Scripts\python.exe tools/bot_eval.py                      # seeds 0..5, 42 e hospital
venv\Scripts\python.exe tools/bot_eval.py 7 9 --tempo 300 --log
venv\Scripts\python.exe tools/bot_eval.py 42 --andares 3       # três elevadores seguidos
```

### `tools/bot_stuck.py` (procura travamentos, não é teste unitário)
Um andar por seed, a 60 quadros/s e com a análise chegando alguns quadros depois da captura, como no jogo. A cada 10 s de jogo, compara o tile do personagem com o da amostra anterior:
- `parado`: não saiu do tile; `em_circulo`: andou e estava no mesmo tile (pode ser coincidência, se ele só passou de novo por ali);
- 3 amostras iguais seguidas (30 s) = `TRAVOU`, e a seed termina.

```bash
venv\Scripts\python.exe tools/bot_stuck.py --n 10        # 10 seeds sorteadas (5 de cada vez)
venv\Scripts\python.exe tools/bot_stuck.py 945705 --log  # uma seed, com os eventos
venv\Scripts\python.exe tools/bot_stuck.py --salvas      # as que já travaram
```

Cada parada grava em `gravacoes/travamentos/` (fora do git) um `.json`, com o estado do bot, o estado real em volta e os eventos dos últimos 30 s, e um `.png` da tela. As seeds com parada ficam em `tools/bot_seeds_travadas.json`, com a causa escrita à mão depois do diagnóstico. `--atraso N` muda o atraso da análise (padrão 3 quadros).

### `tests/test_recorder.py`
- Grava 20 quadros e um evento: o `.jsonl` tem o evento inicial, o tempo certo e o nome sem espaço; o `.mp4` abre no OpenCV com o tamanho da superfície. O teste é pulado sem OpenCV.
- Desligado, não grava nada. F9 liga e desliga e mostra onde salvou.

### `tests/test_tileset.py`
- Piso: 32 blocos de 96×96, e todo piso citado nos temas existe.
- Paredes: 6 estilos × 6 peças recortadas, sem nenhum pixel do fundo magenta; peças escaladas para o grid (faixas 32×64, pilares e detalhes 64×64, parede baixa 64×32).
- Portas: 8 portas duplas recortadas por dentro do contorno, sem magenta; cada variante tem o tamanho certo para cada lado, fechada e aberta; todo tema usa uma variante que existe; porta de necrotério usa o cofre.
- `render_map` (com os detalhes de chão) é determinístico; sala de centro cirúrgico tem piso azul e corredor usa o tema do corredor.
- Sombra das paredes: o topo de um tile de chão encostado numa parede fica bem mais escuro que o meio.
- Abrir todas as portas muda o mapa, e fechar de novo volta exatamente à imagem original.

### `tests/test_furnish.py`
- Em 100 seeds: toda sala tem tema e piso do tema, a sala do spawn é a Recepção e todos os temas aparecem.
- Móveis só dentro da sala, só do tema dela, sem sobrepor, a mais de 2 tiles de portas e do spawn; `blocked` é exatamente a soma das pegadas.
- **Todo chão sem móvel continua alcançável** a partir do spawn (com as portas abertas).
- Ocupação de cada sala ≤ `FURNITURE_DENSITY` e com móveis de verdade (> 5% no total).
- Móvel bloqueia andar mas não a visão; detalhes de chão não têm colisão; mesma seed → mesmos temas e móveis.
- Props: todos os do catálogo recortam com a largura certa, altura razoável e sem sobra de fundo; temas só usam props que existem; o desenho fica na base da pegada.

## Teste manual

```bash
venv\Scripts\python.exe main.py 42
```

Confira: atacar com Espaço nas 4 direções (zumbis piscando, números de dano, barra de vida, zumbi afundando ao morrer, contador de abatidos), zumbis saindo do chão ao entrar numa sala e vagando sem atravessar o personagem, nascer no canto superior esquerdo, Espaço abrindo/fechando portas, movimento alinhado ao grid, corrida e barra de estamina, névoa suave e luz tremulando, sombras, personagem semitransparente atrás de porta, zoom suave pela roda do mouse (1x a 2x), R/G/V, C com os zumbis marcados de vermelho suave (HUD com `CV: N tiles · X ms`), e `main.py --bot 42`: o bot luta, lê as salas, abre portas, volta, pega kits e entra no elevador de saída, e o vídeo e o log aparecem em `gravacoes/`.
