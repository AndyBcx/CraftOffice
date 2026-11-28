#!/usr/bin/env python3
"""CraftOffice's own app icons and names in place of ArtCraft's.

    python3 extra/craftoffice_icons.py <appsrc> <app-id> "<CraftOffice name>"

- every icon under the app's assets/app-icon (PNG at its own size, ICO with the usual sizes, SVG)
  becomes the CraftOffice icon of the app: the window icon, the taskbar/dock and Explorer icon,
  the Windows .exe icon all show it;
- the Windows version resource (build.rs: ProductName, FileDescription) carries the CraftOffice
  name, so the Start menu, the taskbar and Task Manager show it too.
The app ids, file and config names are not touched (settings and files stay where they were).
Also used by linux_deb.py for the menu icons.
"""
import glob
import os
import re
import sys

# id -> (label, background colour) — the colours are the launcher's
ICONS = {
    "wordcraft": ("Wr", (0x3B, 0x6F, 0xD8)),
    "gridcraft": ("Sh", (0x2E, 0x9E, 0x5B)),
    "deckcraft": ("Sl", (0xE0, 0x6A, 0x3B)),
    "designcraft": ("La", (0x1F, 0xA3, 0x9A)),
    "pdfcraft": ("PDF", (0xD6, 0x3C, 0x3C)),
    "photocraft": ("Ph", (0x2D, 0x8C, 0xE0)),
    "vectorcraft": ("Ve", (0xF0, 0x9A, 0x1A)),
    "lightcraft": ("Dr", (0x5B, 0x7C, 0xA8)),
    "filmcraft": ("Vi", (0x8A, 0x5C, 0xD8)),
    "effectcraft": ("Mo", (0xA8, 0x5C, 0xD0)),
    "soundcraft": ("Au", (0x14, 0xA8, 0xB8)),
    "anicraft": ("An", (0xE5, 0x5B, 0x8F)),
    "figcraft": ("Pr", (0xC2, 0x4E, 0x9E)),
    "cadcraft": ("CAD", (0x6B, 0x7A, 0x8F)),
    "craft-anything": ("Wo", (0x3B, 0x6E, 0xF0)),
    "materialcraft": ("Ma", (0x7A, 0x8B, 0x3A)),
    "texturecraft": ("Te", (0x9C, 0x6B, 0x3F)),
    "sketch": ("Sk", (0xE0, 0x5A, 0x8A)),
    "photocalendar": ("Ca", (0x3E, 0x9E, 0x8F)),
}
NAVY = (0x14, 0x21, 0x3D)
GOLD = (0xD4, 0xA5, 0x37)
FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]


def _font(size):
    from PIL import ImageFont
    for f in FONTS:
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default(size)


def render(app_id, size):
    """The icon as a Pillow RGBA image: rounded square in the app's colour, white label,
    the CraftOffice gold bar."""
    from PIL import Image, ImageDraw
    label, col = ICONS.get(app_id, (app_id[:2].title(), NAVY))
    s = max(size, 16) * 4  # drawn large, scaled down: smooth edges
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.22), fill=col + (255,))
    fs = int(s * (0.44 if len(label) <= 2 else 0.32))
    d.text((s / 2, s * 0.47), label, font=_font(fs), fill=(255, 255, 255, 255), anchor="mm")
    d.rounded_rectangle([int(s * 0.28), int(s * 0.78), int(s * 0.72), int(s * 0.83)], radius=int(s * 0.02), fill=GOLD + (255,))
    return im.resize((size, size), Image.LANCZOS)


def svg(app_id):
    label, col = ICONS.get(app_id, (app_id[:2].title(), NAVY))
    fs = 44 if len(label) <= 2 else 32
    c = "#%02x%02x%02x" % col
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">'
            f'<rect width="100" height="100" rx="22" fill="{c}"/>'
            f'<text x="50" y="47" font-family="DejaVu Sans, Arial, sans-serif" font-weight="bold" font-size="{fs}" '
            f'fill="#fff" text-anchor="middle" dominant-baseline="central">{label}</text>'
            f'<rect x="28" y="78" width="44" height="5" rx="2" fill="#d4a537"/></svg>\n')


def replace_icons(appsrc, app_id):
    from PIL import Image
    n = 0
    for p in glob.glob(os.path.join(appsrc, "**", "app-icon", "**", "*"), recursive=True):
        if not os.path.isfile(p) or "/target/" in p.replace("\\", "/"):
            continue
        low = p.lower()
        try:
            if low.endswith(".png"):
                with Image.open(p) as old:
                    w, h = old.size
                im = render(app_id, min(w, h))
                if (w, h) != im.size:
                    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                    canvas.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
                    im = canvas
                im.save(p)
            elif low.endswith(".ico"):
                render(app_id, 256).save(p, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
            elif low.endswith(".svg"):
                open(p, "w", encoding="utf-8").write(svg(app_id))
            else:
                continue
            n += 1
        except Exception as e:  # an odd file stays as it was
            print(f"{p}: {e}")
    return n


def rename_resources(appsrc, name):
    n = 0
    for p in glob.glob(os.path.join(appsrc, "apps", "*", "build.rs")):
        s = open(p, encoding="utf-8").read()
        t = re.sub(r'\.set\(\s*"ProductName"\s*,\s*[^)]*\)', f'.set("ProductName", "{name}")', s)
        t = re.sub(r'\.set\(\s*"FileDescription"\s*,\s*[^)]*\)', f'.set("FileDescription", "{name}")', t)
        if t != s:
            open(p, "w", encoding="utf-8").write(t)
            n += 1
    return n


if __name__ == "__main__":
    appsrc, app_id, name = sys.argv[1:4]
    i = replace_icons(appsrc, app_id)
    r = rename_resources(appsrc, name)
    print(f"{app_id}: {i} icon files and {r} version resources now CraftOffice's ({name})")
