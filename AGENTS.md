# Hyperframes

The instructions for this repo live in **[CLAUDE.md](CLAUDE.md)**, and they apply to every agent
working here regardless of which tool it runs under. Read that file.

This one is a pointer rather than a copy on purpose: two files describing one set of rules drift,
and nothing tells you which one is quietly wrong.

## Protocolo Automático — Análise / Engenharia Reversa de Vídeos

Sempre que o usuário enviar/referenciar um vídeo ou pedir análise/engenharia reversa de estilo, leia automaticamente `video-lab/codigo_inha.md`, execute `video-lab/analyze.py` (usando `video-lab/.venv/Scripts/python.exe` no Windows ou `video-lab/.venv/bin/python` no Linux/Mac; caso não exista, `python`/`python3` começando por `--check-env`), inspecione as folhas de contato (`contact_sheets/`) e zoom (`zoom_sheets/`) geradas e responda seguindo a Regra Zero (números e arquivos reais antes de qualquer conclusão), sem pedir confirmação.
