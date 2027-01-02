"""Download and split Angry Birds sound effects and missing bird images from YouTube.

Requires yt-dlp and imageio-ffmpeg in the Python environment running this script:
  python -m pip install yt-dlp imageio-ffmpeg
  python others/download_playlist_assets.py

Idempotent rules:
- Bird images already in assets/images/characters.png (red, chuck, bomb) are skipped.
- Any bird image already saved in assets/images/birds/<bird>.png is skipped.
- Each compilation audio track is split on silence into individual 16-bit 44.1 kHz WAV files
  under assets/sounds/birds/, space_birds/, materials/{wood,glass,stone}/, slingshot/, pigs/, and props/.
"""

from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import urllib.request
import wave

import numpy as np

ASSETS = Path(__file__).resolve().parents[1] / "assets"
SOUNDS = ASSETS / "sounds"
BIRD_IMAGES = ASSETS / "images" / "birds"

# Already bundled in assets/images/characters.png — never download again.
ALREADY_IN_ATLAS = {"red", "chuck", "bomb"}

TRACKS = [
    ("01", "nBj3JjYrYgU", "red", True),
    ("02", "MG9gUCm_9rU", "the_blues", True),
    ("03", "t5Iz6ElJtY8", "chuck", True),
    ("04", "Ko9pkDXDQSc", "bomb", True),
    ("05", "6vME8ejq8zU", "matilda", True),
    ("06", "2SdH4GE_A0A", "hal", True),
    ("07", "n0PL8u-4DL4", "terence", True),
    ("08", "G_A2FJAZcCA", "bubbles", True),
    ("09", "fiagKixeCCk", "stella", True),
    ("10", "CkPKWuF4e1U", "mighty_eagle", True),
    ("12", "iavI1HDN3d4", "bad_piggies", False),
    ("13", "VlF7x8gIlB8", "slingshot", False),
    ("14", "aC7WmIg0-jE", "wood_glass_stone", False),
    ("15", "bcSbO_kYG3k", "tnt_props", False),
    ("16", "6ZXIx3ys5Dw", "mighty_feathers_shockwave_wingman", False),
    ("17", "yFsHuwPDhhE", "king_pig", False),
    ("18", "KHN4eBvAPyQ", "space_birds", False),
]


def _read_wav(path: Path) -> tuple[int, np.ndarray]:
    with wave.open(str(path), "rb") as w:
        sr = w.getframerate()
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return sr, pcm.astype(np.float32) / 32768.0


def _write_wav(path: Path, sr: int, samples: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = samples.copy()
    fade = min(len(out) // 2, round(sr * 0.003))
    if fade > 1:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        out[:fade] *= ramp
        out[-fade:] *= ramp[::-1]
    pcm = np.clip(np.round(out * 32767.0), -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def _detect_segments(
    samples: np.ndarray,
    sr: int,
    rms_thresh: float = 0.006,
    bridge_ms: int = 240,
    min_dur_ms: int = 60,
    pad_pre_ms: int = 30,
    pad_post_ms: int = 75,
    t_start: float = 0.0,
    t_end: float | None = None,
) -> list[tuple[int, int]]:
    i0 = max(0, round(t_start * sr))
    i1 = len(samples) if t_end is None else min(len(samples), round(t_end * sr))
    sub = samples[i0:i1]
    hop = sr // 200
    n_frames = len(sub) // hop
    if n_frames == 0:
        return []
    rms = np.sqrt(np.mean(sub[: n_frames * hop].reshape(n_frames, hop) ** 2, axis=1))
    active = np.where(rms > rms_thresh)[0]
    if len(active) == 0:
        return []

    bridge_frames = max(1, round(bridge_ms / 5))
    min_frames = max(1, round(min_dur_ms / 5))
    pre = round(pad_pre_ms * sr / 1000)
    post = round(pad_post_ms * sr / 1000)

    segs: list[tuple[int, int]] = []
    s = prev = int(active[0])
    for idx in active[1:]:
        idx = int(idx)
        if idx - prev > bridge_frames:
            if (prev - s + 1) >= min_frames:
                segs.append((max(i0, i0 + s * hop - pre), min(i1, i0 + (prev + 1) * hop + post)))
            s = idx
        prev = idx
    if (prev - s + 1) >= min_frames:
        segs.append((max(i0, i0 + s * hop - pre), min(i1, i0 + (prev + 1) * hop + post)))

    cleaned: list[tuple[int, int]] = []
    for idx, (a, b) in enumerate(segs):
        if idx > 0 and a < cleaned[-1][1]:
            mid = (a + cleaned[-1][1]) // 2
            cleaned[-1] = (cleaned[-1][0], mid)
            a = mid
        cleaned.append((a, b))
    return cleaned


def _split(raw_wav: Path, dest: Path, prefix: str, labels: list[str] | None = None,
           bridge_ms: int = 240, t_start: float = 0.0, t_end: float | None = None) -> list[Path]:
    sr, samples = _read_wav(raw_wav)
    segs = _detect_segments(samples, sr, bridge_ms=bridge_ms, t_start=t_start, t_end=t_end)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for i, (a, b) in enumerate(segs, 1):
        suffix = f"_{labels[i - 1]}" if labels and i - 1 < len(labels) else ""
        out = dest / f"{prefix}_{i:02d}{suffix}.wav"
        _write_wav(out, sr, samples[a:b])
        written.append(out)
    return written


def main() -> None:
    import imageio_ffmpeg
    import yt_dlp

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    BIRD_IMAGES.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory() as tmp_dir:
        raw_dir = Path(tmp_dir)
        for idx, vid, slug, is_bird in TRACKS:
            wav_path = raw_dir / f"{idx}_{slug}.wav"
            opts = {"quiet": True, "no_warnings": True, "format": "bestaudio/best",
                    "outtmpl": str(raw_dir / f"{idx}_{slug}.%(ext)s")}
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=True)
                downloaded = Path(ydl.prepare_filename(info))
            subprocess.run(
                [ffmpeg, "-y", "-i", str(downloaded), "-ac", "1", "-ar", "44100", "-sample_fmt", "s16", str(wav_path)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )

            if is_bird:
                dest_img = BIRD_IMAGES / f"{slug}.png"
                if slug in ALREADY_IN_ATLAS or dest_img.is_file():
                    print(f"[skip image] {slug}")
                else:
                    for variant in ("maxresdefault.jpg", "sddefault.jpg", "hqdefault.jpg"):
                        tmp_jpg = raw_dir / f"{slug}.jpg"
                        try:
                            urllib.request.urlretrieve(f"https://i.ytimg.com/vi/{vid}/{variant}", tmp_jpg)
                            subprocess.run([ffmpeg, "-y", "-i", str(tmp_jpg), str(dest_img)],
                                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                            print(f"[downloaded image] {dest_img.name}")
                            break
                        except Exception:
                            tmp_jpg.unlink(missing_ok=True)

        for idx, _, slug, is_bird in TRACKS[:10]:
            _split(raw_dir / f"{idx}_{slug}.wav", SOUNDS / "birds" / slug, slug)
        _split(raw_dir / "16_mighty_feathers_shockwave_wingman.wav", SOUNDS / "birds" / "red_mighty_feathers", "red_mighty_feathers", t_end=12.0)
        _split(raw_dir / "16_mighty_feathers_shockwave_wingman.wav", SOUNDS / "birds" / "shockwave_bomb", "shockwave_bomb", t_start=12.0, t_end=15.6)
        _split(raw_dir / "16_mighty_feathers_shockwave_wingman.wav", SOUNDS / "birds" / "wingman", "wingman", t_start=15.6)
        _split(raw_dir / "13_slingshot.wav", SOUNDS / "slingshot", "slingshot", bridge_ms=180)
        _split(raw_dir / "14_wood_glass_stone.wav", SOUNDS / "materials" / "wood", "wood", bridge_ms=180, t_end=18.0)
        _split(raw_dir / "14_wood_glass_stone.wav", SOUNDS / "materials" / "glass", "glass", bridge_ms=180, t_start=18.0, t_end=38.0)
        _split(raw_dir / "14_wood_glass_stone.wav", SOUNDS / "materials" / "stone", "stone", bridge_ms=180, t_start=38.0)
        _split(raw_dir / "12_bad_piggies.wav", SOUNDS / "pigs" / "bad_piggies", "pig", bridge_ms=200)
        _split(raw_dir / "17_king_pig.wav", SOUNDS / "pigs" / "king_pig", "king_pig")
        _split(raw_dir / "15_tnt_props.wav", SOUNDS / "props", "prop", bridge_ms=180)


if __name__ == "__main__":
    main()
