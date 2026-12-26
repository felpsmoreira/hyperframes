# Protocolo: Engenharia Reversa de Estilo de Vídeo

## Regra Zero (Anti-blefe)
NÃO afirme que analisou o vídeo "frame por frame" sem comprovar por arquivos extraídos localmente.
Antes de concluir qualquer análise, você deve informar:
- Duração total, resolução e FPS nativo do vídeo
- Quantidade exata de cortes detectados por script
- Quantas folhas de contato (contact sheets) e trechos de zoom foram abertos/inspecionados
- Quais trechos (se houver) ficaram sem inspeção visual detalhada

Não carregue centenas ou milhares de frames individuais crus no contexto.

## Etapa 1 — Extração automatizada (Python + FFmpeg)
Verifique se `ffmpeg`, `ffprobe`, Python e bibliotecas (`opencv-python`, `pillow`, `scenedetect`, opcionalmente `faster-whisper`) estão disponíveis. Se faltar algo, me avise antes de instalar pacotes pesados.

Para cada vídeo de referência dentro de `./referencias/`:
1. **Metadados:** extraia duração, FPS, resolução e bitrate via `ffprobe`.
2. **Cortes exatos:** detecte mudanças de cena (`PySceneDetect` ou filtro `scene` do FFmpeg) e salve em `cuts.json` com `start`, `end` e `duration` de cada plano. Calcule: total de cortes, planos/minuto, média, mediana, menor e maior plano.
3. **Folhas de contato (cobertura completa):** gere grids `4x4` (16 frames por imagem) cobrindo o vídeo inteiro a **2 fps** (ou **4 fps** para vídeos <= 90 s), com o timestamp exato (`MM:SS.ms`) carimbado em cada quadrinho. Se o `drawtext` do FFmpeg falhar por causa de fonte no Windows, use `Pillow` em Python para montar os grids e carimbar o tempo.
4. **Zoom em alta taxa nos pontos críticos:** gere 1 grid extra (a 10–15 fps) apenas para:
   - Os primeiros 3 segundos (gancho visual)
   - Os 3 segundos finais (punchline/loop)
   - Os 2 planos mais curtos ou de maior movimento detectados
5. **Métricas de cor e luz:** extraia os 5 códigos HEX dominantes, luminância média e contraste de cada cena principal em `colors.json`.
6. **Ritmo de áudio (se disponível):** transcreva as falas com timestamps por palavra e marque pausas maiores que 0.3s entre falas e cortes.

## Etapa 2 — Análise visual (lendo as folhas de contato + JSONs)
Analise exclusivamente o que está visível nos grids e medido nos arquivos, respondendo para **cada um dos 5 eixos**:

1. **Estilo de edição**
   - Tipos de corte (seco, jump cut, J-cut/L-cut, match cut), overlays, filtros (P&B, sépia, câmera de segurança), estilo e posição exata de legendas, animações de texto e gags gráficas.
2. **Movimentação e expressão do personagem**
   - Nível de simplificação do rig (corpo rígido vs. articulado, dedos, boca/lip-sync), frequência de gestos, uso de sobrancelha/pálpebra/escala (squash & stretch), poses de repouso vs. picos de reação.
3. **Movimentação de câmera**
   - Enquadramentos dominantes (close, plano médio, POV, over-the-shoulder), uso de câmera fixa vs. zoom/pan/shake/dolly, curva de movimento (linear vs. ease-out rápido) e profundidade de campo/bokeh.
4. **Ritmo: velocidade e cortes**
   - Use os números reais de `cuts.json`: cortes por minuto, tempo médio de plano no gancho (0–3 s) vs. meio vs. final, tempo de respiro antes da punchline e sincronia entre sílaba/SFX e corte.
5. **Cores e iluminação**
   - Use os HEX reais de `colors.json`: paleta do fundo vs. contraste dos personagens, direção e temperatura da luz principal, suavidade de sombra, luz de recorte e variações por humor/cena.

## Etapa 3 — Entregáveis (prontos para código 3D/edição)
Salve na pasta `./analise_estilo/`:
- `STYLE_GUIDE.md`: guia direto e replicável (incluindo parâmetros recomendados para Three.js/Blender/Remotion e regras de abertura/gancho).
- `style_metrics.json`: métricas numéricas estruturadas (ritmo, paleta HEX, enquadramentos, timing).