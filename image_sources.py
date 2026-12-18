# -*- coding: utf-8 -*-
"""
图源路由的「找图」一侧：从维基百科条目 / 维基共享资源取真实照片与医学插图。

为什么要这个：SVG 只能表达结构、流程、示意；解剖、显微、真实照片必须用真图。
真图必须带 出处 + 许可，否则不敢用。

用法：
  python image_sources.py Heart --limit 8 --out images/anatomy
  python image_sources.py --file "File:Human Heart and Circulatory System.png" --out images/anatomy
"""
import argparse
import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UA = {"User-Agent": "study-site/0.1 (local, personal learning)"}

OK_LICENSE = (
    "cc0", "public domain", "pd-", "cc by", "cc-by", "cc by-sa", "cc-by-sa",
    "gfdl", "attribution",
)


def _api(host, **params):
    params.setdefault("format", "json")
    url = f"https://{host}/w/api.php?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def _strip_html(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def _license_ok(name):
    low = (name or "").lower()
    return any(k in low for k in OK_LICENSE)


def image_info(files, width=1400):
    """批量取 Commons 图片信息：直链、许可、作者、来源页。"""
    out = []
    for i in range(0, len(files), 20):
        batch = files[i:i + 20]
        d = _api(
            "commons.wikimedia.org",
            action="query", titles="|".join(batch), prop="imageinfo",
            iiprop="url|extmetadata|size|mime", iiurlwidth=str(width),
        )
        for page in (d.get("query", {}).get("pages", {}) or {}).values():
            info = (page.get("imageinfo") or [{}])[0]
            if not info:
                continue
            em = info.get("extmetadata", {})
            lic = _strip_html(em.get("LicenseShortName", {}).get("value"))
            out.append({
                "title": page.get("title", ""),
                "src": info.get("thumburl") or info.get("url"),
                "page": info.get("descriptionurl", ""),
                "license": lic,
                "artist": _strip_html(em.get("Artist", {}).get("value"))[:120],
                "width": info.get("width"),
                "height": info.get("height"),
                "mime": info.get("mime", ""),
                "license_ok": _license_ok(lic),
            })
    return out


def article_images(article, lang="en", limit=40):
    """取某维基条目的配图候选（真实照片/解剖图多来自这里）。"""
    d = _api(f"{lang}.wikipedia.org", action="query", titles=article,
             prop="images", imlimit=str(limit))
    pages = d.get("query", {}).get("pages", {}) or {}
    if not pages:
        return []
    files = []
    for page in pages.values():
        for im in page.get("images", []) or []:
            t = im.get("title", "")
            if t.lower().endswith((".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp")):
                files.append(t)
    files = [t for t in files if "logo" not in t.lower()]
    return image_info(files[:limit])


def download(cand, out_dir, max_bytes=8 * 1024 * 1024):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(urllib.parse.urlparse(cand["src"]).path).suffix or ".png"
    stem = re.sub(r"^File:", "", Path(cand["title"]).stem)
    name = re.sub(r"[^\w\-]+", "_", stem)[:60].strip("_") or "image"
    digest = hashlib.md5(cand["src"].encode()).hexdigest()[:6]
    dest = out_dir / f"{name}_{digest}{ext}"
    if not dest.exists():
        req = urllib.request.Request(cand["src"], headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise ValueError(f"图片过大（>8MB）：{cand['title']}")
        dest.write_bytes(data)
    return _to_webp(dest)


def _to_webp(dest, width=1400, quality=82):
    """统一压成 WebP：教学站里真图体积约占 90%，压缩后单页可降一个数量级。"""
    if dest.suffix.lower() == ".webp":
        return dest
    try:
        from PIL import Image
        im = Image.open(dest)
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGB")
        if im.width > width:
            im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
        out = dest.with_suffix(".webp")
        im.save(out, "WEBP", quality=quality, method=6)
        dest.unlink()
        return out
    except Exception:
        return dest


def record(dest, cand, out_dir):
    """写图片索引：src 相对项目根，供数据契约引用。"""
    idx = Path(out_dir) / "index.json"
    data = {}
    if idx.exists():
        try:
            data = json.loads(idx.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    rel = dest.resolve().relative_to(ROOT).as_posix() if ROOT in dest.resolve().parents else dest.as_posix()
    data[rel] = {
        "title": cand["title"], "source": "Wikimedia Commons",
        "license": cand["license"], "artist": cand["artist"], "url": cand["page"],
    }
    idx.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return rel


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("query", nargs="?", default="", help="维基条目名，如 Heart")
    ap.add_argument("--file", action="append", default=[], help="直接指定 File:xxx")
    ap.add_argument("--lang", default="en")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--out", default="images/_fetched")
    ap.add_argument("--all", action="store_true", help="连许可不明确的也列出（不下载）")
    a = ap.parse_args(argv)

    cands = image_info(a.file) if a.file else article_images(a.query, a.lang, a.limit)
    if not cands:
        print("没有找到候选图")
        return 1
    print(f"候选 {len(cands)} 张：")
    saved = []
    for c in cands:
        flag = "OK " if c["license_ok"] else "?? "
        print(f"  {flag}{c['title']}  <{c['license'] or '未知许可'}>  {c['width']}x{c['height']}")
        if c["license_ok"] and c.get("src") and not c["mime"].endswith("gif"):
            dest = download(c, a.out)
            saved.append(record(dest, c, a.out))
    if saved:
        print(f"\n已下载 {len(saved)} 张 -> {a.out}")
        for s in saved:
            print("  " + s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
