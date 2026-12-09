"""Render PNG previews of usbsid-pico-apps-steps.toml (3 pages plus per-app views).

Paths are relative to this script. Output PNGs are written next to the script.
Requires Pillow.
"""
import tomllib
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent

def color(r, g):
    return (g << 4) | r


COLORS = {
    "off": color(0, 0), "red_low": color(1, 0), "red_mid": color(2, 0), "red": color(3, 0),
    "green_low": color(0, 1), "green_mid": color(0, 2), "green": color(0, 3),
    "amber_low": color(1, 1), "amber_mid": color(2, 2), "amber": color(3, 3),
    "yellow": color(2, 3), "lime": color(1, 3), "orange": color(3, 2), "orange_low": color(2, 1),
}
ALL = ([f"top.{i}" for i in range(8)] + [f"side.{i}" for i in range(8)]
       + [f"grid.{r}.{c}" for r in range(8) for c in range(8)])


class M:
    def __init__(self, spec, custom):
        def col(x, dflt):
            x = spec.get(x, dflt)
            if isinstance(x, list):
                return color(x[0], x[1])
            return custom.get(x.lower(), COLORS.get(x.lower()))
        self.color = col("color", "green")
        self.off_color = col("off_color", "off")
        self.page = spec.get("page")
        self.label = spec.get("label", "")


TOML = ROOT / "usbsid-pico-apps-steps.toml"
OUT = ROOT
CELL, GAP, PAD, TITLE = 112, 10, 24, 70
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def rgb(v):
    r, g = v & 3, (v >> 4) & 3
    if r == 0 and g == 0:
        return (0x2b, 0x2b, 0x2b)
    return (min(255, 40 + r * 72), min(255, 40 + g * 72), 0x28)


def fg(v):
    r, g = v & 3, (v >> 4) & 3
    return (0x11, 0x11, 0x11) if r + g >= 4 else (0xf0, 0xf0, 0xf0)


def wrap(d, text, font, maxw):
    lines, cur = [], ""
    for w in text.split(" "):
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def render(cfg, page, titles, key=None, keep=None):
    size = PAD * 2 + 9 * CELL + 8 * GAP
    img = Image.new("RGB", (size, size + TITLE), "#181818")
    d = ImageDraw.Draw(img)
    d.text((PAD, 14), titles[key or page][0], font=ImageFont.truetype(BOLD, 30), fill="#f0f0f0")
    d.text((PAD, 48), titles[key or page][1], font=ImageFont.truetype(BOLD, 15), fill="#9a9a9a")
    maps = cfg[page]
    if keep is not None:
        maps = {b: m for b, m in maps.items() if b in keep}
    for b in ALL:
        kind, *idx = b.split(".")
        if kind == "top":
            row, col = 0, int(idx[0])
        elif kind == "side":
            row, col = int(idx[0]) + 1, 8
        else:
            row, col = int(idx[0]) + 1, int(idx[1])
        x0 = PAD + col * (CELL + GAP)
        y0 = TITLE + PAD + row * (CELL + GAP)
        x1, y1 = x0 + CELL, y0 + CELL
        m = maps.get(b)
        active = bool(m and m.page == page)
        fill = (rgb(m.color) if active else rgb(m.off_color)) if m else (0x20, 0x20, 0x20)
        ring = rgb(m.color) if m else (0x33, 0x33, 0x33)
        w = 6 if m else 1
        if kind == "grid":
            d.rectangle([x0, y0, x1, y1], fill=ring, )
            d.rectangle([x0 + w, y0 + w, x1 - w, y1 - w], fill=fill)
        else:
            i = 10
            d.ellipse([x0 + i, y0 + i, x1 - i, y1 - i], fill=ring)
            d.ellipse([x0 + i + w, y0 + i + w, x1 - i - w, y1 - i - w], fill=fill)
        if not m:
            continue
        text = m.label or (m.page or "")
        if text.endswith((" -", " +")):
            text = text[:-2] + "\u00a0" + text[-1]
        if m.page:
            text = m.page
        col_fg = fg(m.color if active else m.off_color)
        maxw = CELL - 2 * w - 6 - (20 if kind != "grid" else 0)
        for fs in (17, 16, 15, 14, 13):
            font = ImageFont.truetype(BOLD, fs)
            lines = wrap(d, text, font, maxw)
            if len(lines) <= 3 and all(d.textlength(l, font=font) <= maxw for l in lines):
                break
        lh = fs + 4
        ty = (y0 + y1) / 2 - lh * len(lines) / 2
        for k, l in enumerate(lines):
            d.text(((x0 + x1) / 2, ty + k * lh + lh / 2), l, font=font, fill=col_fg, anchor="mm")
    return img


def main():
    data = tomllib.loads(TOML.read_text())
    custom = {k.lower(): color(v[0], v[1]) for k, v in data.get("colors", {}).items()}
    cfg = {}
    for p, tbl in data["pages"].items():
        merged = {**data.get("global", {}), **tbl}
        cfg[p] = {b: M(sp, custom) for b, sp in merged.items()}
    titles = {
        "switch": ("USBSID-Pico apps with steps: page switch", "Firmware single buttons (toggles, selects, one-shot triggers), no app running"),
        "steps": ("USBSID-Pico apps with steps: page steps", "Firmware - / + pairs (continuous controls and enums), no app running"),
        "apps": ("USBSID-Pico apps with steps: page apps", "SID SYNTH (rows 1-5 and top/side extras) and Cynthcart (rows 6-8)"),
    }
    for p in ("switch", "steps", "apps"):
        out = OUT / f"usbsid-pico-apps-steps-{p}.png"
        render(cfg, p, titles).save(out)
        print(out)

    # Per-app views of the apps page: page, global and shared buttons stay on both.
    glob = set(data.get("global", {}))
    shared = {"grid.5.0", "grid.5.1", "grid.7.2", "grid.7.3", "grid.7.4", "grid.7.7"}
    sidsynth = ({f"grid.{r}.{c}" for r in range(5) for c in range(8)}
                | {"top.3", "top.5", "top.6", "side.0"})
    cynthcart = {f"grid.{r}.{c}" for r in range(5, 8) for c in range(8)}
    shr = "Cut/Mod, Trem/V2 wv, Trem on/V3, Notes off"
    app_titles = {
        "sidsynth": ("USBSID-Pico apps page: SID SYNTH", "Blank = Cynthcart only. Shared with Cynthcart: " + shr),
        "cynthcart": ("USBSID-Pico apps page: Cynthcart", "Blank = SID SYNTH only. Shared with SID SYNTH: " + shr),
    }
    for name, own in (("sidsynth", sidsynth), ("cynthcart", cynthcart)):
        out = OUT / f"usbsid-pico-apps-steps-apps-{name}.png"
        render(cfg, "apps", app_titles, key=name, keep=own | shared | glob).save(out)
        print(out)


main()
