# Playbook de Estudo — Vídeos 3D Virais & Pipeline HyperFrames

> **Foco do canal:** TikTok `9:16` (`1080×1920`) em **inglês**, humor 3D estilo `@itspovverse`, `@turboditurtle` e `@comicalstories_`.
>
> **Fase atual:** Estudo e calibração (nenhum vídeo sendo produzido ainda). Este guia consolida o estudo das skills do HyperFrames e dos padrões comprovados de viralização de vídeos 3D. Ele será atualizado com os números reais de cada vídeo de referência analisado.

---

## 1. Por que vídeos 3D viralizam (Engenharia da Retenção)

Vídeos 3D explicativos e narrativos vencem o feed por dois motivos simultâneos: **quebra imediata de padrão visual** (parece produção de estúdio em meio a vídeos genéricos) e **clareza espacial impossível em vídeo real** (cross-sections, cutaways, vistas explodidas, câmeras impossíveis atravessando objetos e reconstruções atmosféricas).

### A Fórmula do Hook (0–3 s)
- **Frame 0 = thumbnail + gancho:** nunca comece em preto, com logo ou dizendo *"E aí galera, hoje eu vou..."*. Abra já no meio da ação, no resultado final ou em uma pergunta visual impossível de ignorar.
- **Três camadas nos primeiros 1–1,5 s:**
  1. **Ação visual dinâmica** (objeto caindo, corte transversal abrindo, câmera mergulhando).
  2. **Âncora de texto de alto contraste** (muitos usuários assistem no mudo; o texto precisa vender a curiosidade antes do som).
  3. **Gatilho auditivo** (whoosh, impacto grave, som crisp de objeto ou corte seco — colocado *1 frame após* a imagem).
- **Meta de algoritmo em Shorts/Reels:** evitar queda brusca abaixo de ~65% nos primeiros 2 s e buscar **APV de 85%–110%+** (média assistida passando de 100% via *infinite loop*).

### Loops Abertos & Dopamina
- Cada frase deve **abrir uma micro-pergunta** (ou resolver uma já abrindo a próxima). Vídeos estritamente lineares que respondem tudo cedo demais perdem retenção porque não geram antecipação.
- **Entregue o primeiro payoff rápido** antes de segurar a tensão por muito tempo; em vídeos longos, use *section resets* (mudança de capítulo, paleta, câmera ou música) para reiniciar a atenção.

### Pattern Interrupts & Ritmo
- **Regra do 9:16 (TikTok/Shorts/Reels):** algo visual precisa mudar a cada **1,5–2,5 s** (em cortes acelerados estilo viral, **6 a 9 cortes a cada 10 s**). Planos de 1–2 s; beat novo a cada 2–4 s.
- **Regra do 16:9 (Documentários/Explainers):** planos médios de **1,8–3 s** com movimento contínuo dentro deles, alternando com montagens rápidas (0,13–0,8 s) e *holds* dramáticos (0,3–0,75 s) logo antes do payoff.
- **Tipos de quebra de padrão:** punch-in zoom (ex.: 100% → 115% na palavra forte), whip-pan direcional, cutaway/raio-X, overlay gráfico/anotação (seta, círculo, número), mudança de escala (macro → wide) e *screen shake* curto no impacto.

### O Loop Infinito (TikTok/Shorts/Reels)
- Em vez de fechar com *"Segue pra mais"* ou *"Comenta aí"*, termine a última frase conectando gramatical e visualmente à primeira (ex.: fecha com *"...e é exatamente por isso que..."* → reinicia em *"Você nunca deveria..."*). Isso empurra o replay automático e eleva o APV acima de 100%.

---

## 2. Os Principais Arquétipos de Vídeos 3D

| Dimensão | Shorts 3D Rápidos (estilo *Zack D. Films* / humor 3D POV) | Documentário 3D (estilo *Fern* / True Crime / Brand) |
| --- | --- | --- |
| **Formato** | 9:16 (`1080×1920`), 25–60 s (~75–85 palavras em 30 s) | 16:9 (`1920×1080`), 1–15+ min (~2,2 palavras/s no TTS) |
| **Ritmo** | 6–9 cortes / 10 s (plano ~1,1–2 s); ação desde o frame 0 | Push-ins lentos, ritmo cinematográfico, resets por capítulo |
| **Estética 3D** | Estilizado glossy/clay com subsurface scattering, céu/sol vibrantes ou estúdio limpo, cortes anatômicos/cross-sections | Atmosférico, escuro/moody, neblina fina, globos/mapas 3D, mesas de investigação, reconstruções limpas |
| **Anotações** | Setas/contornos neon (verde = foco, vermelho = perigo/física) integrados à cena | Callouts brancos finos e minimalistas, linhas-guia, arquivos e mapas |
| **Câmera** | Punch-in zooms, close-up extremo (olho/detalhe), shake no impacto, 1 beat cômico/gag | Órbitas lentas (3–5°/s), *dolly/push-in* suave, voo contínuo por um único cenário |
| **Narração** | Rápida, direta, tom levemente deadpan/curioso, 1 take contínuo | Calma, investigativa, suspense crescente, pausas dramáticas antes de revelações |
| **Legendas** | 1–3 palavras por pop, destaque de cor em palavras de impacto | Opcional; foco em títulos de capítulo e números em tela |

---

## 3. Regras de Ouro: Câmera, Movimento, Luz e 3D

### Câmera & Movimento (`skills/hyperframes/references/motion.md` e `types/3d.md`)
- **Um objeto herói vence uma multidão.** Um mergulho (*fly-through* ou *dive*) dentro do objeto vale mais que dez órbitas lentas em volta dele.
- **Cutaways e vistas explodidas** transformam 3D bonito em *explicação* (cada parte aparece no exato momento em que a narração a nomeia).
- **Chegue devagar, saia limpo:** *ease-outs* longos para chegadas (`expo.out`, `power4.out`), *ease-in-out* para câmera (`power2.inOut`), *ease-in* para saídas e *zoom-throughs* (`power3.in`). Evite usar `power2.out` em tudo (é o visual genérico de vídeo gerado).
- **Exits 40–50% mais curtos** que entrances; próximo elemento começa quando o anterior está em 30–50%.
- **Motion blur direcional** em movimentos rápidos (6–12 px em textos, 15–20 px em tela cheia); blur radial apenas no zoom.
- **Títulos pousam e ficam imóveis:** movimento contínuo pertence ao mundo 3D ou à câmera, nunca a texto "respirando/flutuando" depois de aparecer.
- **Transições com causa (use 3–5 tipos por vídeo):** *zoom-through* em um objeto, objeto que vira o mundo, morph, carry across, colour flood, whip-pan com smear, iris/mask, dip cut (escurece ~40% por 3 frames) ou blur swap.

### Iluminação & Materiais 3D
- **Key quente + Rim frio + ambiente escuro com 2–3 faixas de luz suave** + **sombra de contato** sob o objeto. Gire o ambiente (env map) em vez do objeto quando quiser reflexos deslizando.
- **Bloom comedido:** só nos pontos mais brilhantes (bloom exagerado apaga detalhes). Em metal brilhante, roughness ~0,45+ para evitar listras brancas estouradas.
- **Consistência visual:** defina paleta (fundo, tinta, 1 acento racionado), estilo de materiais e fichas de referência para personagens/props recorrentes antes de animar.
- **Atenção a H.264:** gradientes lineares grandes em fundos escuros causam *banding*; prefira preenchimento sólido, gradiente radial ou glow local. Acento a 5% de opacidade some na compressão (use 15–25% para atmosfera, 100% no foco).

---

## 4. Som, Mixagem e Legendas

### Sound Design (`skills/hyperframes/references/sound.md`)
- **A voz é o relógio** em vídeos narrados (cada beat/texto/parte 3D entra na palavra âncora). Em vídeos musicais, a batida é o relógio (`frames/batida = fps × 60 / BPM`, calculado do índice sem drift acumulado).
- **Posicionamento de SFX:** coloque o primeiro *transiente forte* **1 frame depois** da imagem (a luz chega antes do som). Exceção: *riser into impact*, cujo pico coincide com o momento do payoff.
- **Poucos e exatos:** `whoosh` (cortes/movimentos grandes), `pop` (chip/número), `click`/`soft key tick` (UI/texto), `riser + impact` (1 vez no payoff). **Alterne 2–3 variações** de cada SFX (repetir o mesmo whoosh em todo corte entrega produção amadora).
- **Mixagem & Loudness:**
  - Mix final entre **−16 e −14 LUFS** (true peak ≤ **−1 dBTP**).
  - Música abaixo da voz (~0.14 de volume no HyperFrames / ducking de −12 dB sob fala).
  - SFX **3–6 dB acima da cama musical** (ou equilibrados em −18 a −22 dB sem brigar com a narração).
  - Lembrete: graves abaixo de 150 Hz quase somem em alto-falante de celular.

### Legendas & Safe Zones (`skills/hyperframes/references/captions.md` & `types/vertical.md`)
- **Safe zone universal 9:16 (`1080×1920`)** livre da UI de TikTok, Reels e Shorts:
  - Vertical: **y = 288 px até y = 1248 px**
  - Horizontal: **x = 120 px até x = 888 px** (estreitando para **780 px** abaixo de y = 840 px por causa dos botões do TikTok).
  - Legendas queimadas ficam no piso dessa faixa (borda inferior em **y ≤ 1248 px**, ≥ 672 px acima da base).
- **Grupos curtos:** 2–3 palavras em alta energia, 3–5 conversacional, 4–6 calmo. Quebrar em fim de frase ou pausa ≥ 150 ms.
- **Nunca comece legenda em 0.0 s:** inicie em 0,1–0,3 s para parecer dinâmica.
- **Tamanhos:** mínimo 28 px legível em vertical; títulos ~1,35× maiores que em landscape; até ~5 palavras por linha de destaque (corte palavras, não encolha a fonte).

---

## 5. Como o HyperFrames Produz Vídeos 3D

Este repositório (`hyperframes`) já oferece toda a base determinística para renderizar HTML + WebGL/Three.js + áudio quadro a quadro:

- **Contrato determinístico:** cada cena tem um timeline pausado (`window.__timelines[id] = tl`). Sem `Date.now()`, sem `Math.random()` sem seed, sem `requestAnimationFrame` como relógio. Tudo é função pura do tempo `t`.
- **Protocolo 3D (`hf-seek`):** Three.js/WebGPU/Canvas redesenham exatamente para `e.detail.time` ao ouvir o evento `hf-seek`. Física/partículas são pré-simuladas com seed no carregamento (`window.__hf.buildReady`).
- **Raster vs Path Tracing (`references/path-tracing.md`):**
  - `renderer: "raster"` para rascunhos, timing e previews (milissegundos por frame).
  - `renderer: "path"` (`three-gpu-pathtracer` + `three-mesh-bvh`) quando sombras suaves, luz rebatida e reflexos reais forem o diferencial do render final.
- **Blocos prontos no Registry (`/registry`):**
  - **Câmera / 3D:** `camera-dolly-zoom`, `cinematic-zoom`, `frost-sequence-camera-orbit`, `code-3d-extrude`, `ui-3d-reveal`, `transitions-3d`, `camera-rig-depth-stack`, `camera-shake`, `whip-pan`, `whip-pan-cut`, `zoom-through-transition`, `parallax-zoom`, `parallax-device-dive`, `locked-nucleus-orbit`, `three-orbiting-cards`, `world-map`, `path-traced-3d` (exemplo completo).
  - **Legendas & Tipografia:** `caption-kinetic-slam`, `caption-highlight`, `caption-pill-karaoke`, `caption-editorial-emphasis`, `caption-gradient-fill`, `caption-parallax-layers`, `caption-camera-follow`, `kinetic-center-build`, `kinetic-type-swap`.
- **Fluxo de Engenharia Reversa (`reverse-any-video`):** quando quisermos replicar a gramática exata de uma referência, extraímos os cortes no frame exato (`frame ÷ fps` arredondado para baixo), lemos frames consecutivos em toda transição/entrada/saída, medimos o tamanho real do texto pela caixa de tinta, e validamos o render contra o original lado a lado (`diff`).

> *Observação sobre recursos Pro:* as skills `/style-sampling` (templates prontos como *3D Brand Explainer* e *3D True Crime*) e `/reverse-any-video` automatizado exigem plano HyperFrames Pro. Não dependemos delas para estudar e construir nossa própria biblioteca 3D em HTML/Three.js/HyperFrames + `ffmpeg` + Python.

---

## 6. Protocolo Travado de Análise (`video-lab/analyze.py` + `video-lab/codigo_inha.md`)

O analisador está versionado em `video-lab/analyze.py` com todas as travas obrigatórias da **Regra Zero** diretamente no código (exit code `2` se qualquer etapa obrigatória falhar):

1. **Checagem de ambiente (`--check-env`):** verifica `ffmpeg`, `ffprobe`, `cv2`, `PIL`, `scenedetect`, `numpy` (obrigatórios) e `faster-whisper`/`openai-whisper`, `librosa`, `tesseract`, `yt-dlp` (opcionais) sem instalar nada sozinho.
2. **Metadados (`meta.json`):** duração, resolução, FPS nativo, bitrate (`kbps`/`bps`), codecs e contagem de frames via `ffprobe`.
3. **Cortes e planos (`cuts.json`):** `PySceneDetect ContentDetector(27.0)` com fallback para filtro `select='gt(scene,0.3)'` do FFmpeg; gera `total_cuts`, `total_shots`, `cuts_per_min`, `shots_per_min`, média, mediana, min, max, `motion_score` e quebra `hook_0_3s` / `middle` / `ending_last_3s`.
4. **Folhas de contato 4×4 (`contact_sheets/`):** grids `4×4` cobrindo o vídeo inteiro a **4 fps (`<= 90 s`)** ou **2 fps (`> 90 s`)** (override `--contact-fps all` para todos os frames), garantindo 1º e último frame, com carimbo `MM:SS.mmm | F#####` via **Pillow** (cross-platform, sem `drawtext`).
5. **Zoom em alta taxa nos 4 pontos críticos (`zoom_sheets/`):** grids `4×4` a **10–15 fps** (padrão `12 fps`) para `zoom_01_hook_0_3s`, `zoom_02_ending_last_3s`, `zoom_03_critical_shot_1` (plano mais curto) e `zoom_04_critical_shot_2` (maior movimento distinto / 2º mais curto).
6. **Paleta HEX e iluminação (`colors.json`):** **5 códigos HEX dominantes** (`MEDIANCUT`), luminância média (Rec. 709), contraste (`contrast_rms` e `contrast_p95_p5`), saturação e temperatura (`warm`/`cool`/`neutral`) por cena e global.
7. **Áudio, transcrição e pausas (`transcript.json`/`.srt`, `audio.json`):** aceita `faster-whisper` ou `openai-whisper` com timestamps por palavra, detecta pausas `> 0.3 s` cruzadas com cortes e analisa BPM/batidas via `librosa`.
8. **OCR (`ocr.json`):** Tesseract (`por+eng`) no início e meio de cada cena (opcional).
9. **Validação e entregáveis:** `rule_zero_summary.json` (`status: OK|FAILED`), `style_metrics.json` e `report.md` alinhado aos **5 eixos** de `codigo_inha.md` (edição, movimentação/expressão do personagem, câmera, ritmo/cortes e cores/iluminação).
