"""按 figures.json 的裁切框，从讲次页面扫描图生成题内插图。

页面扫描图由 OCR 流程输出（200 DPI，1654×2339），不随仓库分发；
figures.json 记录每张插图的来源页与像素框，便于以后重跑。

用法：
  python tools/crop_gaosi_figures.py --pages <页面目录>          # 只裁图
  python tools/crop_gaosi_figures.py --pages <页面目录> --apply  # 同时回写 questions_*.jsonl
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data-src" / "math" / "gaosi-grade3"
SPEC = SRC / "figures.json"
IMG_OUT = SRC / "images"


def _page_file(pages: Path, lecture: int, page: int) -> Path:
    # 书里的文件名有「第306.讲…」「第306讲…」两种写法
    matches = sorted(pages.glob(f"第{lecture}*_p{page:03d}.png"))
    matches = [p for p in matches if not p.stem.endswith("_raw")]
    if not matches:
        raise SystemExit(f"找不到页面图：{pages} 第{lecture}讲 p{page:03d}")
    return matches[0]


def _crop(src: Path, box: list[int], dest: Path) -> None:
    with Image.open(src) as im:
        im = im.convert("RGB").crop(tuple(box))
        # 扫描底色偏灰、页面上还有淡色水印叶片：压成纯白
        px = im.load()
        w, h = im.size
        for y in range(h):
            for x in range(w):
                r, g, b = px[x, y]
                light = (r + g + b) / 3
                if (r > 210 and g > 210 and b > 210) or (
                    light > 158 and g - min(r, b) > 4
                ):
                    px[x, y] = (255, 255, 255)
        # 去掉四周空白，留一点呼吸感
        white = Image.new("RGB", im.size, "white")
        ink = ImageChops.difference(im, white).getbbox()
        if ink:
            pad = 12
            im = im.crop((max(0, ink[0] - pad), max(0, ink[1] - pad),
                          min(w, ink[2] + pad), min(h, ink[3] + pad)))
        dest.parent.mkdir(parents=True, exist_ok=True)
        im.save(dest, optimize=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", required=True, help="页面扫描图目录")
    ap.add_argument("--spec", default=str(SPEC), help="裁切规格 JSON（默认 data-src 下的 figures.json）")
    ap.add_argument("--apply", action="store_true", help="把图片引用写回 questions_*.jsonl")
    args = ap.parse_args()

    pages = Path(args.pages)
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    rows = spec["figures"]

    by_lecture: dict[int, list[dict]] = {}
    for row in rows:
        by_lecture.setdefault(row["lecture"], []).append(row)

    for lecture, items in sorted(by_lecture.items()):
        for row in items:
            src = _page_file(pages, lecture, row["page"])
            for idx, fig in enumerate(row["figures"], start=1):
                name = f"{row['id']}_fig{idx:02d}.png"
                _crop(src, fig["box"], IMG_OUT / name)
                fig["path"] = f"images/{name}"

    print(f"裁出 {sum(len(r['figures']) for r in rows)} 张插图 → {IMG_OUT}")

    if not args.apply:
        return
    for lecture, items in sorted(by_lecture.items()):
        suffix = "" if lecture == 301 else f"_{lecture}"
        path = SRC / "jsonl" / f"questions{suffix}.jsonl"
        qs = [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
        wanted = {r["id"]: r["figures"] for r in items}
        changed = False
        for q in qs:
            figs = wanted.get(q["id"])
            if figs is None:
                continue
            q["images"] = [{"path": f["path"], "caption": f["caption"]} for f in figs]
            changed = True
        if changed:
            path.write_text(
                "".join(json.dumps(q, ensure_ascii=False) + "\n" for q in qs),
                encoding="utf-8")
            print(f"更新 {path.name}: {len(wanted)} 题")


if __name__ == "__main__":
    main()
