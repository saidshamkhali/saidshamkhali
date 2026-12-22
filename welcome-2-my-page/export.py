"""Turn render/frames into looping MP4, WebP and GIF files, and report how clean the loop is.

python welcome-2-my-page/export.py [--formats mp4 webp gif] [--check]
"""
import argparse
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMES = HERE / "render" / "frames"
FPS, LOOP = 30, 120
SOURCE = ["-framerate", str(FPS), "-start_number", "1", "-i", str(FRAMES / "%04d.png")]
RECIPES = {
    # The MP4 holds four passes of the loop, so it plays for 16 seconds.
    "mp4": ["-stream_loop", "3", *SOURCE, "-c:v", "libx264", "-crf", "16", "-preset", "slow",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart"],
    "webp": [*SOURCE, "-vf", "scale=1200:-1:flags=lanczos", "-c:v", "libwebp_anim", "-quality", "82", "-compression_level", "4", "-loop", "0"],
    # GIF delays are whole hundredths of a second: 25 fps is exact, 30 is not. 100 frames, still 4 s.
    "gif": [*SOURCE, "-vf", "fps=25,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=256:"
            "stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", "-loop", "0"],
}


def export(kind):
    target = HERE / f"welcome-2-my-page.{kind}"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *RECIPES[kind], str(target)], check=True)
    return f"{target.name}: {target.stat().st_size / 1e6:.1f} MB"


def check():
    """The jump across the seam should be no bigger than an ordinary step between frames."""
    import numpy as np
    from PIL import Image
    with ThreadPoolExecutor(8) as pool:
        frames = list(pool.map(lambda i: np.asarray(
            Image.open(FRAMES / f"{i:04d}.png").convert("RGB").resize((600, 450)), np.float32), range(1, LOOP + 1)))
    steps = [float(np.abs(frames[i] - frames[(i + 1) % LOOP]).mean()) for i in range(LOOP)]
    dark = [i + 1 for i, f in enumerate(frames) if f.mean() < 20]
    print(f"steps: mean {np.mean(steps):.2f}, max {max(steps):.2f} after frame {int(np.argmax(steps)) + 1}, "
          f"seam {steps[-1]:.2f}; blank frames: {dark or 'none'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--formats", nargs="*", default=list(RECIPES), choices=list(RECIPES))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    missing = [i for i in range(1, LOOP + 1) if not (FRAMES / f"{i:04d}.png").exists()]
    if missing:
        raise SystemExit(f"Missing frames: {missing}")
    if args.check:
        check()
    with ThreadPoolExecutor() as pool:
        for line in pool.map(export, args.formats):
            print(line)
