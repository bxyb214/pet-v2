"""构建 v2 词库静态数据：旧站 PET/js/{data,ket-data}.js → frontend/public/data/banks.json

用法：python tools/build_data.py [--dry]
源：D:/Works/PETWebSite/PET/js/data.js（window.PET_DATA，PET 四库）
    D:/Works/PETWebSite/PET/js/ket-data.js（window.KET_DATA，KET 四库）
出：pet-v2/frontend/public/data/banks.json（nginx/静态托管：/data/banks.json）

输出结构：
{
  "exams":    [{"id":"pet","name":"PET"},{"id":"ket","name":"KET"}],
  "bankMeta": {bank: {exam, name, short, dims[], desc}},
  "banks":    {bank: [word…]},
  "groups":   {bank: [group…]},
  "meta":     {bank: 条数}
}
同义库（tongyi / ksyn）额外输出纯字段：en/cn 为原短语英文/中文，
alt/alt_cn 为同义短语英文/中文；题面与选项只使用英文字段。
`bankMeta[bank].dims` 决定这个库考哪些维度（KET 必默三型，其余两型）。

KET 合并规则（2026-11-28）：
- 核心词（kword）+ 易混词（kconfuse）→ 必默（kword），按英文规范化去重；
  重复时保留核心词条目，用易混词补空字段，易混词的 id 丢弃。
- 生难词（kcore）→ 高频；短语（kphrase）→ 固搭；同义（ksyn）不变。

不规则动词（动变，2026-12-01）：
- data-src/english/不规则动词表.json（原型 / 解释 / 过去式 / 过去分词）
  同时构建为 PET 与 KET 的独立词库（pirv / kirv），各自 id 前缀，互不串号；
  题型为选择题 / 默写题（choice / write），FCE 与初中英语不输出。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from junior_source import build_junior_banks
from vocab_source import apply_book_to_rows, load_pet_book, split_en_cn

ROOT = Path(__file__).resolve().parent.parent.parent  # D:/Works/PETWebSite
REPO = Path(__file__).resolve().parent.parent
SRC_PET = ROOT / "PET" / "js" / "data.js"
SRC_KET = ROOT / "PET" / "js" / "ket-data.js"
OUT = REPO / "frontend" / "public" / "data" / "banks.json"
PET_BOOK = REPO / "data-src" / "教材" / "PET" / "PET核心词图解+联想巧记速练.json"
PET_ADDITIONS = REPO / "data-src" / "english" / "pet" / "word-additions.json"
IRREGULAR_SRC = REPO / "data-src" / "english" / "不规则动词表.json"

BANKS = ["bimo", "gaopin", "guding", "tongyi", "pirv"]
PET_SRC_BANKS = ["bimo", "gaopin", "guding", "tongyi"]
KET_BANKS = ["kword", "kcore", "kphrase", "ksyn", "kirv"]
# 同一份不规则动词表分别落到 PET / KET；前缀不同，避免跨库 id 冲突
IRREGULAR_BANKS = [("pirv", "pv"), ("kirv", "kv")]
KET_MERGE_PREFIX = "易混 · "

FULL_DIMS = ["m2w", "w2m", "spell"]
NO_SPELL = ["m2w", "w2m"]
IRREGULAR_DIMS = ["choice", "write"]


def _split_syn_pair(text: str | None) -> tuple[str, str]:
    """同义配对字段：「英文 中文」；兼容源数据的两种脏格式：
    「反义词：everything 所有事情」（前面带中文标签）、「中文=take photos of」（英文在等号后）。"""
    raw = (text or "").strip()
    en, cn = split_en_cn(raw)
    if en:
        return en, cn
    label = re.match(r"^[^A-Za-z]*[：:]\s*(.+)$", raw)
    if label:
        en2, cn2 = split_en_cn(label.group(1))
        if en2:
            return en2, cn2
    if "=" in raw:
        left, _, right = raw.rpartition("=")
        en3, cn3 = split_en_cn(right)
        if en3:
            return en3, cn3 or left.strip()
    return en, cn


BANK_META = {
    "bimo": {"exam": "pet", "name": "必默词", "short": "必默", "dims": FULL_DIMS,
             "desc": "按话题分类的核心必会词"},
    "gaopin": {"exam": "pet", "name": "高频词", "short": "高频", "dims": FULL_DIMS,
               "desc": "真题高频词，按组编排"},
    "guding": {"exam": "pet", "name": "固定搭配", "short": "固搭", "dims": FULL_DIMS,
               "desc": "动词短语与固定搭配"},
    "tongyi": {"exam": "pet", "name": "同义替换", "short": "同义", "dims": NO_SPELL,
               "desc": "阅读里的同义改写对照（原短语 ↔ 同义短语）"},
    "pirv": {"exam": "pet", "name": "不规则动词", "short": "动变", "dims": IRREGULAR_DIMS,
             "desc": "不规则动词的过去式与过去分词"},
    "kword": {"exam": "ket", "name": "必默词", "short": "必默", "dims": FULL_DIMS,
              "desc": "KET 核心词 + 易混词（已去重）"},
    "kcore": {"exam": "ket", "name": "高频词", "short": "高频", "dims": NO_SPELL,
              "desc": "KET 生难词，按类别分组"},
    "kphrase": {"exam": "ket", "name": "固定搭配", "short": "固搭", "dims": NO_SPELL,
                "desc": "get / take / put 等高频短语"},
    "ksyn": {"exam": "ket", "name": "同义替换", "short": "同义", "dims": NO_SPELL,
             "desc": "听力/阅读里前后换说法的地方"},
    "kirv": {"exam": "ket", "name": "不规则动词", "short": "动变", "dims": IRREGULAR_DIMS,
             "desc": "不规则动词的过去式与过去分词"},
    "jbimo": {"exam": "junior", "name": "必默词", "short": "必默", "dims": FULL_DIMS,
              "desc": "能力预备一级上词汇册"},
    "jgaopin": {"exam": "junior", "name": "高频词", "short": "高频", "dims": NO_SPELL,
                "desc": "初中英语词汇词根+联想记忆法（23版）"},
}

EXAMS = [
    {"id": "pet", "name": "PET", "desc": "B1 级别 · 单词 / 阅读 / 听力 / 口语"},
    {"id": "ket", "name": "KET", "desc": "A2 级别 · 单词（暂只有词库）"},
    {"id": "fce", "name": "FCE", "desc": "B2 级别 · 敬请期待", "soon": True},
    {"id": "junior", "name": "初中英语", "desc": "初中备考 · 必默 / 高频"},
]


def _load_js(path: Path, var: str) -> dict:
    s = path.read_text(encoding="utf-8")
    m = re.search(rf"window\.{var}\s*=\s*(\{{.*)", s, re.DOTALL)
    if not m:
        raise SystemExit(f"{path.name} 中未找到 window.{var}")
    return json.loads(m.group(1).strip().rstrip(";\n"))


def convert_pet(banks: dict, groups: dict, meta: dict) -> None:
    old = _load_js(SRC_PET, "PET_DATA")
    for key in PET_SRC_BANKS:
        rows = []
        for w in old["words"][key]:
            en = w.get("term") or ""
            cn = w.get("meaning") or ""
            alt = ""
            alt_cn = ""
            if key == "tongyi":
                # 同义库：term / alt 都是「英文 中文」混排，拆成四个纯字段
                en, cn = split_en_cn(w.get("term"))
                alt, alt_cn = split_en_cn(w.get("alt"))
            row = {
                "id": w["id"],
                "en": en,
                "cn": cn,
                "phonetic": w.get("phonetic") or "",
                "pos": w.get("pos") or "",
                "example": w.get("example") or "",
                "example_cn": w.get("example_cn") or "",
                "category": w.get("category") or "",
                "audio": w.get("audio") or "",
            }
            if alt:
                row["alt"] = alt
            if alt_cn:
                row["alt_cn"] = alt_cn
            rows.append(row)
        banks[key] = rows
        meta[key] = len(rows)
    groups.update(old.get("groups", {}))


def _norm_en(text: str) -> str:
    """KET 合并去重键：去首尾空格、连续空白归一、转小写。"""
    return re.sub(r"\s+", " ", str(text or "").strip()).lower()


def _merge_fields(target: dict, src: dict) -> None:
    """重复词：保留目标条目，用来源补空字段；usage 两边都有时用「；」拼接。"""
    for field in ("phonetic", "pos", "example", "example_cn"):
        if not target.get(field) and src.get(field):
            target[field] = src[field]
    usage = src.get("usage")
    if usage:
        old = target.get("usage") or ""
        if not old:
            target["usage"] = usage
        elif usage not in old:
            target["usage"] = f"{old}；{usage}"


def _ket_row(w: dict, key: str) -> dict:
    en = w.get("term") or ""
    cn = w.get("meaning") or w.get("usage") or ""
    alt = ""
    alt_cn = ""
    if key == "ksyn":
        # 同义库没有独立释义：term / alt 各自「英文 中文」混排
        en, term_cn = _split_syn_pair(w.get("term"))
        cn = term_cn or cn
        alt, alt_cn = _split_syn_pair(w.get("alt"))
    row = {
        "id": w["id"],
        "en": en,
        "cn": cn,
        "phonetic": w.get("phonetic") or "",
        "pos": w.get("pos") or "",
        "example": w.get("example") or "",
        "example_cn": w.get("example_cn") or "",
        "category": w.get("grp") or w.get("category") or "",
        "audio": "",
    }
    if w.get("usage"):
        row["usage"] = w["usage"]
    if alt:
        row["alt"] = alt
    if alt_cn:
        row["alt_cn"] = alt_cn
    return row


def _merge_ket_bimo(old: dict) -> tuple[list[dict], list[dict], int]:
    """核心词 + 易混词 → 必默；返回 (词表, 分组, 丢弃的重复条数)。"""
    rows: list[dict] = []
    by_key: dict[str, dict] = {}
    dropped = 0

    def add(row: dict) -> None:
        nonlocal dropped
        key = _norm_en(row["en"])
        if key in by_key:
            _merge_fields(by_key[key], row)
            dropped += 1
            return
        by_key[key] = row
        rows.append(row)

    for w in old["words"]["kword"]:
        add(_ket_row(w, "kword"))

    groups = [dict(g) for g in old.get("groups", {}).get("kword", [])]
    names = {g.get("name") for g in groups}
    for w in old["words"]["kconfuse"]:
        row = _ket_row(w, "kconfuse")
        if row["category"] and not row["category"].startswith(KET_MERGE_PREFIX):
            row["category"] = KET_MERGE_PREFIX + row["category"]
        add(row)

    for g in old.get("groups", {}).get("kconfuse", []):
        name = g.get("name") or g.get("key") or ""
        prefixed = KET_MERGE_PREFIX + name
        if name and prefixed not in names:
            item = dict(g)
            item["key"] = prefixed
            item["name"] = prefixed
            groups.append(item)
            names.add(prefixed)
    return rows, groups, dropped


def _report_ket_dups(banks: dict) -> None:
    """跨库重复只报告、不删除（与 PET 现状一致，避免丢掌握度）。"""
    seen: dict[str, list[str]] = defaultdict(list)
    for key in ("kword", "kcore", "kphrase"):
        for w in banks[key]:
            seen[_norm_en(w["en"])].append(key)
    dup = {k: v for k, v in seen.items() if len(v) > 1}
    if dup:
        sample = "、".join(f"{k}({'/'.join(v)})" for k, v in list(dup.items())[:5])
        print(f"KET 跨库重复 {len(dup)} 条（不自动删）：{sample}")


def _move_ket_phrases(banks: dict) -> dict[str, int]:
    """必默里带空格的词组（多词）移入固定搭配。

    同一英文已存在于固定搭配时合并字段并丢弃必默里的重复条目；
    留下的条目沿用原 id，掌握度/错题记录不串号（固定搭配不考拼写）。
    """
    keep: list[dict] = []
    by_key = {_norm_en(w["en"]): w for w in banks["kphrase"]}
    moved = merged = 0
    for w in banks["kword"]:
        if not re.search(r"\s", str(w.get("en") or "").strip()):
            keep.append(w)
            continue
        key = _norm_en(w["en"])
        hit = by_key.get(key)
        if hit is None:
            banks["kphrase"].append(w)
            by_key[key] = w
            moved += 1
        else:
            _merge_fields(hit, w)
            merged += 1
    banks["kword"] = keep
    return {"moved": moved, "merged": merged}


def convert_ket(banks: dict, groups: dict, meta: dict) -> dict:
    old = _load_js(SRC_KET, "KET_DATA")
    rows, kword_groups, dropped = _merge_ket_bimo(old)
    banks["kword"] = rows
    groups["kword"] = kword_groups
    meta["kword"] = len(rows)
    for key in ("kcore", "kphrase", "ksyn"):
        rows = [_ket_row(w, key) for w in old["words"][key]]
        banks[key] = rows
        meta[key] = len(rows)
        groups[key] = old.get("groups", {}).get(key, [])
    move = _move_ket_phrases(banks)
    meta["kword"] = len(banks["kword"])
    meta["kphrase"] = len(banks["kphrase"])
    _report_ket_dups(banks)
    return {
        "kword_src": len(old["words"]["kword"]),
        "kconfuse_src": len(old["words"]["kconfuse"]),
        "kword_merged": len(banks["kword"]),
        "dropped": dropped,
        "moved": move["moved"],
        "merged": move["merged"],
    }


def convert_irregular(banks: dict, meta: dict, path: Path = IRREGULAR_SRC) -> dict:
    """不规则动词表 → PET / KET 各一个「动变」词库。

    字段：en=原型、cn=解释、past=过去式、pp=过去分词。
    两边内容相同，id 分别用 pv / kv 前缀，掌握度与错题互不串号。
    """
    if not path.exists():
        raise SystemExit(f"缺少不规则动词表 {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise SystemExit(f"{path.name} 应为非空数组")
    seen: set[str] = set()
    for idx, item in enumerate(data, start=1):
        en = str(item.get("原型") or "").strip()
        cn = str(item.get("解释") or "").strip()
        past = str(item.get("过去式") or "").strip()
        pp = str(item.get("过去分词") or "").strip()
        if not (en and cn and past and pp):
            raise SystemExit(f"{path.name} 第 {idx} 条缺少字段（原型/解释/过去式/过去分词）")
        key = _norm_en(en)
        if key in seen:
            raise SystemExit(f"{path.name} 原型重复：{en}")
        seen.add(key)
    for bank, prefix in IRREGULAR_BANKS:
        rows = []
        for idx, item in enumerate(data, start=1):
            rows.append({
                "id": f"{prefix}{idx:03d}",
                "en": str(item["原型"]).strip(),
                "cn": str(item["解释"]).strip(),
                "past": str(item["过去式"]).strip(),
                "pp": str(item["过去分词"]).strip(),
                "phonetic": "",
                "pos": "v.",
                "example": "",
                "example_cn": "",
                "category": "",
                "audio": "",
            })
        banks[bank] = rows
        meta[bank] = len(rows)
    return {"count": len(data)}


def apply_pet_additions(banks: dict, meta: dict, path: Path = PET_ADDITIONS) -> dict:
    """把人工补充词条并入 PET 高频 / 固搭，并按英文与现有四库去重。

    补充源只保存新增内容（data-src 可追溯）；构建时再和 bimo/gaopin/guding/tongyi
    比对，撞词直接跳过，保证旧站数据仍是唯一事实来源。id 用 gx/dx 前缀，
    与旧站数字 id 不冲突，掌握度/错题记录不串号。
    """
    stats = {"added": 0, "skipped": 0, "details": []}
    if not path.exists():
        print(f"提示：未找到 PET 补充词条 {path}，跳过")
        return stats
    data = json.loads(path.read_text(encoding="utf-8"))
    existing: dict[str, str] = {}
    for key in PET_SRC_BANKS:
        for w in banks[key]:
            existing.setdefault(_norm_en(w["en"]), key)
    existing_ids = {w["id"] for rows in banks.values() for w in rows}
    id_prefix = {"gaopin": "gx", "guding": "dx"}

    for bank, prefix in id_prefix.items():
        rows = data.get(bank, [])
        if not isinstance(rows, list):
            raise SystemExit(f"{path.name} 的 {bank} 不是数组")
        for idx, item in enumerate(rows, start=1):
            en = str(item.get("en") or "").strip()
            key = _norm_en(en)
            if not en or not key:
                raise SystemExit(f"{path.name} 的 {bank} 第 {idx} 条缺少英文")
            missing = [f for f in ("pos", "cn", "example") if not str(item.get(f) or "").strip()]
            if missing:
                raise SystemExit(f"补充词条 {en} 缺少字段：{'/'.join(missing)}")
            if key in existing:
                stats["skipped"] += 1
                stats["details"].append(f"{en}(已在 {existing[key]})")
                continue
            row_id = f"{prefix}{idx:03d}"
            if row_id in existing_ids:
                raise SystemExit(f"补充词条 id 冲突：{row_id}")
            banks[bank].append({
                "id": row_id,
                "en": en,
                "cn": str(item.get("cn") or "").strip(),
                "phonetic": str(item.get("phonetic") or "").strip(),
                "pos": str(item.get("pos") or "").strip(),
                "example": str(item.get("example") or "").strip(),
                "example_cn": str(item.get("example_cn") or "").strip(),
                "category": str(item.get("category") or "补充"),
                "audio": "",
            })
            existing[key] = bank
            existing_ids.add(row_id)
            stats["added"] += 1
        meta[bank] = len(banks[bank])

    print(
        f"PET 补充词条：新增 {stats['added']} 条"
        f"（撞现有词库跳过 {stats['skipped']} 条）"
    )
    if stats["details"]:
        print("  跳过： " + "、".join(stats["details"][:12])
              + (" …" if len(stats["details"]) > 12 else ""))
    return stats


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="只校验不写文件")
    args = ap.parse_args()

    banks: dict[str, list[dict]] = {}
    groups: dict[str, list[dict]] = {}
    meta: dict[str, int] = {}
    book = load_pet_book(PET_BOOK)
    if not book:
        print(f"提示：未找到 PET 核心词书 {PET_BOOK}，PET/KET 释义保持旧站原值")
    convert_pet(banks, groups, meta)
    stats = convert_ket(banks, groups, meta)
    irregular = convert_irregular(banks, meta)
    book_hits = {"matched": 0, "updated": 0, "dirty": 0, "example": 0}
    for key in ("bimo", "gaopin", "kword", "kcore"):
        part = apply_book_to_rows(banks[key], book)
        for field in book_hits:
            book_hits[field] += part[field]
    apply_pet_additions(banks, meta)
    junior_banks, junior_stats = build_junior_banks(book, banks)
    for key, rows in junior_banks.items():
        if rows:
            banks[key] = rows
            meta[key] = len(rows)
    if book_hits["matched"]:
        print(
            "核心词书回填（PET/KET 单库）：命中 {matched} · 释义更新 {updated} · "
            "脏释义跳过 {dirty} · 补空例句 {example}".format(**book_hits)
        )
    print(
        "KET 必默合并：核心词 {kword_src} + 易混词 {kconfuse_src} → {kword_merged}"
        "（去重 {dropped} 条）".format(**stats)
    )
    print(
        "KET 必默多词词组移入固定搭配：{moved} 条"
        "（与既有固搭重复合并 {merged} 条）".format(**stats)
    )
    print(
        "不规则动词（动变）：PET / KET 各 1 库，共 {count} 条（题型：选择题 / 默写题）"
        .format(**irregular)
    )
    if junior_stats:
        print(
            "初中英语（备考）：修正 OCR 词头 {fixed} · 跳过短语 {skipped_phrase} · "
            "跳过缩写 {skipped_abbreviation} · 合并重复 {merged}".format(**junior_stats)
        )

    # 校验：ID 唯一、跨库无重复、计数与 meta 一致
    seen: set[str] = set()
    for key, rows in banks.items():
        ids = [w["id"] for w in rows]
        assert len(ids) == len(set(ids)), f"{key} 内 id 重复"
        dup = seen & set(ids)
        assert not dup, f"{key} 跨库重复 id: {list(dup)[:5]}"
        seen |= set(ids)
        assert meta[key] == len(ids), f"{key} 计数不符: {meta[key]} != {len(ids)}"
        assert rows, f"{key} 空库"
    ket_keys = {k for k in banks if BANK_META[k]["exam"] == "ket"}
    assert set(KET_BANKS) == ket_keys, f"KET 词库应只有 {KET_BANKS}，实际 {sorted(ket_keys)}"

    # 同义库必须成对：题面/选项只用纯英文，中文只做释义
    broken_pet = [
        w["id"] for w in banks["tongyi"]
        if not (w.get("en") and w.get("cn") and w.get("alt") and w.get("alt_cn"))
    ]
    assert not broken_pet, f"tongyi 字段不完整: {broken_pet[:5]}"
    broken_ket = [
        w["id"] for w in banks["ksyn"]
        if not (w.get("en") and w.get("alt"))
    ]
    assert not broken_ket, f"ksyn 字段不完整（缺英文原短语或同义短语）: {broken_ket[:8]}"

    doc = {
        "exams": EXAMS,
        "bankMeta": {k: BANK_META[k] for k in banks},
        "banks": banks,
        "groups": groups,
        "meta": meta,
    }
    pet_n = sum(len(banks[k]) for k in BANKS)
    ket_n = sum(len(banks[k]) for k in KET_BANKS)
    junior_keys = [k for k in ("jbimo", "jgaopin") if k in banks]
    junior_n = sum(len(banks[k]) for k in junior_keys)
    print(
        f"校验通过：PET {pet_n} 条（{len(BANKS)} 库） · KET {ket_n} 条（{len(KET_BANKS)} 库）"
        f" · 初中英语 {junior_n} 条（{len(junior_keys)} 库） · 合计 {pet_n + ket_n + junior_n}"
    )

    if args.dry:
        print("dry run，未写出")
        return 0

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"已写出 {OUT}（{OUT.stat().st_size // 1024} KB）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
