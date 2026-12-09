"""Рисует временную иконку branding/icon.png (пузырь чата на прозрачном фоне)."""
from pathlib import Path
from PIL import Image, ImageDraw

S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
green = (13, 189, 139, 255)
# пузырь
d.rounded_rectangle((90, 150, 934, 760), radius=200, fill=green)
d.polygon([(250, 700), (210, 930), (470, 740)], fill=green)
# три точки
for cx in (322, 512, 702):
    d.ellipse((cx - 62, 455 - 62, cx + 62, 455 + 62), fill=(255, 255, 255, 255))
out = Path(__file__).resolve().parent.parent / "branding" / "icon.png"
out.parent.mkdir(exist_ok=True)
img.save(out)
print(out)
