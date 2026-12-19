"""Draws samples/prescription.png (and the copy the web page uses) from the sample text.

    python scripts/make_sample_prescription.py
"""
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from saathi.prescription import SAMPLE_LINES  # noqa: E402


def font(size, bold=False):
    for name in (["DejaVuSans-Bold.ttf"] if bold else ["DejaVuSerif.ttf", "DejaVuSans.ttf"]):
        for base in ("/usr/share/fonts/truetype/dejavu/", ""):
            try:
                return ImageFont.truetype(base + name, size)
            except OSError:
                continue
    return ImageFont.load_default()


def main():
    img = Image.new("RGB", (1240, 1000), "#fffdf7")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 1240, 150], fill="#e8f1f8")
    d.text((60, 35), SAMPLE_LINES[0], fill="#123b5c", font=font(44, bold=True))
    d.text((60, 95), "City Health Clinic, Kollam  ·  Reg. No. KMC 40211", fill="#36586f", font=font(24))
    d.line([60, 230, 1180, 230], fill="#9bb4c7", width=2)
    d.text((60, 175), SAMPLE_LINES[1], fill="#222", font=font(30))
    d.text((900, 175), SAMPLE_LINES[2], fill="#222", font=font(30))
    d.text((60, 260), SAMPLE_LINES[3], fill="#123b5c", font=font(64, bold=True))
    y = 360
    for line in SAMPLE_LINES[4:8]:
        d.text((90, y), line, fill="#1a1a1a", font=font(32))
        y += 80
    d.text((90, y + 30), SAMPLE_LINES[8], fill="#333", font=font(28))
    d.text((60, 900), "SAMPLE FOR DEMO, NOT A REAL PRESCRIPTION", fill="#b3261e", font=font(24, bold=True))
    d.text((860, 900), "Dr. A. Menon", fill="#123b5c", font=font(32))
    out = ROOT / "samples" / "prescription.png"
    out.parent.mkdir(exist_ok=True)
    img.save(out, optimize=True)
    shutil.copy(out, ROOT / "backend" / "web" / "sample-prescription.png")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
