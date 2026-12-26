# Video Lab — Engenharia Reversa de Estilo de Vídeo

Pipeline automatizado baseado em [`codigo_inha.md`](./codigo_inha.md) com travas obrigatórias no código (Regra Zero) para análise de vídeos de referência 3D.

- **Playbook de estudo:** [`estudo_videos_3d.md`](./estudo_videos_3d.md)
- **Guia de migração Windows:** [`../HANDOFF.md`](../HANDOFF.md)

## Setup rápido no Windows (PowerShell)

```powershell
winget install Python.Python.3.12
winget install Gyan.FFmpeg
# Opcional (OCR de legendas/texto na tela):
winget install UB-Mannheim.TesseractOCR

python -m venv video-lab\.venv
.\video-lab\.venv\Scripts\python.exe -m pip install --upgrade pip
.\video-lab\.venv\Scripts\python.exe -m pip install -r video-lab\requirements.txt
# Opcionais (áudio/transcrição/download):
.\video-lab\.venv\Scripts\python.exe -m pip install faster-whisper librosa yt-dlp
```

Checagem de ambiente (não instala nada):

```powershell
.\video-lab\.venv\Scripts\python.exe video-lab\analyze.py --check-env
```

## Uso no Windows (PowerShell)

```powershell
# Vídeo único
.\video-lab\.venv\Scripts\python.exe video-lab\analyze.py video-lab\referencias\meu_video.mp4 --name meu_ref

# Pasta inteira (ex.: video-lab\referencias\)
.\video-lab\.venv\Scripts\python.exe video-lab\analyze.py video-lab\referencias\

# Todos os frames nas folhas de contato (ideal para Shorts curtos)
.\video-lab\.venv\Scripts\python.exe video-lab\analyze.py video-lab\referencias\meu_video.mp4 --contact-fps all
```

## Linux / macOS (Bash)

```bash
python3 -m venv video-lab/.venv
video-lab/.venv/bin/pip install -r video-lab/requirements.txt
video-lab/.venv/bin/python video-lab/analyze.py --check-env
video-lab/.venv/bin/python video-lab/analyze.py video-lab/referencias/
```

## Opções úteis

- `--check-env` — valida dependências obrigatórias e opcionais em JSON (não instala nada).
- `--contact-fps <float|all>` — força taxa das folhas de contato (padrão automático: `4 fps` para vídeos `<= 90 s`, `2 fps` para `> 90 s`).
- `--zoom-fps <float>` — taxa de zoom nos 4 trechos críticos (padrão: `12 fps`, faixa 10–15 fps).
- `--whisper-model tiny|base|small|medium` (padrão: `small`).
- `--skip-whisper` / `--skip-ocr` — pula transcrição ou OCR.
- `--keep-all-frames` — também salva 100% dos frames crus em `frames/` (não recomendado carregar no contexto da IA).
- `--cell-size 360` — lado máximo em px de cada quadrinho nos grids `4x4`.

## Saídas geradas (por vídeo em `video-lab/analyses/<slug>/`)

- `meta.json` — duração, resolução, FPS nativo, bitrate, codecs e contagem de frames (`ffprobe`).
- `cuts.json` — planos com `start`, `end`, `duration`, `motion_score`, total de cortes, planos/min, média, mediana, min, max e quebra `hook_0_3s` / `middle` / `ending_last_3s`.
- `contact_sheets/sheet_XXXX.png` + `index.json` — grids `4x4` cobrindo o vídeo inteiro com carimbo `MM:SS.mmm | F#####` via Pillow.
- `zoom_sheets/` + `index.json` — grids `4x4` em alta taxa (10–15 fps) para: gancho (`0–3 s`), final (últimos `3 s`) e os 2 planos mais curtos/maior movimento.
- `colors.json` — 5 códigos HEX dominantes, luminância média (Rec. 709), contraste e temperatura por cena principal e global.
- `transcript.json` / `transcript.srt` — fala com timestamps por palavra (`faster-whisper` ou `openai-whisper`), pausas `> 0.3 s` e cruzamento com cortes.
- `audio.json` — BPM, batidas, onsets, picos RMS e alinhamento cortes × batidas (`librosa`), além de pausas `> 0.3 s` se houver transcrição.
- `ocr.json` — texto na tela via Tesseract (`por+eng`).
- `style_metrics.json` — métricas numéricas estruturadas (Etapa 3).
- `rule_zero_summary.json` — validação rígida (`status: OK|FAILED`) e bloco pronto da Regra Zero.
- `report.md` — checklist dos sheets + esqueleto dos 5 eixos de `codigo_inha.md`.
