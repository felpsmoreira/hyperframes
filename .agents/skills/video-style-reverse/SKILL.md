---
name: video-style-reverse
description: >-
  Use automatically whenever the user sends/references a video file, URL, or folder
  (e.g. ./referencias/) or asks for video style analysis or reverse engineering.
  Runs analyze.py, enforces Regra Zero (real numbers and extracted sheets before
  any conclusion), and produces STYLE_GUIDE.md and style_metrics.json.
---

# Video Style Reverse Engineering (`codigo_inha.md`)

Fonte canônica do protocolo neste repositório:
- Protocolo completo: `video-lab/codigo_inha.md`
- Script travado com checagens obrigatórias: `video-lab/analyze.py`

## Regra Zero (Anti-blefe)

NUNCA afirme que analisou um vídeo "frame por frame" sem comprovar por arquivos extraídos localmente.
Antes de concluir qualquer análise, informe explicitamente com base em `rule_zero_summary.json`:
- Duração total, resolução, FPS nativo e bitrate do vídeo
- Quantidade exata de cortes e planos detectados por script
- Quantas folhas de contato (`contact_sheets/`) e trechos de zoom (`zoom_sheets/`) foram abertos/inspecionados
- Quais trechos (se houver) ficaram sem inspeção visual detalhada ou com aviso/lacuna

Não carregue centenas ou milhares de frames individuais crus no contexto.

## Fluxo Obrigatório (sem pedir confirmação)

1. Leia `video-lab/codigo_inha.md` (se disponível).
2. Escolha o Python (relativo à raiz do repositório):
   - **Windows:** `video-lab\.venv\Scripts\python.exe` (se existir; senão `python`)
   - **Linux/Mac:** `video-lab/.venv/bin/python` (se existir; senão `python3`)
   - Se a `.venv` não existir ou der dúvida, rode primeiro `--check-env`. Se faltar dependência obrigatória, reporte o JSON retornado e o `install_hint` sem instalar pacotes pesados silenciosamente.
3. Execute o analisador travado:
   ```text
   <PYTHON> video-lab/analyze.py <video_ou_pasta_ou_url>
   ```
   (Por padrão salva em `video-lab/analyses/<slug>/`; use `--out-dir` apenas se o usuário pedir pasta específica.)
4. Se o script sair com código diferente de `0` (ex.: exit code `2` na validação de integridade), leia `rule_zero_summary.json` e relate as falhas exatas — **não** conclua a análise.
5. Abra e inspecione visualmente via leitura de imagem:
   - `rule_zero_summary.json`, `meta.json`, `cuts.json`, `colors.json` (e `transcript.json` / `audio.json` / `ocr.json` se gerados)
   - TODAS as folhas em `contact_sheets/` (`sheet_XXXX.png`)
   - TODOS os trechos em `zoom_sheets/` (`zoom_01_hook_0_3s`, `zoom_02_ending_last_3s`, `zoom_03_critical_shot_1`, `zoom_04_critical_shot_2`)
6. Analise exclusivamente o que está visível nos grids e medido nos arquivos para os **5 eixos**:
   1. Estilo de edição
   2. Movimentação e expressão do personagem
   3. Movimentação de câmera
   4. Ritmo: velocidade e cortes (números reais de `cuts.json` + pausas > 0.3 s)
   5. Cores e iluminação (HEX reais de `colors.json`, luminância, contraste e temperatura)
7. Entregue/atualize `STYLE_GUIDE.md` e `style_metrics.json` prontos para código 3D/edição (Three.js/Blender/HyperFrames/Remotion).
