#!/usr/bin/env python3
"""Pipeline de engenharia reversa de estilo de vídeo (Protocolo codigo_inha.md).

Trava no código os requisitos obrigatórios e mensuráveis da Regra Zero e Etapas 1–3:
- checagem explícita de ambiente (--check-env) sem instalar pacotes automaticamente
- metadados completos via ffprobe (duração, resolução, FPS nativo, bitrate)
- detecção exata de cortes (PySceneDetect + fallback FFmpeg scene filter) -> cuts.json
- folhas de contato 4x4 (4 fps <= 90 s, 2 fps > 90 s) com Pillow -> contact_sheets/
- zoom 4x4 em alta taxa (10-15 fps) nos 4 pontos críticos -> zoom_sheets/
- paleta de 5 HEX dominantes, luminância média (Rec. 709) e contraste por cena -> colors.json
- transcrição com timestamps por palavra (faster-whisper ou openai-whisper) + pausas > 0.3 s
- análise de batidas/energia (librosa) e cruzamento cortes x batidas / pausas
- validação rígida de integridade (exit code 2 se qualquer checagem obrigatória falhar)
- saídas estruturadas: rule_zero_summary.json, style_metrics.json, report.md
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}
DEFAULT_LAB_ANALYSES = Path(__file__).resolve().parent / "analyses"
REQUIRED_MODULES = [
    ("cv2", "opencv-python-headless"),
    ("PIL", "pillow"),
    ("scenedetect", "scenedetect"),
    ("numpy", "numpy"),
]
REQUIRED_BINARIES = ["ffmpeg", "ffprobe"]
OPTIONAL_MODULES = [
    ("faster_whisper", "faster-whisper"),
    ("whisper", "openai-whisper"),
    ("librosa", "librosa"),
    ("yt_dlp", "yt-dlp"),
]
OPTIONAL_BINARIES = ["tesseract"]


def run_cmd(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=check, text=True, capture_output=True)


def sanitize_name(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", name.strip()).strip("_")
    return cleaned or "video"


def is_url(target: str) -> bool:
    return target.startswith("http://") or target.startswith("https://")


def module_available(module_name: str) -> bool:
    return importlib.util.find_spec(module_name) is not None


def check_env() -> dict[str, Any]:
    required_status: dict[str, dict[str, Any]] = {}
    missing_required: list[str] = []

    for b in REQUIRED_BINARIES:
        path = shutil.which(b)
        ok = path is not None
        required_status[b] = {"ok": ok, "type": "binary", "path": path}
        if not ok:
            missing_required.append(b)

    for mod, pkg in REQUIRED_MODULES:
        ok = module_available(mod)
        required_status[mod] = {"ok": ok, "type": "python_module", "package": pkg}
        if not ok:
            missing_required.append(pkg)

    optional_status: dict[str, dict[str, Any]] = {}
    for b in OPTIONAL_BINARIES:
        path = shutil.which(b)
        optional_status[b] = {"ok": path is not None, "type": "binary", "path": path}
    for mod, pkg in OPTIONAL_MODULES:
        optional_status[mod] = {"ok": module_available(mod), "type": "python_module", "package": pkg}

    missing_bins = [b for b in REQUIRED_BINARIES if b in missing_required]
    missing_pkgs = [p for _, p in REQUIRED_MODULES if p in missing_required]
    hints = []
    if missing_bins:
        if sys.platform == "win32":
            hints.append("winget install Gyan.FFmpeg")
        else:
            hints.append(f"sudo apt-get update && sudo apt-get install -y {' '.join(missing_bins)}")
    if missing_pkgs:
        hints.append(f"{sys.executable} -m pip install {' '.join(missing_pkgs)}")

    return {
        "ok": len(missing_required) == 0,
        "python": sys.executable,
        "required": required_status,
        "optional": optional_status,
        "missing_required": missing_required,
        "install_hint": " && ".join(hints) if hints else None,
    }


def download_video(url: str, dest_dir: Path) -> Path:
    if not module_available("yt_dlp"):
        raise RuntimeError(
            "yt-dlp não está instalado neste Python. Baixe o vídeo manualmente ou instale yt-dlp."
        )
    dest_dir.mkdir(parents=True, exist_ok=True)
    out_tpl = str(dest_dir / "source.%(ext)s")
    cmd = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--no-playlist",
        "-f",
        "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b",
        "--merge-output-format",
        "mp4",
        "-o",
        out_tpl,
        url,
    ]
    res = run_cmd(cmd, check=False)
    if res.returncode != 0:
        raise RuntimeError(
            f"Falha ao baixar URL com yt-dlp (exit {res.returncode}).\n"
            f"Stderr: {res.stderr.strip()[-600:]}"
        )
    candidates = sorted(p for p in dest_dir.glob("source.*") if p.suffix.lower() in VIDEO_EXTS)
    if not candidates:
        raise RuntimeError(f"Download concluiu, mas nenhum vídeo foi encontrado em {dest_dir}")
    return candidates[0]


def parse_fraction(frac: str | None) -> float:
    if not frac or frac == "0/0":
        return 0.0
    if "/" in frac:
        num, den = frac.split("/", 1)
        return float(num) / float(den) if float(den) != 0 else 0.0
    return float(frac)


def format_ts(seconds: float) -> str:
    seconds = max(0.0, seconds)
    mins = int(seconds // 60)
    rem = seconds - mins * 60
    return f"{mins:02d}:{rem:06.3f}"


def fmt_srt_ts(t: float) -> str:
    ms_total = max(0, int(round(t * 1000)))
    h = ms_total // 3600000
    m = (ms_total % 3600000) // 60000
    s = (ms_total % 60000) // 1000
    ms = ms_total % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def probe_video(video_path: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(video_path),
    ]
    res = run_cmd(cmd, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe falhou para {video_path}: {res.stderr.strip()}")
    data = json.loads(res.stdout)
    v_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not v_stream:
        raise RuntimeError(f"Nenhum stream de vídeo encontrado em {video_path}")

    nb_frames_raw = v_stream.get("nb_frames")
    if nb_frames_raw and str(nb_frames_raw).isdigit():
        nb_frames = int(nb_frames_raw)
    else:
        cnt = run_cmd([
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-count_packets", "-show_entries", "stream=nb_read_packets",
            "-of", "csv=p=0", str(video_path),
        ], check=False).stdout.strip()
        nb_frames = int(cnt) if cnt.isdigit() else 0

    fps = parse_fraction(v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate") or "0/0")
    if fps <= 0:
        fps = parse_fraction(v_stream.get("r_frame_rate") or "0/0")
    fmt = data.get("format", {})
    duration = float(fmt.get("duration") or v_stream.get("duration") or 0.0)
    if duration <= 0 and nb_frames and fps > 0:
        duration = nb_frames / fps

    file_size = int(fmt.get("size") or video_path.stat().st_size)
    raw_bitrate = fmt.get("bit_rate")
    if raw_bitrate and str(raw_bitrate).isdigit():
        bitrate_bps = int(raw_bitrate)
    elif duration > 0:
        bitrate_bps = int(round((file_size * 8) / duration))
    else:
        bitrate_bps = 0

    v_bitrate_raw = v_stream.get("bit_rate")
    video_bitrate_bps = int(v_bitrate_raw) if v_bitrate_raw and str(v_bitrate_raw).isdigit() else None

    w = int(v_stream.get("width", 0))
    h = int(v_stream.get("height", 0))
    return {
        "source_path": str(video_path.resolve()),
        "width": w,
        "height": h,
        "aspect_ratio": f"{w}:{h}",
        "r_frame_rate": v_stream.get("r_frame_rate"),
        "avg_frame_rate": v_stream.get("avg_frame_rate"),
        "fps": round(fps, 6),
        "duration_s": round(duration, 4),
        "file_size_bytes": file_size,
        "bitrate_bps": bitrate_bps,
        "bitrate_kbps": round(bitrate_bps / 1000.0, 2),
        "video_bitrate_bps": video_bitrate_bps,
        "nb_frames_ffprobe": nb_frames,
        "video_codec": v_stream.get("codec_name"),
        "pix_fmt": v_stream.get("pix_fmt"),
        "has_audio": a_stream is not None,
        "audio_codec": a_stream.get("codec_name") if a_stream else None,
        "audio_sample_rate": int(a_stream["sample_rate"]) if a_stream and a_stream.get("sample_rate") else None,
        "audio_channels": int(a_stream["channels"]) if a_stream and a_stream.get("channels") else None,
    }


def load_font(size: int):
    from PIL import ImageFont

    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
        "C:\\Windows\\Fonts\\consolab.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf",
    ):
        if os.path.exists(candidate):
            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                pass
    return ImageFont.load_default()


def detect_cuts_ffmpeg_fallback(video_path: Path, fps: float, total_frames: int, duration_s: float) -> list[tuple[int, int, float, float]]:
    cmd = [
        "ffmpeg", "-v", "info", "-i", str(video_path),
        "-filter:v", "select='gt(scene,0.3)',showinfo",
        "-f", "null", "-",
    ]
    res = run_cmd(cmd, check=False)
    pts_times = [float(m) for m in re.findall(r"pts_time:([0-9.]+)", res.stderr)]
    cut_times = sorted(t for t in pts_times if 0.05 < t < max(0.05, duration_s - 0.05))

    boundaries = [0.0] + cut_times + [duration_s]
    raw_shots = []
    for i in range(len(boundaries) - 1):
        ss = boundaries[i]
        es = boundaries[i + 1]
        sf = int(round(ss * fps)) + 1 if fps > 0 else 1
        ef = int(round(es * fps)) if fps > 0 else total_frames
        if i == 0:
            sf = 1
        if i == len(boundaries) - 2:
            ef = max(sf, total_frames)
        raw_shots.append((sf, max(sf, ef), ss, es))
    return raw_shots


def detect_shots(video_path: Path, total_frames: int, fps: float, duration_s: float) -> tuple[str, list[tuple[int, int, float, float]], list[str]]:
    warnings: list[str] = []
    detector_used = "PySceneDetect ContentDetector(threshold=27.0)"
    raw_shots: list[tuple[int, int, float, float]] = []

    try:
        from scenedetect import ContentDetector, detect

        detected = detect(str(video_path), ContentDetector(threshold=27.0))
        if detected:
            for start_tc, end_tc in detected:
                sf = int(start_tc.frame_num) + 1
                ef = max(sf, int(end_tc.frame_num))
                ss = float(start_tc.seconds)
                es = float(end_tc.seconds)
                raw_shots.append((sf, ef, ss, es))
    except Exception as exc:  # fallback obrigatório
        warnings.append(f"PySceneDetect falhou ({exc}); usado fallback FFmpeg scene=0.3.")
        detector_used = "FFmpeg filter select='gt(scene,0.3)' (fallback)"
        raw_shots = detect_cuts_ffmpeg_fallback(video_path, fps, total_frames, duration_s)

    if not raw_shots:
        raw_shots = [(1, max(1, total_frames), 0.0, duration_s)]

    # Garante cobertura contínua de 0 até duration_s e frames [1, total_frames]
    sf0, ef0, _, es0 = raw_shots[0]
    raw_shots[0] = (1, max(1, ef0), 0.0, es0)
    sfn, efn, ssn, _ = raw_shots[-1]
    raw_shots[-1] = (sfn, max(sfn, total_frames, efn), ssn, duration_s)
    return detector_used, raw_shots, warnings


def build_grids_pillow(
    sampled: list[tuple[int, float, Any]],
    out_dir: Path,
    prefix: str,
    grid_cols: int = 4,
    grid_rows: int = 4,
    cell_max_side: int = 360,
    clean_dir: bool = True,
) -> list[dict[str, Any]]:
    from PIL import Image, ImageDraw

    if clean_dir and out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if not sampled:
        return []

    first_rgb = sampled[0][2]
    src_h, src_w = first_rgb.shape[:2]
    scale = min(cell_max_side / max(src_w, src_h), 1.0)
    cell_w = max(64, int(round(src_w * scale)))
    cell_h = max(64, int(round(src_h * scale)))
    label_h = 24
    pad = 6
    sheet_w = grid_cols * cell_w + (grid_cols + 1) * pad
    sheet_h = grid_rows * (cell_h + label_h) + (grid_rows + 1) * pad
    font = load_font(13)

    per_sheet = grid_cols * grid_rows
    total_sheets = math.ceil(len(sampled) / per_sheet)
    sheets_meta: list[dict[str, Any]] = []

    for s_idx in range(total_sheets):
        start_i = s_idx * per_sheet
        batch = sampled[start_i : start_i + per_sheet]
        canvas = Image.new("RGB", (sheet_w, sheet_h), (18, 18, 22))
        draw = ImageDraw.Draw(canvas)

        for local_i, (frame_num, ts, rgb_arr) in enumerate(batch):
            row = local_i // grid_cols
            col = local_i % grid_cols
            x = pad + col * (cell_w + pad)
            y = pad + row * (cell_h + label_h + pad)

            draw.rectangle([x, y, x + cell_w, y + label_h], fill=(32, 34, 42))
            draw.text((x + 6, y + 4), f"{format_ts(ts)} | F{frame_num:05d}", fill=(245, 245, 250), font=font)

            im = Image.fromarray(rgb_arr).resize((cell_w, cell_h), Image.Resampling.LANCZOS)
            canvas.paste(im, (x, y + label_h))

        fname = f"{prefix}_{s_idx + 1:04d}.png"
        fpath = out_dir / fname
        canvas.save(fpath, optimize=True)
        sheets_meta.append({
            "file": fname,
            "start_frame": int(batch[0][0]),
            "end_frame": int(batch[-1][0]),
            "start_s": round(float(batch[0][1]), 4),
            "end_s": round(float(batch[-1][1]), 4),
            "count": len(batch),
        })

    return sheets_meta


def sample_indices_for_range(start_idx0: int, end_idx0: int, native_fps: float, target_fps: float) -> list[int]:
    if end_idx0 < start_idx0:
        return []
    if target_fps <= 0 or native_fps <= 0 or target_fps >= native_fps:
        return list(range(start_idx0, end_idx0 + 1))

    step = native_fps / target_fps
    selected: list[int] = []
    pos = float(start_idx0)
    while int(round(pos)) <= end_idx0:
        idx = int(round(pos))
        if idx >= start_idx0 and (not selected or idx != selected[-1]):
            selected.append(idx)
        pos += step
    if not selected or selected[0] != start_idx0:
        selected.insert(0, start_idx0)
    if selected[-1] != end_idx0:
        selected.append(end_idx0)
    return sorted(set(selected))


def analyze_palette_and_light(rgb_frames: list[Any]) -> dict[str, Any]:
    import numpy as np
    from PIL import Image

    if not rgb_frames:
        return {
            "palette_hex": [],
            "luminance_mean_0_1": 0.0,
            "luminance_mean_0_255": 0.0,
            "contrast_rms": 0.0,
            "contrast_p95_p5": 0.0,
            "saturation_mean": 0.0,
            "temperature": "neutral",
        }

    # Monta mosaico com amostras dos frames para extrair paleta representativa via MEDIANCUT
    thumbs = [
        Image.fromarray(arr).resize((160, 160), Image.Resampling.BILINEAR)
        for arr in rgb_frames
    ]
    strip = Image.new("RGB", (160 * len(thumbs), 160))
    for i, th in enumerate(thumbs):
        strip.paste(th, (i * 160, 0))

    quant = strip.quantize(colors=5, method=Image.Quantize.MEDIANCUT)
    pal_raw = quant.getpalette() or []
    color_counts = quant.getcolors(maxcolors=256) or []
    color_counts.sort(key=lambda x: x[0], reverse=True)
    total_px = sum(c for c, _ in color_counts) or 1

    palette_hex: list[dict[str, Any]] = []
    for count, idx in color_counts[:5]:
        base = idx * 3
        r, g, b = pal_raw[base], pal_raw[base + 1], pal_raw[base + 2]
        palette_hex.append({
            "hex": f"#{r:02x}{g:02x}{b:02x}",
            "pct": round((count / total_px) * 100.0, 2),
        })
    while len(palette_hex) < 5:
        filler = palette_hex[-1]["hex"] if palette_hex else "#000000"
        palette_hex.append({"hex": filler, "pct": 0.0})

    arr_all = np.concatenate([np.asarray(th, dtype=np.float32).reshape(-1, 3) / 255.0 for th in thumbs], axis=0)
    lum = 0.2126 * arr_all[:, 0] + 0.7152 * arr_all[:, 1] + 0.0722 * arr_all[:, 2]
    lum_mean = float(lum.mean())
    lum_std = float(lum.std())
    p5, p95 = np.percentile(lum, [5, 95])

    hsv_sat = []
    for th in thumbs:
        hsv = np.asarray(th.convert("HSV"), dtype=np.float32)
        hsv_sat.append(float(hsv[:, :, 1].mean() / 255.0))
    sat_mean = float(np.mean(hsv_sat))

    r_minus_b = float((arr_all[:, 0] - arr_all[:, 2]).mean())
    if r_minus_b > 0.04:
        temp = "warm"
    elif r_minus_b < -0.04:
        temp = "cool"
    else:
        temp = "neutral"

    return {
        "palette_hex": palette_hex,
        "luminance_mean_0_1": round(lum_mean, 4),
        "luminance_mean_0_255": round(lum_mean * 255.0, 1),
        "contrast_rms": round(lum_std, 4),
        "contrast_p95_p5": round(float(p95 - p5), 4),
        "saturation_mean": round(sat_mean, 4),
        "r_minus_b": round(r_minus_b, 4),
        "temperature": temp,
    }


def choose_zoom_targets(shots: list[dict[str, Any]], duration_s: float, window_motion: list[dict[str, Any]]) -> list[dict[str, Any]]:
    targets: list[dict[str, Any]] = [
        {
            "label": "zoom_01_hook_0_3s",
            "reason": "Primeiros 3 s (gancho visual)",
            "start_s": 0.0,
            "end_s": round(min(3.0, duration_s), 4),
        },
        {
            "label": "zoom_02_ending_last_3s",
            "reason": "Últimos 3 s (punchline/loop)",
            "start_s": round(max(0.0, duration_s - 3.0), 4),
            "end_s": round(duration_s, 4),
        },
    ]

    if len(shots) >= 2:
        by_short = sorted(shots, key=lambda s: (s["duration"], -s["motion_score"]))
        by_motion = sorted(shots, key=lambda s: (-s["motion_score"], s["duration"]))

        first = by_short[0]
        targets.append({
            "label": "zoom_03_critical_shot_1",
            "reason": f"Plano mais curto (shot #{first['shot_idx']}, {first['duration']:.3f}s, motion={first['motion_score']:.4f})",
            "start_s": first["start"],
            "end_s": first["end"],
        })

        # 2º alvo: prioriza plano de maior movimento distinto do #1; se for o mesmo, pega o 2º mais curto
        second = next((s for s in by_motion if s["shot_idx"] != first["shot_idx"]), None)
        if second is None:
            second = next((s for s in by_short if s["shot_idx"] != first["shot_idx"]), first)
            reason2 = f"2º plano mais curto (shot #{second['shot_idx']}, {second['duration']:.3f}s)"
        else:
            reason2 = f"Plano de maior movimento distinto (shot #{second['shot_idx']}, {second['duration']:.3f}s, motion={second['motion_score']:.4f})"
        targets.append({
            "label": "zoom_04_critical_shot_2",
            "reason": reason2,
            "start_s": second["start"],
            "end_s": second["end"],
        })
    else:
        # Cena única: escolhe até 2 janelas distintas de 1.5 s de maior movimento
        ranked = sorted(window_motion, key=lambda w: w["motion_score"], reverse=True)
        picked: list[dict[str, Any]] = []
        for w in ranked:
            if all(abs(w["start_s"] - p["start_s"]) >= 1.0 for p in picked):
                picked.append(w)
            if len(picked) >= 2:
                break
        if not picked:
            mid = max(0.0, duration_s / 2.0 - 0.75)
            picked = [{"start_s": mid, "end_s": min(duration_s, mid + 1.5), "motion_score": 0.0}]
        if len(picked) == 1:
            end_alt = max(0.0, duration_s - 1.5)
            picked.append({"start_s": end_alt, "end_s": duration_s, "motion_score": 0.0})

        targets.append({
            "label": "zoom_03_critical_shot_1",
            "reason": f"Janela de maior movimento (cena única, motion={picked[0]['motion_score']:.4f})",
            "start_s": round(picked[0]["start_s"], 4),
            "end_s": round(picked[0]["end_s"], 4),
        })
        targets.append({
            "label": "zoom_04_critical_shot_2",
            "reason": f"2ª janela de maior movimento (cena única, motion={picked[1]['motion_score']:.4f})",
            "start_s": round(picked[1]["start_s"], 4),
            "end_s": round(picked[1]["end_s"], 4),
        })

    # Garante duração mínima válida dentro do vídeo
    for t in targets:
        t["start_s"] = max(0.0, min(t["start_s"], max(0.0, duration_s - 0.05)))
        t["end_s"] = max(min(duration_s, t["start_s"] + 0.25), min(duration_s, t["end_s"]))
    return targets


def segment_stats(shots: list[dict[str, Any]], cut_times: list[float], duration_s: float) -> dict[str, Any]:
    hook_end = min(3.0, duration_s)
    end_start = max(0.0, duration_s - 3.0)

    def summarize(a: float, b: float) -> dict[str, Any]:
        span = max(0.0, b - a)
        cuts_in = [t for t in cut_times if a < t < b]
        overlapping = [max(0.0, min(s["end"], b) - max(s["start"], a)) for s in shots if s["end"] > a and s["start"] < b]
        return {
            "range_s": [round(a, 3), round(b, 3)],
            "span_s": round(span, 3),
            "cuts": len(cuts_in),
            "cuts_per_min": round((len(cuts_in) / span) * 60.0, 2) if span > 0 else 0.0,
            "avg_overlapping_shot_s": round(float(sum(overlapping) / len(overlapping)), 3) if overlapping else 0.0,
        }

    return {
        "hook_0_3s": summarize(0.0, hook_end),
        "middle": summarize(hook_end, end_start) if end_start > hook_end else summarize(0.0, duration_s),
        "ending_last_3s": summarize(end_start, duration_s),
    }


def extract_wav(video_path: Path, wav_path: Path) -> bool:
    cmd = [
        "ffmpeg", "-y", "-v", "error", "-i", str(video_path),
        "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav_path),
    ]
    res = run_cmd(cmd, check=False)
    return res.returncode == 0 and wav_path.exists() and wav_path.stat().st_size > 100


def compute_pauses_and_alignment(segments: list[dict[str, Any]], cut_times_s: list[float]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    words: list[dict[str, Any]] = []
    for seg in segments:
        words.extend(seg.get("words", []))
    pauses: list[dict[str, Any]] = []
    for i in range(len(words) - 1):
        gap = float(words[i + 1]["start"]) - float(words[i]["end"])
        if gap > 0.3:
            pauses.append({
                "start_s": round(float(words[i]["end"]), 3),
                "end_s": round(float(words[i + 1]["start"]), 3),
                "duration_s": round(gap, 3),
                "after_word": words[i].get("word", ""),
                "before_word": words[i + 1].get("word", ""),
            })

    boundaries = sorted({round(float(p["start_s"]), 3) for p in pauses} | {round(float(p["end_s"]), 3) for p in pauses})
    alignments = []
    within_150 = 0
    for ct in cut_times_s:
        if boundaries:
            nearest = min(boundaries, key=lambda b: abs(b - ct))
            delta_ms = round((ct - nearest) * 1000.0, 1)
            if abs(delta_ms) <= 150.0:
                within_150 += 1
            alignments.append({"cut_s": ct, "nearest_pause_edge_s": nearest, "delta_ms": delta_ms})
    n_cuts = len(cut_times_s)
    return pauses, {
        "total_cuts": n_cuts,
        "cuts_near_pause_within_150ms": within_150,
        "pct_within_150ms": round((within_150 / n_cuts) * 100.0, 1) if n_cuts else 0.0,
        "details": alignments,
    }


def run_transcription(wav_path: Path, model_name: str, cut_times_s: list[float], out_json: Path, out_srt: Path) -> tuple[dict[str, Any] | None, str | None]:
    engine = None
    segments: list[dict[str, Any]] = []
    language = None
    full_text = ""

    if module_available("faster_whisper"):
        from faster_whisper import WhisperModel

        engine = f"faster-whisper ({model_name})"
        model = WhisperModel(model_name, device="cpu", compute_type="int8")
        segs, info = model.transcribe(str(wav_path), word_timestamps=True)
        language = getattr(info, "language", None)
        texts = []
        for idx, seg in enumerate(segs, start=1):
            w_list = [
                {"word": w.word.strip(), "start": round(float(w.start), 3), "end": round(float(w.end), 3)}
                for w in (seg.words or [])
            ]
            t_clean = seg.text.strip()
            texts.append(t_clean)
            segments.append({
                "id": idx,
                "start": round(float(seg.start), 3),
                "end": round(float(seg.end), 3),
                "text": t_clean,
                "words": w_list,
            })
        full_text = " ".join(texts).strip()
    elif module_available("whisper"):
        import whisper

        engine = f"openai-whisper ({model_name})"
        model = whisper.load_model(model_name)
        result = model.transcribe(str(wav_path), word_timestamps=True, fp16=False)
        language = result.get("language")
        full_text = (result.get("text") or "").strip()
        for idx, seg in enumerate(result.get("segments", []), start=1):
            w_list = [
                {
                    "word": w.get("word", "").strip(),
                    "start": round(float(w.get("start", 0.0)), 3),
                    "end": round(float(w.get("end", 0.0)), 3),
                }
                for w in seg.get("words", [])
            ]
            segments.append({
                "id": idx,
                "start": round(float(seg["start"]), 3),
                "end": round(float(seg["end"]), 3),
                "text": seg["text"].strip(),
                "words": w_list,
            })
    else:
        return None, "Nenhum motor de transcrição instalado (faster-whisper ou openai-whisper)."

    pauses, pause_align = compute_pauses_and_alignment(segments, cut_times_s)
    srt_lines = [
        f"{seg['id']}\n{fmt_srt_ts(seg['start'])} --> {fmt_srt_ts(seg['end'])}\n{seg['text']}\n"
        for seg in segments
    ]
    payload = {
        "engine": engine,
        "language": language,
        "text": full_text,
        "word_count": len(full_text.split()) if full_text else 0,
        "pauses_over_0_3s": pauses,
        "pause_vs_cut_alignment": pause_align,
        "segments": segments,
    }
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    out_srt.write_text("\n".join(srt_lines), encoding="utf-8")
    return payload, None


def analyze_audio(
    wav_path: Path,
    cut_times_s: list[float],
    transcript_data: dict[str, Any] | None,
    out_json: Path,
) -> tuple[dict[str, Any], str | None]:
    warning = None
    payload: dict[str, Any] = {
        "has_signal": False,
        "pauses_over_0_3s": transcript_data.get("pauses_over_0_3s", []) if transcript_data else [],
        "pause_vs_cut_alignment": transcript_data.get("pause_vs_cut_alignment", {}) if transcript_data else {},
        "cuts_vs_beats": {},
    }

    if not module_available("librosa"):
        warning = "librosa não instalado; análise de BPM/batidas ignorada."
        out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload, warning

    import librosa
    import numpy as np

    y, sr = librosa.load(str(wav_path), sr=None, mono=True)
    duration = float(len(y) / sr) if sr else 0.0
    if duration <= 0.05 or float(np.max(np.abs(y))) < 1e-6:
        payload["duration_s"] = round(duration, 4)
        out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload, None

    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    bpm = float(np.asarray(tempo).reshape(-1)[0]) if np.size(tempo) else 0.0
    beat_times = [round(float(t), 4) for t in librosa.frames_to_time(beat_frames, sr=sr)]
    onset_frames = librosa.onset.onset_detect(y=y, sr=sr)
    onset_times = [round(float(t), 4) for t in librosa.frames_to_time(onset_frames, sr=sr)]

    rms = librosa.feature.rms(y=y)[0]
    rms_times = librosa.frames_to_time(np.arange(len(rms)), sr=sr)
    rms_db = librosa.amplitude_to_db(rms + 1e-9, ref=np.max(rms) + 1e-9)

    peak_indices = [
        i for i in range(1, len(rms) - 1)
        if rms[i] >= rms[i - 1] and rms[i] >= rms[i + 1] and rms_db[i] > -12.0
    ]
    peak_indices.sort(key=lambda i: rms[i], reverse=True)
    selected_peaks: list[dict[str, float]] = []
    for idx in peak_indices:
        t = float(rms_times[idx])
        if all(abs(t - p["time_s"]) >= 0.3 for p in selected_peaks):
            selected_peaks.append({"time_s": round(t, 4), "rel_db": round(float(rms_db[idx]), 2)})
        if len(selected_peaks) >= 15:
            break
    selected_peaks.sort(key=lambda p: p["time_s"])

    alignments = []
    within_100 = 0
    within_150 = 0
    for ct in cut_times_s:
        if beat_times:
            nearest = min(beat_times, key=lambda bt: abs(bt - ct))
            delta_ms = round((ct - nearest) * 1000.0, 1)
            if abs(delta_ms) <= 100.0:
                within_100 += 1
            if abs(delta_ms) <= 150.0:
                within_150 += 1
            alignments.append({"cut_s": ct, "nearest_beat_s": nearest, "delta_ms": delta_ms})

    n_cuts = len(cut_times_s)
    payload.update({
        "has_signal": True,
        "duration_s": round(duration, 4),
        "sample_rate": int(sr),
        "bpm_estimate": round(bpm, 2),
        "beat_count": len(beat_times),
        "beat_times_s": beat_times,
        "onset_count": len(onset_times),
        "onset_times_s": onset_times[:200],
        "rms_mean_db": round(float(np.mean(rms_db)), 2),
        "rms_peaks": selected_peaks,
        "cuts_vs_beats": {
            "total_cuts": n_cuts,
            "aligned_within_100ms": within_100,
            "aligned_within_150ms": within_150,
            "pct_within_100ms": round((within_100 / n_cuts) * 100.0, 1) if n_cuts else 0.0,
            "pct_within_150ms": round((within_150 / n_cuts) * 100.0, 1) if n_cuts else 0.0,
            "details": alignments,
        },
    })
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload, warning


def run_ocr_on_shots(video_path: Path, shots: list[dict[str, Any]], fps: float, out_json: Path) -> tuple[dict[str, Any], str | None]:
    import cv2

    if shutil.which("tesseract") is None:
        empty = {"engine": None, "sampled_frames": 0, "unique_text_events": 0, "events": []}
        out_json.write_text(json.dumps(empty, indent=2), encoding="utf-8")
        return empty, "tesseract não instalado; OCR pulado."

    chosen: set[int] = set()
    for sc in shots:
        sf = int(sc["start_frame"])
        ef = int(sc["end_frame"])
        chosen.add(sf)
        chosen.add((sf + ef) // 2)
    chosen_sorted = sorted(chosen)

    cap = cv2.VideoCapture(str(video_path))
    events: list[dict[str, Any]] = []
    last_norm = ""
    with tempfile.TemporaryDirectory() as tmpd:
        tmp_png = Path(tmpd) / "frame.png"
        frame_pos = 0
        target_set = set(chosen_sorted)
        while True:
            ok, bgr = cap.read()
            if not ok:
                break
            frame_pos += 1
            if frame_pos not in target_set:
                continue
            cv2.imwrite(str(tmp_png), bgr)
            res = run_cmd(["tesseract", str(tmp_png), "stdout", "-l", "por+eng", "--psm", "6"], check=False)
            text = "\n".join(line.strip() for line in res.stdout.splitlines() if line.strip())
            norm = re.sub(r"\s+", " ", text).lower()
            if text and norm != last_norm:
                last_norm = norm
                events.append({
                    "frame_idx": frame_pos,
                    "timestamp_s": round((frame_pos - 1) / fps, 4) if fps > 0 else 0.0,
                    "text": text,
                })
    cap.release()

    payload = {
        "engine": "tesseract (por+eng, --psm 6)",
        "sampled_frames": len(chosen_sorted),
        "unique_text_events": len(events),
        "events": events,
    }
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload, None


def verify_png(path: Path) -> bool:
    from PIL import Image

    if not path.exists() or path.stat().st_size == 0:
        return False
    try:
        with Image.open(path) as im:
            im.verify()
        return True
    except Exception:
        return False


def validate_outputs(out_dir: Path, meta: dict[str, Any]) -> tuple[dict[str, bool], list[str]]:
    checks: dict[str, bool] = {}
    failures: list[str] = []

    # 1. meta.json
    meta_ok = (
        (out_dir / "meta.json").exists()
        and meta.get("duration_s", 0) > 0
        and meta.get("fps", 0) > 0
        and meta.get("width", 0) > 0
        and meta.get("height", 0) > 0
        and meta.get("bitrate_bps", -1) >= 0
    )
    checks["meta_json_valid"] = bool(meta_ok)
    if not meta_ok:
        failures.append("meta.json inválido ou faltando duration_s/fps/width/height/bitrate_bps.")

    # 2. cuts.json
    cuts_path = out_dir / "cuts.json"
    cuts_ok = False
    if cuts_path.exists() and cuts_path.stat().st_size > 0:
        cuts = json.loads(cuts_path.read_text(encoding="utf-8"))
        cuts_ok = (
            isinstance(cuts.get("shots"), list)
            and cuts.get("total_shots", 0) >= 1
            and len(cuts["shots"]) == cuts["total_shots"]
        )
    checks["cuts_json_valid"] = cuts_ok
    if not cuts_ok:
        failures.append("cuts.json ausente ou sem lista consistente de planos.")

    # 3. contact_sheets/
    cs_idx = out_dir / "contact_sheets" / "index.json"
    cs_ok = False
    if cs_idx.exists():
        idx = json.loads(cs_idx.read_text(encoding="utf-8"))
        sheets = idx.get("sheets", [])
        cov_end = float(idx.get("coverage_end_s", 0.0))
        c_fps = max(0.5, float(idx.get("fps") or 2.0))
        tol = max(0.6, 1.5 / c_fps)
        all_png_ok = len(sheets) >= 1 and all(verify_png(out_dir / "contact_sheets" / s["file"]) for s in sheets)
        cs_ok = all_png_ok and (cov_end >= float(meta.get("duration_s", 0.0)) - tol)
    checks["contact_sheets_complete"] = cs_ok
    if not cs_ok:
        failures.append("contact_sheets/ incompleto, PNG inválido ou cobertura não alcança o fim do vídeo.")

    # 4. zoom_sheets/ (4 alvos obrigatórios)
    zs_idx = out_dir / "zoom_sheets" / "index.json"
    zs_ok = False
    expected_labels = {
        "zoom_01_hook_0_3s",
        "zoom_02_ending_last_3s",
        "zoom_03_critical_shot_1",
        "zoom_04_critical_shot_2",
    }
    if zs_idx.exists():
        zidx = json.loads(zs_idx.read_text(encoding="utf-8"))
        targets = zidx.get("targets", [])
        found_labels = {t.get("label") for t in targets}
        pngs_ok = all(
            len(t.get("files", [])) >= 1 and all(verify_png(out_dir / "zoom_sheets" / f) for f in t["files"])
            for t in targets
        )
        zs_ok = expected_labels.issubset(found_labels) and pngs_ok
    checks["zoom_sheets_all_4_targets"] = zs_ok
    if not zs_ok:
        failures.append("zoom_sheets/ não contém todos os 4 alvos críticos com PNGs válidos.")

    # 5. colors.json
    colors_path = out_dir / "colors.json"
    colors_ok = False
    if colors_path.exists() and colors_path.stat().st_size > 0:
        col = json.loads(colors_path.read_text(encoding="utf-8"))
        glob = col.get("global", {})
        scenes = col.get("scenes", [])
        glob_ok = len(glob.get("palette_hex", [])) == 5 and "luminance_mean_0_1" in glob and "contrast_rms" in glob
        scenes_ok = len(scenes) >= 1 and all(
            len(sc.get("palette_hex", [])) == 5 and "luminance_mean_0_1" in sc and "contrast_rms" in sc
            for sc in scenes
        )
        colors_ok = glob_ok and scenes_ok
    checks["colors_json_5hex_per_scene"] = colors_ok
    if not colors_ok:
        failures.append("colors.json inválido ou sem 5 códigos HEX/luminância/contraste por cena.")

    return checks, failures


def process_single_video(video_path: Path, out_dir: Path, args: argparse.Namespace) -> int:
    import cv2
    import numpy as np

    out_dir.mkdir(parents=True, exist_ok=True)
    warnings: list[str] = []

    print(f"[1/7] Metadados (ffprobe): {video_path.name}")
    meta = probe_video(video_path)
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print(f"[2/7] Detecção de cortes (PySceneDetect + fallback FFmpeg)...")
    cap_probe = cv2.VideoCapture(str(video_path))
    total_frames_cv = int(cap_probe.get(cv2.CAP_PROP_FRAME_COUNT))
    cap_probe.release()
    total_frames_ref = meta["nb_frames_ffprobe"] if meta["nb_frames_ffprobe"] > 0 else total_frames_cv
    native_fps = meta["fps"]
    duration_s = meta["duration_s"]

    detector_used, raw_shots, det_warnings = detect_shots(video_path, total_frames_ref, native_fps, duration_s)
    warnings.extend(det_warnings)

    # Taxa das folhas de contato conforme codigo_inha.md: 4 fps (<= 90s) ou 2 fps (> 90s)
    if args.contact_fps == "all":
        contact_fps = native_fps
        contact_mode = "all_frames"
    elif args.contact_fps:
        contact_fps = float(args.contact_fps)
        contact_mode = f"custom_{contact_fps}fps"
    else:
        contact_fps = 4.0 if duration_s <= 90.0 else 2.0
        contact_mode = "auto_4fps_le_90s" if duration_s <= 90.0 else "auto_2fps_gt_90s"

    # Leitura sequencial ÚNICA para métricas de movimento por frame, contact sheets e amostras de cor por cena
    print(f"[3/7] Passagem sequencial: métricas, contact sheets ({contact_fps:g} fps) e cores por cena...")
    contact_target_set = set(sample_indices_for_range(0, max(0, total_frames_ref - 1), native_fps, contact_fps))
    scene_color_targets: dict[int, set[int]] = {}
    for idx_s, (sf, ef, _, _) in enumerate(raw_shots):
        span = max(0, ef - sf)
        picks = sorted({sf - 1 + int(round(p * span)) for p in (0.1, 0.3, 0.5, 0.7, 0.9)})
        scene_color_targets[idx_s] = set(picks)
    all_color_targets = set().union(*scene_color_targets.values()) if scene_color_targets else set()

    if args.keep_all_frames:
        raw_frames_dir = out_dir / "frames"
        if raw_frames_dir.exists():
            shutil.rmtree(raw_frames_dir)
        raw_frames_dir.mkdir(parents=True, exist_ok=True)
    else:
        raw_frames_dir = None

    contact_sampled: list[tuple[int, float, Any]] = []
    scene_rgb_samples: dict[int, list[Any]] = {i: [] for i in range(len(raw_shots))}
    global_rgb_samples: list[Any] = []
    frame_diffs: list[tuple[int, float, float]] = []  # (frame_idx1, ts, diff)
    prev_small = None

    cap = cv2.VideoCapture(str(video_path))
    idx0 = 0
    while True:
        ok, bgr = cap.read()
        if not ok:
            break
        frame_num = idx0 + 1
        ts = idx0 / native_fps if native_fps > 0 else 0.0

        small_rgb = cv2.cvtColor(cv2.resize(bgr, (96, 96), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB).astype(np.float32)
        diff = 0.0 if prev_small is None else float(np.abs(small_rgb - prev_small).mean() / 255.0)
        prev_small = small_rgb
        frame_diffs.append((frame_num, ts, diff))

        if raw_frames_dir is not None:
            cv2.imwrite(str(raw_frames_dir / f"{frame_num:06d}.png"), bgr)

        need_contact = idx0 in contact_target_set
        need_color = idx0 in all_color_targets
        if need_contact or need_color:
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            if need_contact:
                # Reduz já na memória para não estourar RAM em vídeos longos
                h, w = rgb.shape[:2]
                scale = min(args.cell_size / max(w, h), 1.0)
                nw, nh = max(64, int(round(w * scale))), max(64, int(round(h * scale)))
                thumb = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_AREA)
                contact_sampled.append((frame_num, ts, thumb))
            if need_color:
                c_thumb = cv2.resize(rgb, (160, 160), interpolation=cv2.INTER_AREA)
                for s_i, target_set in scene_color_targets.items():
                    if idx0 in target_set:
                        scene_rgb_samples[s_i].append(c_thumb)
                if len(global_rgb_samples) < 40:
                    global_rgb_samples.append(c_thumb)
        idx0 += 1
    cap.release()

    actual_frames = idx0
    if actual_frames == 0:
        raise RuntimeError(f"OpenCV não conseguiu ler nenhum frame de {video_path}")

    # Garante último frame lido no contact sheet mesmo se nb_frames ffprobe diferir levemente
    if not contact_sampled or contact_sampled[-1][0] != actual_frames:
        cap_last = cv2.VideoCapture(str(video_path))
        cap_last.set(cv2.CAP_PROP_POS_FRAMES, max(0, actual_frames - 1))
        ok_last, bgr_last = cap_last.read()
        cap_last.release()
        if ok_last:
            rgb_last = cv2.cvtColor(bgr_last, cv2.COLOR_BGR2RGB)
            h, w = rgb_last.shape[:2]
            scale = min(args.cell_size / max(w, h), 1.0)
            nw, nh = max(64, int(round(w * scale))), max(64, int(round(h * scale)))
            contact_sampled.append((actual_frames, (actual_frames - 1) / native_fps if native_fps > 0 else 0.0, cv2.resize(rgb_last, (nw, nh), interpolation=cv2.INTER_AREA)))

    meta["actual_frames_decoded"] = actual_frames
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # Monta métricas de cortes/planos com motion_score
    shots: list[dict[str, Any]] = []
    for i, (sf, ef, ss, es) in enumerate(raw_shots, start=1):
        sf_clamped = max(1, min(sf, actual_frames))
        ef_clamped = max(sf_clamped, min(ef, actual_frames))
        # Ignora o 1º frame de cada plano no cálculo de motion (evita contar o próprio corte)
        inner_diffs = [d for fn, _, d in frame_diffs if sf_clamped < fn <= ef_clamped]
        if not inner_diffs:
            inner_diffs = [d for fn, _, d in frame_diffs if sf_clamped <= fn <= ef_clamped]
        motion_score = float(np.mean(inner_diffs)) if inner_diffs else 0.0
        shots.append({
            "shot_idx": i,
            "start_frame": sf_clamped,
            "end_frame": ef_clamped,
            "start": round(ss, 4),
            "end": round(es, 4),
            "duration": round(max(0.0, es - ss), 4),
            "motion_score": round(motion_score, 4),
        })

    cut_times = [s["start"] for s in shots[1:]]
    durations = [s["duration"] for s in shots]
    total_cuts = len(cut_times)
    total_shots = len(shots)
    cuts_data = {
        "detector": detector_used,
        "duration_s": duration_s,
        "total_cuts": total_cuts,
        "total_shots": total_shots,
        "cuts_per_min": round((total_cuts / duration_s) * 60.0, 2) if duration_s > 0 else 0.0,
        "shots_per_min": round((total_shots / duration_s) * 60.0, 2) if duration_s > 0 else 0.0,
        "shot_duration_mean_s": round(float(statistics.mean(durations)), 3),
        "shot_duration_median_s": round(float(statistics.median(durations)), 3),
        "shot_duration_min_s": round(float(min(durations)), 3),
        "shot_duration_max_s": round(float(max(durations)), 3),
        "cut_times_s": [round(t, 4) for t in cut_times],
        "segments": segment_stats(shots, cut_times, duration_s),
        "shots": shots,
    }
    (out_dir / "cuts.json").write_text(json.dumps(cuts_data, indent=2), encoding="utf-8")

    # Contact sheets 4x4 (Pillow)
    cs_dir = out_dir / "contact_sheets"
    cs_sheets = build_grids_pillow(contact_sampled, cs_dir, "sheet", cell_max_side=args.cell_size)
    cs_index = {
        "fps": round(contact_fps, 4),
        "mode": contact_mode,
        "grid": "4x4",
        "renderer": "Pillow",
        "total_frames_sampled": len(contact_sampled),
        "total_native_frames": actual_frames,
        "coverage_start_s": round(float(contact_sampled[0][1]), 4) if contact_sampled else 0.0,
        "coverage_end_s": round(float(contact_sampled[-1][1]), 4) if contact_sampled else 0.0,
        "sheets": cs_sheets,
    }
    (cs_dir / "index.json").write_text(json.dumps(cs_index, indent=2), encoding="utf-8")

    # Zoom em alta taxa (10-15 fps) nos 4 trechos críticos
    effective_zoom_fps = min(float(args.zoom_fps), native_fps) if native_fps > 0 else float(args.zoom_fps)
    print(f"[4/7] Zoom em alta taxa ({effective_zoom_fps:g} fps) nos 4 trechos críticos...")
    # Janelas de movimento caso seja cena única
    window_motion: list[dict[str, Any]] = []
    win_len = max(1, int(round(1.5 * native_fps))) if native_fps > 0 else 30
    step_w = max(1, win_len // 2)
    for start_f in range(0, max(1, len(frame_diffs) - win_len + 1), step_w):
        chunk = frame_diffs[start_f + 1 : start_f + win_len]
        if chunk:
            window_motion.append({
                "start_s": frame_diffs[start_f][1],
                "end_s": frame_diffs[min(len(frame_diffs) - 1, start_f + win_len - 1)][1],
                "motion_score": float(np.mean([d for _, _, d in chunk])),
            })

    zoom_targets = choose_zoom_targets(shots, duration_s, window_motion)
    target_indices_map: dict[str, set[int]] = {}
    for t in zoom_targets:
        s0 = max(0, int(math.floor(t["start_s"] * native_fps)))
        e0 = min(actual_frames - 1, int(math.ceil(t["end_s"] * native_fps)))
        if e0 < s0:
            e0 = s0
        target_indices_map[t["label"]] = set(sample_indices_for_range(s0, e0, native_fps, effective_zoom_fps))

    union_zoom_indices = set().union(*target_indices_map.values()) if target_indices_map else set()
    zoom_buffers: dict[str, list[tuple[int, float, Any]]] = {t["label"]: [] for t in zoom_targets}

    cap_z = cv2.VideoCapture(str(video_path))
    z_idx0 = 0
    while True:
        ok, bgr = cap_z.read()
        if not ok:
            break
        if z_idx0 in union_zoom_indices:
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            h, w = rgb.shape[:2]
            scale = min(args.cell_size / max(w, h), 1.0)
            nw, nh = max(64, int(round(w * scale))), max(64, int(round(h * scale)))
            thumb = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_AREA)
            ts = z_idx0 / native_fps if native_fps > 0 else 0.0
            for label, idxs in target_indices_map.items():
                if z_idx0 in idxs:
                    zoom_buffers[label].append((z_idx0 + 1, ts, thumb))
        z_idx0 += 1
    cap_z.release()

    zs_dir = out_dir / "zoom_sheets"
    if zs_dir.exists():
        shutil.rmtree(zs_dir)
    zs_dir.mkdir(parents=True, exist_ok=True)
    zoom_index_targets: list[dict[str, Any]] = []
    total_zoom_sheet_files = 0
    for t in zoom_targets:
        buf = zoom_buffers[t["label"]]
        z_sheets = build_grids_pillow(buf, zs_dir, t["label"], cell_max_side=args.cell_size, clean_dir=False)
        files = [s["file"] for s in z_sheets]
        total_zoom_sheet_files += len(files)
        zoom_index_targets.append({
            **t,
            "fps": round(effective_zoom_fps, 4),
            "frame_count": len(buf),
            "files": files,
            "sheets": z_sheets,
        })
    (zs_dir / "index.json").write_text(json.dumps({
        "requested_zoom_fps": args.zoom_fps,
        "effective_zoom_fps": round(effective_zoom_fps, 4),
        "total_zoom_sheet_files": total_zoom_sheet_files,
        "targets": zoom_index_targets,
    }, indent=2), encoding="utf-8")

    # Paleta HEX, luminância e contraste por cena e global
    print(f"[5/7] Extraindo paleta (5 HEX), luminância e contraste -> colors.json...")
    scenes_colors = []
    for i, sc in enumerate(shots):
        stats = analyze_palette_and_light(scene_rgb_samples.get(i, []))
        scenes_colors.append({
            "shot_idx": sc["shot_idx"],
            "start": sc["start"],
            "end": sc["end"],
            **stats,
        })
    colors_data = {
        "method": "Pillow Image.Quantize.MEDIANCUT (5 colors) + Rec.709 luminance",
        "global": analyze_palette_and_light(global_rgb_samples),
        "scenes": scenes_colors,
    }
    (out_dir / "colors.json").write_text(json.dumps(colors_data, indent=2), encoding="utf-8")

    # OCR (opcional se tesseract estiver ausente ou --skip-ocr)
    ocr_data: dict[str, Any] = {"engine": None, "sampled_frames": 0, "unique_text_events": 0, "events": []}
    if not args.skip_ocr:
        print(f"[6/7] OCR (Tesseract por+eng)...")
        ocr_data, ocr_warn = run_ocr_on_shots(video_path, shots, native_fps, out_dir / "ocr.json")
        if ocr_warn:
            warnings.append(ocr_warn)
    else:
        (out_dir / "ocr.json").write_text(json.dumps(ocr_data, indent=2), encoding="utf-8")

    # Áudio + transcrição (pausas > 0.3 s)
    transcript_data: dict[str, Any] | None = None
    audio_data: dict[str, Any] = {"has_signal": False, "pauses_over_0_3s": [], "cuts_vs_beats": {}}
    wav_path = out_dir / "audio_16k.wav"
    if meta["has_audio"] and extract_wav(video_path, wav_path):
        print(f"[7/7] Áudio / pausas > 0.3 s (whisper={not args.skip_whisper})...")
        if not args.skip_whisper:
            transcript_data, tr_warn = run_transcription(
                wav_path, args.whisper_model, cut_times, out_dir / "transcript.json", out_dir / "transcript.srt"
            )
            if tr_warn:
                warnings.append(tr_warn)
        else:
            warnings.append("Transcrição pulada (--skip-whisper).")
        audio_data, aud_warn = analyze_audio(wav_path, cut_times, transcript_data, out_dir / "audio.json")
        if aud_warn:
            warnings.append(aud_warn)
    else:
        warnings.append("Vídeo sem stream de áudio ou falha ao extrair WAV.")
        (out_dir / "audio.json").write_text(json.dumps(audio_data, indent=2), encoding="utf-8")

    # Validação rígida de saídas obrigatórias
    checks, failures = validate_outputs(out_dir, meta)
    status = "OK" if not failures else "FAILED"

    rule_zero = {
        "status": status,
        "mandatory_checks": checks,
        "failures": failures,
        "regra_zero": {
            "source_video": meta["source_path"],
            "duration_s": meta["duration_s"],
            "resolution": f"{meta['width']}x{meta['height']}",
            "fps_native": meta["fps"],
            "r_frame_rate": meta["r_frame_rate"],
            "bitrate_kbps": meta["bitrate_kbps"],
            "total_cuts_detected": cuts_data["total_cuts"],
            "total_shots": cuts_data["total_shots"],
            "shots_per_min": cuts_data["shots_per_min"],
            "shot_duration_mean_s": cuts_data["shot_duration_mean_s"],
            "shot_duration_median_s": cuts_data["shot_duration_median_s"],
            "shot_duration_min_s": cuts_data["shot_duration_min_s"],
            "shot_duration_max_s": cuts_data["shot_duration_max_s"],
            "contact_sheets_count": len(cs_sheets),
            "contact_sheets_fps": round(contact_fps, 4),
            "zoom_targets_count": len(zoom_index_targets),
            "zoom_sheet_files_count": total_zoom_sheet_files,
            "zoom_fps": round(effective_zoom_fps, 4),
            "raw_frames_saved": bool(raw_frames_dir is not None),
            "warnings_or_gaps": warnings,
        },
    }
    (out_dir / "rule_zero_summary.json").write_text(json.dumps(rule_zero, ensure_ascii=False, indent=2), encoding="utf-8")

    # style_metrics.json (Etapa 3)
    style_metrics = {
        "video": {
            "duration_s": meta["duration_s"],
            "width": meta["width"],
            "height": meta["height"],
            "fps": meta["fps"],
            "bitrate_kbps": meta["bitrate_kbps"],
        },
        "pacing": {
            "total_cuts": cuts_data["total_cuts"],
            "cuts_per_min": cuts_data["cuts_per_min"],
            "shots_per_min": cuts_data["shots_per_min"],
            "mean_s": cuts_data["shot_duration_mean_s"],
            "median_s": cuts_data["shot_duration_median_s"],
            "min_s": cuts_data["shot_duration_min_s"],
            "max_s": cuts_data["shot_duration_max_s"],
            "segments": cuts_data["segments"],
        },
        "color_and_light": colors_data,
        "audio": {
            "bpm_estimate": audio_data.get("bpm_estimate"),
            "cuts_vs_beats": audio_data.get("cuts_vs_beats"),
            "pauses_over_0_3s_count": len(audio_data.get("pauses_over_0_3s", [])),
            "pause_vs_cut_alignment": audio_data.get("pause_vs_cut_alignment"),
        },
        "ocr_events_count": ocr_data.get("unique_text_events", 0),
    }
    (out_dir / "style_metrics.json").write_text(json.dumps(style_metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    # report.md alinhado aos 5 eixos de codigo_inha.md
    cs_checklist = "\n".join(
        f"- [ ] `contact_sheets/{s['file']}` — frames {s['start_frame']}–{s['end_frame']} ({s['start_s']:.3f}s–{s['end_s']:.3f}s)"
        for s in cs_sheets
    )
    zs_checklist = "\n".join(
        f"- [ ] `{t['label']}` ({t['reason']}) — {t['start_s']:.3f}s–{t['end_s']:.3f}s — arquivos: {', '.join(f'`zoom_sheets/{f}`' for f in t['files'])}"
        for t in zoom_index_targets
    )
    glob_hex = ", ".join(f"`{c['hex']}` ({c['pct']}%)" for c in colors_data["global"]["palette_hex"])
    scenes_rows = "\n".join(
        f"| {s['shot_idx']} | {s['start_frame']}–{s['end_frame']} | {s['start']:.3f}s–{s['end']:.3f}s | {s['duration']:.3f}s | {s['motion_score']:.4f} | "
        + ", ".join(c["hex"] for c in colors_data["scenes"][idx]["palette_hex"])
        + " |"
        for idx, s in enumerate(shots)
    )
    warn_md = "\n".join(f"- {w}" for w in warnings) if warnings else "- Nenhum aviso."

    report_md = f"""# Análise de Estilo (codigo_inha.md) — {out_dir.name}

## Regra Zero (Comprovado por Arquivos Locais)
- **Status de validação:** `{status}`
- **Duração / Resolução / FPS nativo / Bitrate:** {meta['duration_s']}s | {meta['width']}×{meta['height']} | {meta['fps']} fps (`{meta['r_frame_rate']}`) | {meta['bitrate_kbps']} kbps
- **Cortes / Planos detectados:** {cuts_data['total_cuts']} cortes / {cuts_data['total_shots']} planos ({detector_used})
- **Ritmo:** {cuts_data['shots_per_min']} planos/min | média {cuts_data['shot_duration_mean_s']}s | mediana {cuts_data['shot_duration_median_s']}s | min {cuts_data['shot_duration_min_s']}s | max {cuts_data['shot_duration_max_s']}s
- **Folhas de contato 4×4:** {len(cs_sheets)} arquivo(s) a {contact_fps:g} fps (`{contact_mode}`)
- **Zoom sheets (alta taxa):** {total_zoom_sheet_files} arquivo(s) cobrindo 4 pontos críticos a {effective_zoom_fps:g} fps
- **Paleta global (5 HEX):** {glob_hex} | Luminância: {colors_data['global']['luminance_mean_0_1']} | Contraste RMS: {colors_data['global']['contrast_rms']} | Temp: `{colors_data['global']['temperature']}`
- **Avisos / lacunas:**
{warn_md}

## Checklist de Inspeção Visual (NÃO concluir antes de abrir)
### Folhas de contato (`contact_sheets/`)
{cs_checklist}

### Trechos de zoom (`zoom_sheets/`)
{zs_checklist}

## Mapa de Planos & Paleta HEX
| Plano | Frames | Tempo | Duração | Movimento | Top 5 HEX |
| --- | --- | --- | --- | --- | --- |
{scenes_rows}

## Os 5 Eixos (preencher após abrir os grids)
### 1. Estilo de edição
_(cortes, overlays, filtros, legendas, posição exata, animações de texto, gags gráficas)_

### 2. Movimentação e expressão do personagem
_(rig rígido vs articulado, dedos, lip-sync, gestos, squash & stretch, repouso vs picos)_

### 3. Movimentação de câmera
_(enquadramentos, fixa vs zoom/pan/shake/dolly, curva linear vs ease-out, bokeh/DoF)_

### 4. Ritmo: velocidade e cortes
- Gancho (0–3 s): {cuts_data['segments']['hook_0_3s']['cuts']} corte(s), {cuts_data['segments']['hook_0_3s']['cuts_per_min']} cortes/min
- Meio: {cuts_data['segments']['middle']['cuts']} corte(s), {cuts_data['segments']['middle']['cuts_per_min']} cortes/min
- Final (últimos 3 s): {cuts_data['segments']['ending_last_3s']['cuts']} corte(s), {cuts_data['segments']['ending_last_3s']['cuts_per_min']} cortes/min
- Pausas > 0.3 s: {len(audio_data.get('pauses_over_0_3s', []))} | BPM estimado: {audio_data.get('bpm_estimate', 0)}

### 5. Cores e iluminação
_(usar os HEX reais de `colors.json`, direção/temperatura da luz, suavidade de sombra, recorte, variações por cena)_
"""
    (out_dir / "report.md").write_text(report_md, encoding="utf-8")

    print("\n=== REGRA ZERO SUMMARY ===")
    print(json.dumps(rule_zero, ensure_ascii=False, indent=2))
    print(f"Saída em: {out_dir}")
    if failures:
        print("ERRO: validação obrigatória falhou!", file=sys.stderr)
        return 2
    return 0


def collect_targets(target: str) -> list[Path | str]:
    if is_url(target):
        return [target]
    p = Path(target).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"Caminho não encontrado: {p}")
    if p.is_dir():
        videos = sorted(f for f in p.iterdir() if f.is_file() and f.suffix.lower() in VIDEO_EXTS)
        if not videos:
            raise FileNotFoundError(f"Nenhum vídeo encontrado no diretório: {p}")
        return videos
    return [p]


def main() -> int:
    parser = argparse.ArgumentParser(description="Analisador frame a frame travado na Regra Zero (codigo_inha.md).")
    parser.add_argument("target", nargs="?", help="Arquivo de vídeo, pasta (ex.: ./referencias/) ou URL.")
    parser.add_argument("--check-env", action="store_true", help="Verifica dependências obrigatórias e opcionais em JSON.")
    parser.add_argument("--name", help="Nome da pasta de saída (quando houver apenas 1 vídeo).")
    parser.add_argument("--out-dir", help="Diretório de saída explícito.")
    parser.add_argument("--contact-fps", help="Override da taxa dos contact sheets (float ou 'all'). Padrão: 4 (<=90s) / 2 (>90s).")
    parser.add_argument("--zoom-fps", type=float, default=12.0, help="Taxa de FPS para zoom nos 4 trechos críticos (10-15 recomendado).")
    parser.add_argument("--whisper-model", default="small", help="Modelo Whisper (tiny, base, small, medium).")
    parser.add_argument("--skip-whisper", action="store_true", help="Pula transcrição.")
    parser.add_argument("--skip-ocr", action="store_true", help="Pula OCR Tesseract.")
    parser.add_argument("--keep-all-frames", action="store_true", help="Também salva 100%% dos frames crus em frames/.")
    parser.add_argument("--cell-size", type=int, default=360, help="Lado máximo (px) de cada quadrinho nos grids 4x4.")
    args = parser.parse_args()

    if args.check_env:
        env = check_env()
        print(json.dumps(env, ensure_ascii=False, indent=2))
        return 0 if env["ok"] else 1

    if not args.target:
        parser.error("Informe um vídeo, pasta ou URL, ou use --check-env.")

    env = check_env()
    if not env["ok"]:
        print(json.dumps(env, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1

    try:
        targets = collect_targets(args.target)
    except Exception as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2

    worst_rc = 0
    for item in targets:
        try:
            if isinstance(item, str):
                slug = sanitize_name(args.name or "downloaded_video")
                out_dir = Path(args.out_dir).resolve() if (args.out_dir and len(targets) == 1) else (DEFAULT_LAB_ANALYSES / slug)
                video_path = download_video(item, out_dir / "source")
            else:
                slug = sanitize_name(args.name if (args.name and len(targets) == 1) else item.stem)
                if args.out_dir:
                    out_dir = Path(args.out_dir).resolve() if len(targets) == 1 else (Path(args.out_dir).resolve() / slug)
                else:
                    out_dir = DEFAULT_LAB_ANALYSES / slug
                video_path = item
            rc = process_single_video(video_path, out_dir, args)
            if rc != 0:
                worst_rc = max(worst_rc, rc)
        except Exception as exc:
            print(f"ERRO ao processar {item}: {exc}", file=sys.stderr)
            worst_rc = 2
    return worst_rc


if __name__ == "__main__":
    raise SystemExit(main())
