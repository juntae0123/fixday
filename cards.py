"""Render typographic Open Graph cards once. Requires Pillow and a local Korean font."""
import os
from PIL import Image, ImageDraw, ImageFont
from app import CATALOG, ROOT, PRODUCTS

font = os.environ.get("CARD_FONT", "C:/Windows/Fonts/malgunbd.ttf")
out = ROOT / "og"
out.mkdir(exist_ok=True)
green = "#006553"
for key, (name, _) in {"home": ("가전", 0), **CATALOG}.items():
    im = Image.new("RGB", (1200, 630), "#f2f3ed")
    d = ImageDraw.Draw(im)
    def line(x, y, text, size, color="#172e29"):
        d.text((x,y), text, font=ImageFont.truetype(font,size), fill=color, anchor="lt")
    d.rounded_rectangle((48,42,1152,588), 20, fill="#fffefa", outline="#cdd5cc",width=2)
    line(106,94,"고장 난 날",40,green)
    line(827,102,"가전 수리 상담소",28,green)
    for x in range(106,1094,25):
        d.line((x,175,x+12,175),fill="#9ca9a1",width=2)
    if key=="home":
        line(104,225,"부품이 없어 못 고친대요.",75)
        line(104,346,"예상 환급액 계산기",80,"#bd481f")
        line(106,501,"가전 11종   /   제조사 문의 글과 달력 알림까지",31)
    else:
        rule=PRODUCTS[name]
        line(104,222,name+" 부품보유기간",74)
        line(104,339,f'제조일부터 {rule["부품년"]}년',81,"#bd481f")
        line(106,499,f'완제품 품질보증 {rule["보증년"]}년   /   예상 환급액 계산하기',33)
    im.save(out / (key+".png"), optimize=True)
