# -*- coding: utf-8 -*-
import io

s = io.open(r"C:\Users\12821\Documents\Codex\2026-12-17\hyperframes-html\outputs\M1_学习站.html", encoding="utf-8").read()

print("=== 1) 图片 section 的 HTML 结构 ===")
i = s.find('id="img"')
j = s.find("</section>", i)
print(s[i:j + 10])

print()
print("=== 2) DATA 里的 images 数据 ===")
k = s.find('"images"')
print(s[k:k + 260])

print()
print("=== 3) 图片切换 JS 函数是否存在 ===")
for kw in ["renderImages", "img-switch", "showFrame", "canvas.toDataURL", "网图加载失败"]:
    print(f"  {kw}: {'有' if kw in s else '无'}")
