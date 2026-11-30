"""按窗口找枪声瞬态：python transients_new.py "标签|路径|起点|终点" ..."""
import os
import subprocess
import sys
import wave

WS = os.environ.get("DELTA_CUT_WORKSPACE") or os.getcwd()
sys.path.insert(0, os.path.join(WS, "bin", "py"))
import imageio_ffmpeg  # noqa: E402
import numpy as np  # noqa: E402

FF = imageio_ffmpeg.get_ffmpeg_exe()
TMP = os.path.join(WS, "proj", "render_tmp", "trans2")
SR = 16000
HOP = 0.01


def load(src, start, dur, tag):
    os.makedirs(TMP, exist_ok=True)
    wav = os.path.join(TMP, f"{tag}.wav")
    subprocess.run([FF, "-hide_banner", "-y", "-ss", f"{start:.2f}", "-t", f"{dur:.2f}",
                    "-i", src, "-vn", "-ac", "1", "-ar", str(SR), "-f", "wav", wav],
                   capture_output=True)
    with wave.open(wav, "rb") as w:
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def main():
    for spec in sys.argv[1:]:
        label, path, a, b = spec.split("|")
        a, b = float(a), float(b)
        x = load(path, a, b - a, label.replace(" ", "_"))
        n = int(SR * HOP)
        m = len(x) // n
        if m < 10:
            print(f"{label}: 窗口太短")
            continue
        rms = np.sqrt((x[: m * n].reshape(m, n) ** 2).mean(axis=1))
        base = np.convolve(rms, np.ones(50) / 50, mode="full")[: len(rms)]
        ratio = rms / np.maximum(base, 1e-4)
        t = a + np.arange(len(rms)) * HOP
        idx = np.sort(np.argsort(-(rms * np.clip(ratio, 0, 6)))[:10])
        print(f"\n=== {label}  ({a:.1f}-{b:.1f}s) ===")
        for i in idx:
            print(f"   {t[i]:>7.2f}s  能量 {rms[i]:.3f}  突增 {ratio[i]:.1f}")


if __name__ == "__main__":
    main()
