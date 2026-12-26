# SPDX-License-Identifier: AGPL-3.0-or-later
"""Split the Inter variable fonts by alphabet, so that a page loads only the
letters it shows, and print the @font-face rules for css/admin/00-fonts.css.
Together the parts hold every character of the full fonts, with all their
features.

    python scripts/subset_inter.py <folder with InterVariable.woff2 and -Italic>
"""

import subprocess
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

OUT = Path(__file__).resolve().parent.parent / "app/static/fonts/inter"
FILES = {"normal": "InterVariable", "italic": "InterVariable-Italic"}


def span(*ranges):
    return {c for first, last in ranges for c in range(first, last + 1)}


# The first part that has a character gets it. "latin" also has the signs that
# TS Pro's screens use, so that a page in English needs nothing else.
PARTS = {
    "latin": span((0x00, 0xFF), (0x2000, 0x206F), (0x2190, 0x2193))
    | {0x131, 0x152, 0x153, 0x2BB, 0x2BC, 0x2C6, 0x2DA, 0x2DC, 0x304, 0x308, 0x329, 0x20AC, 0x2122, 0x2197}
    | {0x21B5, 0x2212, 0x2215, 0x2318, 0x25CF, 0x2713, 0x2715, 0xFEFF, 0xFFFD},
    "latin-ext": span((0x100, 0x36F), (0x1D00, 0x1EFF), (0x20A0, 0x20C0), (0x2C60, 0x2C7F), (0xA720, 0xA7FF)),
    "cyrillic": span((0x400, 0x52F), (0x1C80, 0x1C8F), (0x2DE0, 0x2DFF), (0xA640, 0xA69F)),
    "greek": span((0x370, 0x3FF), (0x1F00, 0x1FFF)),
    "signs": span((0x00, 0x10FFFF)),
}


def as_range(codes):
    """ "U+20-7E, U+A0": runs of characters as CSS writes them."""
    runs = []
    for code in sorted(codes):
        if runs and code == runs[-1][1] + 1:
            runs[-1][1] = code
        else:
            runs.append([code, code])
    return ", ".join(f"U+{a:X}" if a == b else f"U+{a:X}-{b:X}" for a, b in runs)


def main(source):
    for style, name in FILES.items():
        full = source / f"{name}.woff2"
        left = set(TTFont(full).getBestCmap())
        for part, wanted in PARTS.items():
            codes, left = left & wanted, left - wanted
            out = OUT / f"{name}-{part}.woff2"
            options = ["--layout-features=*", "--flavor=woff2", f"--output-file={out}"]
            unicodes = f"--unicodes={as_range(codes).replace(' ', '')}"
            subprocess.run([sys.executable, "-m", "fontTools.subset", full, unicodes, *options], check=True)
            print(f"""@font-face {{
  font-family: 'Inter';
  font-style: {style};
  font-weight: 100 900;
  font-display: swap;
  src: url("../../fonts/inter/{out.name}") format("woff2");
  unicode-range: {as_range(codes)};
}}""")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
