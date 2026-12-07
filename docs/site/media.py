#!/usr/bin/env python3
"""Turns the recorded scenes into web video for the site: docs/site/media.py [recordings folder].

Each clip becomes docs/media/<name>.mp4 (H.264, 960x540, no audio, faststart) and <name>.jpg (its poster).
The recordings are the .mkv files of test/scenes, by default in ~/Videos/temporal-rebirth/{modpage,wiki}.
Their captions (<name>.captions.json, written by shoot.py) go to docs/media/captions.js; the page puts them on the video
in the reader's language. shoot.py writes en and pl; de and ru come from captions-i18n.json, keyed by the English
line (a missing one is named, and the page shows English for it).

docs/site/media.py --captions only rewrites captions.js from the one there, after a change to captions-i18n.json.
"""
import hashlib, json, re, subprocess, sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "media"
LANGS = json.loads((Path(__file__).resolve().parent / "captions-i18n.json").read_text(encoding="utf8"))
# name: (start second, longest length in seconds or None, second of the poster)
CLIPS = {
    "M1": (0, None, 9.5), "M2-drifter": (0, None, 1.5), "M2-exile": (0, None, 1.5),
    "M2-ban": (0, None, 2), "M3": (0, None, 9), "M4": (0, None, 6), "M5": (0, None, 3), "M6": (0, None, 6),
    "D1": (0, None, 5), "D2": (0, None, 2), "D3": (0, None, 4), "D4": (0, None, 4),
    "W1": (0, 16, 10), "W2": (0, None, 5), "W4": (0, None, 6), "W5": (0, None, 6), "W6": (0, None, 5),
    "W7": (0, None, 4), "W9": (0, None, 5), "W10": (0, None, 3), "W11": (0, None, 12),
    "W12": (0, None, 6), "W14": (0, None, 14), "W15": (0, None, 9), "W16": (0, None, 9),
    "W17": (0, None, 9), "W19": (0, None, 4),
}


# Clips whose sound says something (the ritual, a rift, a thrown stone); the page offers to turn it on. The rest are silent.
SOUND = {"M1", "W16", "M6", "D4", "D2"}


def find(root, name):
    for sub in ("modpage", "wiki"):
        for ext in (".mkv", ".mp4"):
            if (p := root / sub / (name + ext)).exists():
                return p
    raise SystemExit("missing recording: " + name)


def main():
    if sys.argv[1:] == ["--captions"]:
        text = (OUT / "captions.js").read_text(encoding="utf8")
        write_captions(json.loads(re.search(r"TR_CAPTIONS = (\{.*?\});\n", text, re.S).group(1)))
        return
    root = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "Videos/temporal-rebirth")
    OUT.mkdir(exist_ok=True)
    captions = {}
    for name, (start, length, poster) in CLIPS.items():
        src = find(root, name)
        if (lines := src.with_name(name + ".captions.json")).exists():
            end = length if length else float("inf")
            captions[name] = [{**c, "at": round(c["at"] - start, 2)} for c in json.loads(lines.read_text(encoding="utf8"))
                              if c["at"] + c["for"] > start and c["at"] - start < end]
        trim = ["-ss", str(start)] + (["-t", str(length)] if length else [])
        sound = ["-c:a", "aac", "-b:a", "96k", "-af", "loudnorm=I=-20:TP=-2"] if name in SOUND else ["-an"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", *trim, "-i", str(src), *sound, "-vf", "scale=960:540:flags=lanczos,fps=30",
                        "-c:v", "libx264", "-preset", "slow", "-crf", "28", "-pix_fmt", "yuv420p", "-profile:v", "high",
                        "-movflags", "+faststart", str(OUT / (name + ".mp4"))], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(poster), "-i", str(OUT / (name + ".mp4")), "-frames:v", "1",
                        "-q:v", "5", str(OUT / (name + ".jpg"))], check=True)
        print(name, (OUT / (name + ".mp4")).stat().st_size // 1024, "KB")
    write_captions(captions)
    print("total", sum(p.stat().st_size for p in OUT.iterdir()) // 1024, "KB")


def translate(captions):
    """Adds de and ru to each caption from captions-i18n.json."""
    for lines in captions.values():
        for c in lines:
            if (more := LANGS.get(c["en"])) is None:
                print("no de/ru caption for:", c["en"])
            else:
                c.update(more)
    return captions


def write_captions(captions):
    translate(captions)
    # TR_VERSION: a short hash of each clip, added to its address, so a browser holding an older clip fetches the new one
    # instead of playing it under the new captions.
    version = {n: hashlib.sha1((OUT / (n + ".mp4")).read_bytes()).hexdigest()[:8] for n in CLIPS}
    (OUT / "captions.js").write_text("// Made by docs/site/media.py from the captions of the recordings.\nwindow.TR_CAPTIONS = "
                                     + json.dumps(captions, ensure_ascii=False, indent=1) + ";\nwindow.TR_SOUND = "
                                     + json.dumps(sorted(SOUND)) + ";\nwindow.TR_VERSION = "
                                     + json.dumps(version, indent=1) + ";\n", encoding="utf8")


if __name__ == "__main__":
    main()
