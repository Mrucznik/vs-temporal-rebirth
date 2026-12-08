#!/usr/bin/env python3
"""ModDB gallery cuts: docs/site/gallery.py [recordings folder].

ModDB's gallery takes images of at most 2 MB (12 of them). The GIFs that shoot.py leaves next to the recordings carry the
English captions burnt in; this shrinks each one (width, then frame rate, then colours) until it fits, into
<recordings>/moddb/<name>.gif. Not in the repo: ModDB gets them by hand.
"""
import subprocess, sys
from pathlib import Path

# The gallery's order: the mod in one clip, the forms, the drifter, the rituals and the barrier.
CLIPS = ["M1", "M2-ghost", "M2-drifter", "M2-exile", "M2-ban", "D1", "D2", "D4", "M3", "M4", "W9", "M6"]
LIMIT = 2_000_000
# Tried in order until a GIF fits: (width, frames a second, colours).
STEPS = [(640, 15, 256), (560, 15, 200), (560, 12, 160), (480, 12, 128), (480, 10, 96), (400, 10, 96), (400, 8, 64), (360, 8, 64), (320, 8, 48)]


def shrink(src, out):
    for width, fps, colors in STEPS:
        graph = (f"fps={fps},scale={width}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors={colors}:stats_mode=diff[p];"
                 "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-filter_complex", graph, str(out)], check=True)
        if out.stat().st_size <= LIMIT:
            return width, fps, colors
    raise SystemExit(f"{src.name} does not fit in {LIMIT // 1_000_000} MB even at {STEPS[-1]}")


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "Videos/temporal-rebirth")
    out = root / "moddb"
    out.mkdir(exist_ok=True)
    for old in out.glob("*.gif"):
        if old.stem not in CLIPS:
            old.unlink()
    for name in CLIPS:
        src = next((p for p in (root / "modpage" / f"{name}.gif", root / "wiki" / f"{name}.gif") if p.exists()), None)
        if src is None:
            raise SystemExit("missing recording: " + name)
        width, fps, colors = shrink(src, out / f"{name}.gif")
        print(f"{name}: {(out / f'{name}.gif').stat().st_size / 1e6:.2f} MB, {width} px, {fps} fps, {colors} colours")


if __name__ == "__main__":
    main()
