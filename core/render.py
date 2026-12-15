"""Background-independent rendering, independently testable from Win32."""
import os
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageFilter

def _rgb(color):
    return ImageColor.getrgb(color)

@lru_cache(maxsize=48)
def font(family, weight, pixels):
    candidates = []
    if os.name == "nt":
        import winreg
        paths = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
                 Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Windows/Fonts"]
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts") as key:
                    for i in range(winreg.QueryInfoKey(key)[1]):
                        name, value, _ = winreg.EnumValue(key, i)
                        name = name.split(" (")[0].casefold()
                        if name in (family.casefold(), family.casefold() + " regular", family.casefold() + " bold"):
                            score = int((" bold" in name) == (weight == "bold"))
                            if isinstance(value, str):
                                candidates.extend((score, base / value) for base in paths)
            except OSError:
                pass
        fallback = paths[0] / ("consolab.ttf" if weight == "bold" else "consola.ttf")
        candidates.append((-1, fallback))
    for _, candidate in sorted(candidates, key=lambda item: -item[0]):
        try:
            return ImageFont.truetype(str(candidate), pixels)
        except OSError:
            pass
    try:
        return ImageFont.truetype("DejaVuSansMono.ttf", pixels)
    except OSError:
        return ImageFont.load_default(size=pixels)

def text_image(text, color, face, weight, pixels, outline=0, shadow=False, plate=False):
    scale = 2
    f = font(face, weight, max(10, round(pixels * scale)))
    stroke = max(0, round(outline * scale))
    # Reserve space for clock and overtime, so the text does not jump.
    sample = max((text, "00:00:00", "-00:00"), key=f.getlength)
    w = max(1, round(f.getlength(sample)) + 24 * scale + 2 * stroke)
    _, top, _, bottom = f.getbbox("0123456789:", stroke_width=stroke)
    h = max(1, bottom - top + 20 * scale + 2 * stroke)
    image = Image.new("RGBA", (w, h))
    bounds = ImageDraw.Draw(image).textbbox((0,0), text, font=f, stroke_width=stroke)
    x = (w - (bounds[2]-bounds[0]))/2 - bounds[0]
    y = (h - (bounds[3]-bounds[1]))/2 - bounds[1]
    if plate:
        ImageDraw.Draw(image).rounded_rectangle((0, 0, w-1, h-1), radius=8*scale, fill=(0,0,0,115))
    if shadow:
        layer = Image.new("RGBA", image.size)
        ImageDraw.Draw(layer).text((x+2*scale, y+2*scale), text,
            font=f, fill=(0,0,0,175), stroke_width=stroke, stroke_fill=(0,0,0,175))
        image = Image.alpha_composite(image, layer.filter(ImageFilter.GaussianBlur(scale)))
    # Anchor with a measured bounding box, not a colored backing surface.
    layer = Image.new("RGBA", image.size)
    ImageDraw.Draw(layer).text((x,y), text, font=f, fill=(*_rgb(color),255), stroke_width=stroke, stroke_fill=(0,0,0,255))
    image = Image.alpha_composite(image, layer)
    return image.resize((max(1,round(w/scale)), max(1,round(h/scale))), Image.Resampling.LANCZOS)

def progress_image(length, thickness, fraction, color, vertical=False, reverse=False,
                   rounded=False, track=True, ticks=False):
    s = 3
    w, h = max(1, length)*s, max(1, thickness)*s
    image = Image.new("RGBA", (w, h))
    draw = ImageDraw.Draw(image)
    def shape(box, fill):
        if rounded:
            draw.rounded_rectangle(box, radius=min(h//2, max(0, (box[2]-box[0])//2)), fill=fill)
        else:
            draw.rectangle(box, fill=fill)
    if track:
        shape((0,0,w-1,h-1), (128,128,128,110))
    n = round(max(0,min(1,fraction))*w)
    if n:
        start = w-n if reverse else 0
        shape((start,0,start+n-1,h-1), (*_rgb(color),255))
    if ticks:
        for i in (1,2,3):
            x = w*i//4
            draw.line((x,0,x,h-1), fill=(255,255,255,185), width=s)
    result = image.resize((length,thickness), Image.Resampling.LANCZOS)
    return result.transpose(Image.Transpose.ROTATE_270) if vertical else result
