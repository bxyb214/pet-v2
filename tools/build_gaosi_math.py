"""高思导引（三年级）题目与详解 → 前端静态 JSON。

数据源：data-src/math/gaosi-grade3/jsonl/
  questions*.jsonl / solutions*.jsonl / answers_ref*.jsonl
输出：
  frontend/public/data/math/gaosi.json          索引（讲次、题量、篇章）
  frontend/public/data/math/gaosi/<slug>.json   每讲题目 + 解答
  frontend/public/img/gaosi/*.png               题内插图

用法：python tools/build_gaosi_math.py
"""

from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data-src" / "math" / "gaosi-grade3"
OUT = ROOT / "frontend" / "public" / "data" / "math"
IMG_OUT = ROOT / "frontend" / "public" / "img" / "gaosi"

# 301–323 为正式讲次；324 为阅读拓展。
# 399（阶段测评）为 4 套试卷合订，源 OCR 未按题目切分，暂不收录。
LECTURES = [
    (301, "四则运算一"),
    (302, "基本应用题"),
    (303, "枚举一"),
    (304, "找规律"),
    (305, "和差倍一"),
    (306, "简单加减法竖式"),
    (307, "周期问题"),
    (308, "鸡兔同笼问题一"),
    (309, "等差数列"),
    (310, "几何图形的认知"),
    (311, "盈亏问题一"),
    (312, "智巧趣题一"),
    (313, "四则运算二"),
    (314, "枚举二"),
    (315, "和差倍问题二"),
    (316, "简单乘除法竖式"),
    (317, "鸡兔同笼问题二"),
    (318, "四则运算三"),
    (319, "间隔与阵列"),
    (320, "算符与数字"),
    (321, "盈亏问题二"),
    (322, "长度与角度的计算"),
    (323, "智巧趣题二"),
    (324, "数学万花筒"),
]

SECTION_NAME = {"X": "兴趣篇", "T": "拓展篇", "C": "超越篇"}
SECTION_ORDER = list(SECTION_NAME.values())

# 每道题的解析统一为「知识点 / 思路 / 步骤 / 检验」。
# 知识点优先用数据里写好的 knowledge，其次是方法，最后按题干关键词落到本讲的细分知识点。
PLACEHOLDER_METHOD = "书末详解思路"

KNOWLEDGE_DEFAULT: dict[int, str] = {
    301: "整数加减法：凑整、带符号搬家、去括号",
    302: "基本应用题：乘法意义、归一法、等量代换",
    303: "枚举计数：分类枚举，做到不重不漏",
    304: "找规律：观察相邻项的差、倍数或图形变化",
    305: "和差倍问题：用线段图表示倍数与差",
    306: "加减法竖式与数字谜：进位、退位、字母（汉字）竖式",
    307: "周期问题：找出循环组，用余数定位",
    308: "鸡兔同笼：假设法，比较头与腿的差",
    309: "等差数列：首项、公差、项数、求和",
    310: "几何图形：平面图形分类、角的计数、图形拼组、立体图形与展开图",
    311: "盈亏问题：比较两次分配相差的总数",
    312: "智巧趣题：火柴棒、倒水、过河与合理安排",
    313: "乘除法巧算：凑整、交换结合、提取公因数",
    314: "枚举与计数：分类枚举、加法与乘法原理",
    315: "和差倍进阶：数量转移后重新找倍数关系",
    316: "乘除法竖式与数字谜：位数分析、末位分析、最值",
    317: "鸡兔同笼进阶：多种对象与假设法",
    318: "混合运算与简便计算：提取公因数、整体思想",
    319: "间隔与阵列：植树问题与方阵计数",
    320: "填算符与数字谜：凑数、枚举并检验",
    321: "盈亏问题进阶：一盈一亏、双盈双亏",
    322: "长度与角度：周长计算、图形拼合、角度和差",
    323: "智巧趣题：火柴棒算式、镜面对称与操作策略",
}

KNOWLEDGE_RULES: dict[int, list[tuple[str, str]]] = {
    301: [
        (r"括号", "去括号与添括号：括号前是减号，去括号要变号"),
        (r"1\+2\+3|连续|等差", "等差数列求和：首尾配对凑整"),
        (r"凑整|口算", "加减法凑整：把能凑成整十、整百的数先加"),
    ],
    302: [
        (r"等量|换成|相当于", "等量代换：先统一成同一种量"),
        (r"归一|1小时|1天|1人|1只", "归一法：先求 1 份是多少"),
        (r"倍", "倍数关系：先求 1 倍量，再求几倍量"),
    ],
    303: [
        (r"线段|图形", "图形计数：按顺序数线段和图形"),
        (r"顺序|选择|景点|路线|多少种", "有序枚举：按顺序列举，避免重复和遗漏"),
    ],
    307: [
        (r"颜色|旗|黑白|三角", "周期分组：先确定每组里的排列顺序"),
        (r"报数|编号|字母|数字", "余数定位：总数 ÷ 周期，看余数落在第几个"),
    ],
    309: [
        (r"求和|总和|和是多少", "等差数列求和：（首项＋末项）×项数÷2"),
        (r"项数", "求项数：（末项－首项）÷公差＋1"),
        (r"偶数项|奇数项", "奇数项/偶数项等差数列：先确定首项和项数"),
    ],
    310: [
        (r"内角|内角和", "多边形的内角和：三角形 180°，四边形 360°"),
        (r"多少个角|角的个数|数角|直角|锐角|钝角|平角", "角的认识：数角，区分直角、锐角和钝角"),
        (r"正方体|棱|顶点|展开图|相对", "正方体：顶点、棱、面与展开图"),
        (r"规律|变化|第四个|横线上", "图形找规律：观察边数、形状的变化"),
        (r"画出|画一画", "作图：按图形特征画出指定图形"),
        (r"折|剪|拼", "图形剪拼与折叠：找对应边和对应角"),
        (r"三角形|正方形|长方形|平行四边形|梯形|菱形|多边形", "平面图形的认识与分类"),
    ],
    312: [
        (r"火柴", "火柴棒操作：移动或增减一根，改变算式或图形"),
        (r"倒水|杯子|量", "倒水问题：用容量差量出目标水量"),
        (r"过河|桥|船", "过河问题：合理安排顺序与次数"),
    ],
    313: [
        (r"分配|提取|公因数", "乘法分配律：提取公因数简算"),
        (r"25|125|凑整|口算", "乘法凑整：25×4=100，125×8=1000"),
    ],
    314: [
        (r"数字|三位数|组数", "数字组数：按数位分类枚举"),
        (r"分|糖|牙|情况", "整数分拆：按顺序分类枚举"),
    ],
    318: [(r"公因数|提取", "提取公因数：整体观察算式")],
    319: [
        (r"方阵|阵列", "方阵计数：每边数量与层数的关系"),
        (r"种树|彩旗|间隔|路灯", "植树问题：间隔数＝棵数－1（两端都种）"),
    ],
    320: [
        (r"数字|汉字|字母", "数字谜：从末位或高位突破"),
        (r"符号|填上", "填算符：先凑目标数，再枚举检验"),
    ],
    322: [
        (r"角", "角度计算：利用平角、直角与折叠找等量关系"),
        (r"周长", "周长计算：拼合后边长的增加与减少"),
    ],
    323: [
        (r"火柴", "火柴棒算式：移动一根使等式成立"),
        (r"镜", "镜面对称：左右相反，注意数字方向"),
    ],
}

VERIFY_DEFAULT: dict[int, str] = {
    301: "把结果代回原式验算，检查运算顺序和进退位。",
    302: "把答案代回题中的数量关系，检查是否满足所有条件。",
    303: "检查枚举是否有重复或遗漏，答案是否符合题目限制。",
    304: "把填出的数代回原序列，检查相邻项的差或倍数是否一致。",
    305: "把答案代回倍数关系，检查“多几”“少几”是否对应。",
    306: "把填好的数代回竖式，逐位检查进位、退位和位数。",
    307: "把答案放回周期序列中核对位置，余数应与题号对应。",
    308: "把头数和腿数分别代回，检查两个条件是否同时满足。",
    309: "把首项、公差、项数代回通项和求和公式核对。",
    310: "检查图形是否符合题意，边长、角度和对应关系是否一致。",
    311: "把两次分配的结果代回，检查盈亏差额是否相符。",
    312: "按操作步骤复核，确认每一步都符合规则且达到目标。",
    313: "用估算或逆运算抽查结果，检查末尾 0 和数位。",
    314: "检查分类是否覆盖全部情况，且没有重复计数。",
    315: "把答案代回转移后的数量关系，检查倍数是否成立。",
    316: "把填好的数代回竖式，逐位检查乘积、余数和位数。",
    317: "把头数与腿数代回，检查两种对象是否都符合。",
    318: "用估算检查结果量级，再抽查提取公因式的步骤。",
    319: "把间隔数和棵数代回，检查两端是否计入。",
    320: "把填好的算式重新计算，确认等式两边相等。",
    321: "把两次分配的结果代回，检查盈与亏的方向和差额。",
    322: "检查各边长度和角度能否闭合，单位是否统一。",
    323: "按规则复核每一步操作，确认没有多余或遗漏的动作。",
}
VERIFY_FALLBACK = "把答案代回原题，检查数值、单位与题目条件是否一致。"


def _knowledge(no: int, item: dict[str, Any], sol: dict[str, Any]) -> str:
    explicit = _plain(sol.get("knowledge", ""))
    if explicit:
        return explicit
    method = _plain(sol.get("method", ""))
    if method and method != PLACEHOLDER_METHOD:
        return method
    raw = " ".join([item.get("text", "")] + [it.get("text", "") for it in item.get("items") or []])
    for pattern, label in KNOWLEDGE_RULES.get(no, []):
        if re.search(pattern, raw):
            return label
    return KNOWLEDGE_DEFAULT.get(no, "")


def _analysis(item: dict[str, Any], sol: dict[str, Any]) -> str:
    """思路要和题干区分开；旧 OCR 数据里 analysis 常常只是题干回声，直接丢掉。"""
    text = _plain(sol.get("analysis", ""))
    if not text:
        return ""
    stem = _plain(item.get("text", ""))
    norm = lambda s: re.sub(r"[\s★*✦()（）,，.。;；:：]", "", s)
    if norm(text) == norm(stem) or norm(text).startswith(norm(stem)):
        return ""
    return text



def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def _suffix(no: int) -> str:
    return "" if no == 301 else f"_{no}"


def _plain(s: str) -> str:
    """去行内数学分隔符与少量 OCR 残留的 LaTeX 命令。"""
    s = (s or "").replace("$", "")
    for src, dst in (("\\cdots", "…"), ("\\dots", "…"), ("\\times", "×"),
                     ("\\div", "÷"), ("\\cdot", "·")):
        s = s.replace(src, dst)
    return s.strip()


def _stem_text(s: str) -> str:
    """题干只保留文字：去掉 OCR 留下的题号星标、难度星。"""
    text = _plain(s)
    return re.sub(r"^\s*(?:\d+\s*)?[*★✦]+\s*", "", text).strip()


def _is_front_matter(sol: dict[str, Any], ref: dict[str, Any]) -> bool:
    """教材页眉/课前知识卡片被 OCR 当成题目收录时，答案会写「不是题目」；直接跳过。"""
    answers = [str(x) for x in (sol.get("answer") or []) + (ref.get("answers") or [])]
    return any("不是题目" in a for a in answers)


def _question(item: dict[str, Any], sol: dict[str, Any], ref: dict[str, Any]) -> dict[str, Any]:
    qid = item["id"]
    no = int(qid.split("-")[0])
    section = SECTION_NAME.get(qid.split("-")[1], item.get("section") or "")
    images = []
    for img in item.get("images") or []:
        name = Path(img.get("path", "")).name
        if name:
            images.append({"src": f"/img/gaosi/{name}", "caption": img.get("caption", "")})
    text = _stem_text(item.get("text", ""))
    sub_items = [
        {"index": it.get("index"), "text": _stem_text(it.get("text", ""))}
        for it in item.get("items") or []
    ]
    # 有些题把唯一小问原样重复进 items，展示时会像题干写了两遍
    if len(sub_items) == 1 and sub_items[0]["text"] == text:
        sub_items = []
    out = {
        "id": qid,
        "section": section,
        "number": item.get("number"),
        "stars": item.get("stars") or 0,
        "text": text,
        "items": sub_items,
        "images": images,
    }
    # 源数据若显式给出选择题选项，原样透传（旧数据没有，前端会从题干推断）
    if item.get("options"):
        out["options"] = item["options"]
    if sol:
        out["solution"] = {
            "knowledge": _knowledge(no, item, sol),
            "analysis": _analysis(item, sol),
            "steps": [_plain(x) for x in sol.get("steps") or []],
            "verification": _plain(sol.get("verification", ""))
            or VERIFY_DEFAULT.get(no, VERIFY_FALLBACK),
            "answer": [_plain(x) for x in sol.get("answer") or []],
            "official_match": sol.get("official_match", ""),
        }
    if ref:
        out["reference"] = {
            "answers": [_plain(x) for x in ref.get("answers") or []],
            "hint": _plain(ref.get("official_hint", "")),
        }
    return out


def _reading_324() -> dict[str, Any]:
    path = SRC / "reading-324.html"
    if not path.exists():
        return {"kind": "reading", "sections": []}
    raw = path.read_text(encoding="utf-8")
    raw = re.sub(r"加微信[:：][^<]*?资料库[）)]?", "", raw)
    raw = re.sub(r"加微信[:：][^<]{0,40}", "", raw)
    chunks = re.findall(r"<h2>([^<]+)</h2><p>(.*?)</p>", raw, flags=re.S)
    paras = []
    for head, body in chunks:
        text = re.sub(r"<[^>]+>", "", body)
        text = html.unescape(text).strip()
        if text:
            paras.append({"page": head.strip(), "text": text})
    return {"kind": "reading", "sections": [{"name": "阅读", "paragraphs": paras}]}


def build_lecture(no: int, title: str) -> tuple[dict[str, Any], dict[str, Any]]:
    suffix = _suffix(no)
    questions = _load_jsonl(SRC / "jsonl" / f"questions{suffix}.jsonl")
    solutions = _load_jsonl(SRC / "jsonl" / f"solutions{suffix}.jsonl")
    refs = _load_jsonl(SRC / "jsonl" / f"answers_ref{suffix}.jsonl")

    if no == 324:
        data = {"no": no, "slug": str(no), "title": title, **_reading_324()}
        index = {"no": no, "slug": str(no), "title": title, "kind": "reading",
                 "count": 0, "sections": []}
        return data, index

    sol_map = {s["id"]: s for s in solutions}
    ref_map = {r["id"]: r for r in refs}

    sections: dict[str, list[dict[str, Any]]] = {}
    for item in questions:
        sol = sol_map.get(item["id"], {})
        ref = ref_map.get(item["id"], {})
        if _is_front_matter(sol, ref):
            continue
        q = _question(item, sol, ref)
        sections.setdefault(q["section"], []).append(q)

    secs = []
    for name in SECTION_ORDER:
        qs = sections.pop(name, [])
        if qs:
            qs.sort(key=lambda q: q.get("number") or 0)
            secs.append({"name": name, "questions": qs})
    for name, qs in sections.items():
        qs.sort(key=lambda q: q.get("number") or 0)
        secs.append({"name": name, "questions": qs})

    data = {
        "no": no,
        "slug": str(no),
        "title": title,
        "kind": "questions",
        "source": questions[0].get("source", "") if questions else "",
        "sections": secs,
    }
    index = {
        "no": no,
        "slug": str(no),
        "title": title,
        "kind": "questions",
        "count": sum(len(s["questions"]) for s in secs),
        "sections": [{"name": s["name"], "count": len(s["questions"])} for s in secs],
    }
    return data, index


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "gaosi").mkdir(parents=True, exist_ok=True)
    IMG_OUT.mkdir(parents=True, exist_ok=True)

    index_rows = []
    for no, title in LECTURES:
        data, row = build_lecture(no, title)
        (OUT / "gaosi" / f"{no}.json").write_text(
            json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        index_rows.append(row)
        print(f"{no} {title}: {row['count']} 题")

    for p in (SRC / "images").glob("*.png"):
        shutil.copy2(p, IMG_OUT / p.name)

    index = {
        "grade": 3,
        "title": "三年级 高思导引",
        "lectures": index_rows,
        "meta": {
            "lectures": len(index_rows),
            "questions": sum(r["count"] for r in index_rows),
            "source": "data-src/math/gaosi-grade3",
        },
    }
    (OUT / "gaosi.json").write_text(
        json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT / 'gaosi.json'}: {index['meta']}")


if __name__ == "__main__":
    main()
