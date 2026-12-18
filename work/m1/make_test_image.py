# -*- coding: utf-8 -*-
"""生成一张本地测试图，模拟用户放进 images/ 的图片。"""
from PIL import Image, ImageDraw, ImageFont

FONT = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 40)
FONT_SMALL = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 26)

W, H = 1200, 540
img = Image.new("RGB", (W, H), "#F4F8FF")
d = ImageDraw.Draw(img)


def circle(cx, cy, r, fill, outline, label, sub):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=outline, width=6)
    d.text((cx, cy - 22), label, fill="#1A2740", anchor="mm", font=FONT)
    d.text((cx, cy + 22), sub, fill="#5A6B8C", anchor="mm", font=FONT_SMALL)


circle(240, 270, 110, "#EAF2FF", "#B5CCF3", "就绪", "只差 CPU")
circle(600, 270, 110, "#FFF4E0", "#E5A22E", "运行", "正占 CPU")
circle(960, 270, 110, "#F0E6FF", "#A78BFA", "阻塞", "等待事件")

d.line([355, 250, 485, 250], fill="#5B8DD9", width=6)
d.line([485, 290, 365, 290], fill="#5B8DD9", width=6)
d.line([715, 250, 845, 250], fill="#5B8DD9", width=6)
d.arc([600 - 160, 370 - 120, 600 + 160, 370 + 120], 200, 340, fill="#E5A22E", width=6)

img.save("知识文件夹/images/process-states.png")
print("saved 知识文件夹/images/process-states.png")
