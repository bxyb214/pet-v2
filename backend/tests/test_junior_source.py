"""初中英语词书：OCR 词头修正、释义清洗、去重与跳过规则。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "tools"))

from junior_clean import clean_definition
from junior_source import (
    _make_id,
    clean_headword,
    fix_headword,
    load_junior_entries,
    normalize_example,
)


def test_clean_headword_repairs_missing_letter():
    defs = {"language": "语言"}
    assert fix_headword("xample", "", {}) == "example"
    assert clean_headword("Ianguage", defs) == "language"
    assert fix_headword("SUICCeSS", "", {}) == "success"
    assert clean_headword("unpleasant*J", {}) == "unpleasant"


def test_clean_headword_keeps_proper_nouns():
    assert clean_headword("China", {}) == "China"
    assert clean_headword("I", {}) == "I"
    assert clean_headword("Monday", {}) == "Monday"


def test_fix_headword_uses_definition_context():
    assert fix_headword("ven", "烤箱；炉子", {}) == "oven"
    assert fix_headword("ven", "甚至；连", {}) == "even"
    assert fix_headword("pen", "打开；开启", {}) == "open"
    assert fix_headword("at", "吃；吃饭", {}) == "eat"
    assert fix_headword("i", "最初的；原始的", {}) == "original"


def test_clean_definition_strips_ocr_noise():
    assert clean_definition("[frefladi.新鲜的；新的；新近]") == "新鲜的；新的；新近"
    assert clean_definition("n./r. 审查；复习；评论") == "审查；复习；评论"
    assert clean_definition("［slept-slept睡（眠）") == "睡（眠）"
    assert clean_definition("［pl.］详情，细节") == "详情，细节"
    assert clean_definition("病人 adj，.有耐心") == "病人有耐心"
    assert clean_definition("秘密n.〈英〉地铁") == "秘密；地铁"
    # 正常释义与单字母词头不动
    assert clean_definition("X射线") == "X射线"
    assert clean_definition("T恤衫") == "T恤衫"
    assert clean_definition("李节") == "季节"


def _write_book(tmp_path: Path, entries: list[dict]) -> Path:
    path = tmp_path / "junior.json"
    path.write_text(json.dumps({"entries": entries}, ensure_ascii=False), encoding="utf-8")
    return path


def test_load_junior_entries_skips_and_merges(tmp_path):
    path = _write_book(tmp_path, [
        {"word": "xample", "pos_meaning": "n 例子", "section": "A",
         "example": "This is an example. 这是一个例子。"},
        {"word": "bus stop", "pos_meaning": "n 公交站"},
        {"word": "a.m.", "pos_meaning": "adv 上午"},
        {"word": "", "pos_meaning": "n 空"},
        {"word": "example", "pos_meaning": "n 例子；榜样", "section": "A"},
        {"word": "hover", "pos_meaning": "n 悬停"},
    ])
    rows, stats = load_junior_entries(path, {})
    assert [r["en"] for r in rows] == ["example", "hover"]
    assert next(r for r in rows if r["en"] == "example")["cn"] == "例子；榜样"
    assert stats["skipped_phrase"] == 1
    assert stats["skipped_abbreviation"] == 1
    assert stats["skipped_empty"] == 1
    assert stats["merged"] == 1
    assert stats["fixed"] == 1
    for row in rows:
        assert row["cn"]
        assert row["phonetic"] == ""


def test_make_id_disambiguates():
    used: set[str] = set()
    assert _make_id("jbimo", "ice cream", used) == "junior-jbimo-ice-cream"
    assert _make_id("jbimo", "ice-cream", used) == "junior-jbimo-ice-cream-2"
    assert len(used) == 2


def test_normalize_example_drops_ocr_fragments():
    assert normalize_example({"example": "371"}, "million") == ("", "")
    assert normalize_example({"example": "adi"}, "polite") == ("", "")
    example, example_cn = normalize_example(
        {"example": "People want to grow crops. 人们想种庄稼。"}, "crop"
    )
    assert example == "People want to grow crops."
    assert example_cn == "人们想种庄稼。"
