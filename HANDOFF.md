# HANDOFF — Projeto "Videos IAs" (Migração para Local no Windows)

## 1. Objetivo do Canal

- **Plataforma e formato:** TikTok vertical **9:16 (`1080×1920`)**, em **inglês**.
- **Estilo:** **humor 3D** inspirado em **`@itspovverse`**, **`@turboditurtle`** e **`@comicalstories_`**.
- **Momento atual:** **Fase de estudo e engenharia reversa** (ainda sem produzir vídeos finais). Primeiro dissecamos os vídeos de referência usando a **Regra Zero** (números e grids reais) para extrair um `STYLE_GUIDE.md` + `style_metrics.json`; depois começamos roteiros e produção em 3D/HyperFrames.

---

## 2. O Que Já Está Pronto (Versionado no GitHub)

Repositório conectado: **`felpsmoreira/hyperframes`**, branch **`main`**.

| Arquivo | Função |
| --- | --- |
| `HANDOFF.md` | Este guia de migração e próximos passos no Windows |
| `AGENTS.md` | Gatilho curto sempre ativo: aciona automaticamente `codigo_inha.md` + `analyze.py` + Regra Zero ao enviar/referenciar vídeos (sem colar o protocolo inteiro em conversas comuns) |
| `.agents/skills/video-style-reverse/SKILL.md` | Skill com *progressive disclosure* (carregamento sob demanda) descoberta automaticamente pelo Antigravity no workspace |
| `video-lab/analyze.py` | Analisador portável (Windows/Linux/Mac) travado nas checagens da Regra Zero (`exit code 2` se falhar) |
| `video-lab/codigo_inha.md` | Protocolo completo de engenharia reversa (Regra Zero + Etapas 1–3 + 5 eixos) |
| `video-lab/estudo_videos_3d.md` | Playbook consolidado de vídeos 3D virais, retenção, câmera, luz, som, legendas/safe zone 9:16 e renderização determinística no HyperFrames |
| `video-lab/requirements.txt` | Dependências Python obrigatórias (e lista de opcionais comentadas) |
| `video-lab/README.md` | Comandos rápidos para Windows (PowerShell) e Linux/Mac |
| `video-lab/.gitignore` | Mantém `.venv/`, `referencias/`, `analyses/`, `analise_estilo/`, vídeos, áudios e PNGs fora do Git |

### Garantias travadas no código do `video-lab/analyze.py`
- `--check-env`: valida dependências em JSON (sem instalar nada sozinho).
- `meta.json`: duração, resolução, FPS nativo, bitrate, codecs e contagem de frames (`ffprobe`).
- `cuts.json`: cortes via `PySceneDetect ContentDetector(27.0)` com fallback para FFmpeg `select='gt(scene,0.3)'`, planos/min, média, mediana, min, max, `motion_score` e quebra `hook_0_3s` / `middle` / `ending_last_3s`.
- `contact_sheets/`: grids `4×4` a **4 fps (`<= 90 s`)** ou **2 fps (`> 90 s`)** (ou `--contact-fps all`), carimbados via **Pillow** (`MM:SS.mmm | F#####`, sem depender de `drawtext`).
- `zoom_sheets/`: grids `4×4` em alta taxa (10–15 fps, padrão `12 fps`) para os **4 alvos obrigatórios**: gancho (`0–3 s`), final (últimos `3 s`) e os 2 planos mais curtos / maior movimento.
- `colors.json`: **5 códigos HEX dominantes** (`MEDIANCUT`), luminância média (Rec. 709), contraste e temperatura por cena e global.
- `transcript.json` / `.srt` + `audio.json`: suporta `faster-whisper` ou `openai-whisper`, marca pausas `> 0.3 s` cruzadas com cortes e analisa BPM/batidas via `librosa`.
- `rule_zero_summary.json` (`status: OK|FAILED`) + `style_metrics.json` + `report.md` alinhado aos **5 eixos**:
  1. Estilo de edição
  2. Movimentação e expressão do personagem
  3. Movimentação da câmera
  4. Ritmo: velocidade e cortes
  5. Cores e iluminação

---

## 3. Estrutura de Pastas

```text
hyperframes/
├── HANDOFF.md
├── AGENTS.md                                  # Gatilho automático curto
├── .agents/
│   └── skills/
│       └── video-style-reverse/
│           └── SKILL.md                       # Skill sob demanda (progressive disclosure)
└── video-lab/
    ├── .gitignore                             # Ignora .venv, vídeos, imagens e saídas
    ├── README.md
    ├── requirements.txt
    ├── codigo_inha.md                         # Protocolo original
    ├── estudo_videos_3d.md                    # Playbook de estudo 3D
    ├── analyze.py                             # Pipeline portável travado na Regra Zero
    ├── .venv/                                 # (LOCAL - criar no Windows)
    ├── referencias/                           # (LOCAL - salvar os .mp4 aqui)
    ├── analyses/                              # (LOCAL - saída padrão do analyze.py)
    └── analise_estilo/                        # (LOCAL - STYLE_GUIDE.md / style_metrics.json finais)
```

---

## 4. Dependências para Instalar no Windows (PowerShell)

```powershell
# 1. Clonar (ou atualizar) o repositório
git clone https://github.com/felpsmoreira/hyperframes.git
cd hyperframes

# 2. Instalar Python 3.12 e FFmpeg (+ Tesseract opcional para OCR)
winget install Python.Python.3.12
winget install Gyan.FFmpeg
winget install UB-Mannheim.TesseractOCR   # opcional

# 3. Reinicie o terminal para atualizar o PATH e crie a .venv
python -m venv video-lab\.venv
.\video-lab\.venv\Scripts\python.exe -m pip install --upgrade pip
.\video-lab\.venv\Scripts\python.exe -m pip install -r video-lab\requirements.txt

# 4. Opcionais recomendados (transcrição, batidas e download do YouTube no seu IP local)
.\video-lab\.venv\Scripts\python.exe -m pip install faster-whisper librosa yt-dlp

# 5. Confirmar que está tudo OK
.\video-lab\.venv\Scripts\python.exe video-lab\analyze.py --check-env
```

---

## 5. O Que Falta Fazer (Próximos Passos no Windows Local)

Na VM em nuvem, o YouTube bloqueou o `yt-dlp` com verificação anti-bot (`Sign in to confirm you're not a bot`). **No seu IP residencial no Windows**, o download deve funcionar normalmente.

1. **Baixar os 6 Shorts de referência para `video-lab\referencias\`:**
   ```powershell
   New-Item -ItemType Directory -Force -Path video-lab\referencias | Out-Null
   .\video-lab\.venv\Scripts\python.exe -m yt_dlp `
     -f "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]" `
     --merge-output-format mp4 `
     -o "video-lab\referencias\%(id)s_%(title).50B.%(ext)s" `
     "https://www.youtube.com/shorts/VS1Z_Q-Klt8" `
     "https://www.youtube.com/shorts/7xS87iActkU" `
     "https://www.youtube.com/shorts/0m6G8pDtzNs" `
     "https://www.youtube.com/shorts/Mz72MuPgnGY" `
     "https://www.youtube.com/shorts/eQR3pgMiUF0" `
     "https://www.youtube.com/shorts/PL-Yro2meY4"
   ```
2. **Rodar o analisador nos 6 vídeos** (use `--contact-fps all` se quiser 100% dos frames nos grids dos Shorts):
   ```powershell
   .\video-lab\.venv\Scripts\python.exe video-lab\analyze.py video-lab\referencias\
   ```
3. **Abrir a pasta `hyperframes` no Antigravity Local** e pedir para analisar os 6 vídeos — o `AGENTS.md` e a skill `video-style-reverse` já disparam automaticamente.
4. **Consolidar o estilo final** em `video-lab\analise_estilo\STYLE_GUIDE.md` e `video-lab\analise_estilo\style_metrics.json` cobrindo os 5 eixos + humor 3D em inglês para TikTok 9:16 (gancho, punchline/loop, expressões, câmera, cortes, paleta HEX e sound design).
5. **Atualizar `video-lab\estudo_videos_3d.md`** com os padrões reais medidos e partir para os roteiros e produção dos primeiros episódios 3D.
