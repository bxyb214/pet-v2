"""教材词书解析工具测试：词性/释义拆分、脏数据清理、例句拆分、回填规则。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "tools"))

from vocab_source import (
    apply_book_fields,
    book_entry,
    definition_is_clean,
    is_single_word,
    normalize_phonetic,
    parse_pos_meaning,
    split_en_cn,
    split_example,
)


def test_split_en_cn():
    assert split_en_cn("wonderful restaurant 绝佳餐厅") == ("wonderful restaurant", "绝佳餐厅")
    assert split_en_cn("members aged 12-18 年龄在 12-18 岁") == ("members aged 12-18", "年龄在 12-18 岁")
    assert split_en_cn("10 米高的悬崖") == ("", "10 米高的悬崖")
    assert split_en_cn("plain english") == ("plain english", "")


def test_parse_single_pos():
    assert parse_pos_meaning("n 能力") == ("n", "能力")
    assert parse_pos_meaning("adj 有能力的") == ("adj", "有能力的")


def test_parse_multi_pos():
    assert parse_pos_meaning("prep 关于 adv 大约") == ("prep/adv", "关于；大约")
    assert parse_pos_meaning("n 刷子 v 刷，梳；轻拂") == ("n/v", "刷子；刷，梳；轻拂")


def test_parse_slash_pos():
    assert parse_pos_meaning("n/v 尊重；尊敬") == ("n/v", "尊重；尊敬")
    assert parse_pos_meaning("pron/det 另一，又一") == ("pron/det", "另一，又一")


def test_parse_ocr_alias():
    assert parse_pos_meaning("adi.相当于⋯价值；值得⋯n.价值") == ("adj/n", "相当于⋯价值；值得⋯；价值")
    assert parse_pos_meaning("adr.还，仍然adji.静止") == ("adv/adj", "还，仍然；静止")


def test_parse_dot_between_pos():
    assert parse_pos_meaning("adi./pron.这，这个") == ("adj/pron", "这，这个")


def test_parse_strips_form_brackets():
    assert parse_pos_meaning("v. ［sat-sat, sitting］坐；坐洛") == ("v", "坐；坐洛")
    assert parse_pos_meaning("n. ［won-won, winning」获胜") == ("n", "获胜")
    assert parse_pos_meaning("［ate-eatenj吃") == ("", "吃")


def test_parse_strips_leading_ocr_junk():
    assert parse_pos_meaning("Temptiladi空的；空闲的；空虚的") == ("", "空的；空闲的；空虚的")
    assert parse_pos_meaning("brlln. ［U,C食用油") == ("", "食用油")
    # 两三个字母的缩写是释义本身，不能当垃圾清掉
    assert parse_pos_meaning("USA 美国") == ("", "美国")
    assert parse_pos_meaning("TV 电视") == ("", "TV 电视")


def test_parse_cuts_exercise_and_forms():
    assert parse_pos_meaning("n 动画片Exercise 01一、根据英文描述")[1] == "动画片"
    assert parse_pos_meaning("v 遇见；会面过 met") == ("v", "遇见；会面")
    assert parse_pos_meaning("adj 头晕目眩的；使人眩晕的比 dizzier最 dizziest") == (
        "adj",
        "头晕目眩的；使人眩晕的",
    )


def test_parse_truncates_glued_entries():
    assert parse_pos_meaning("n 室友rubbish bin垃圾桶") == ("n", "室友")
    assert parse_pos_meaning("n 钱包put on穿上") == ("n", "钱包")
    assert parse_pos_meaning("n 健康get/keep fit变得/保持健康") == ("n", "健康")
    assert parse_pos_meaning("n 消息mobile (phone)手机") == ("n", "消息")
    assert parse_pos_meaning("n 打电话；电话call (sb.) back（给某人）回电话") == ("n", "打电话；电话")


def test_parse_keeps_parenthesised_notes():
    assert parse_pos_meaning("n 重量（kg）") == ("n", "重量（kg）")
    assert parse_pos_meaning("n 别名（alias）") == ("n", "别名（alias）")
    assert parse_pos_meaning("n 孙子（女）；外孙（女）grand(d)ad") == ("n", "孙子（女）；外孙（女）")


def test_dirty_definition_detected():
    assert not definition_is_clean("沐日光浴take a trip去旅行taxi rank出租车候客区")
    assert not definition_is_clean("Temptiladi空的；空闲的；空虚的")
    assert definition_is_clean("风俗；惯例；[pl.] 海关；关税")
    assert definition_is_clean("年龄；时代（ages 长时间）")


def test_normalize_phonetic():
    assert normalize_phonetic("[əˈbɪləti]") == "/əˈbɪləti/"
    assert normalize_phonetic("/əˈbɪləti/") == "/əˈbɪləti/"
    assert normalize_phonetic("ˈkæm.ər.ə") == "/ˈkæm.ər.ə/"
    # 两条音标串在一起时只取第一条
    assert normalize_phonetic("[əˈraɪv] [ɑːt]") == "/əˈraɪv/"


def test_split_example_with_book_prefix():
    raw = "psychologyn. 心理学 He graduated from York University. 他毕业于约克大学。"
    assert split_example(raw, "psychology") == ("He graduated from York University.", "他毕业于约克大学。")
    assert split_example("The film is about a small girl. 这部电影是关于一个小女孩的。", "about") == (
        "The film is about a small girl.",
        "这部电影是关于一个小女孩的。",
    )


def test_is_single_word():
    assert is_single_word("address")
    assert is_single_word("T-shirt")
    assert is_single_word("exam(ination)")
    assert not is_single_word("bus station")
    assert not is_single_word("  ")


def test_apply_book_fields_override_and_fill():
    entry = {
        "_cn": "住处；膳宿",
        "_pos": "n",
        "_definition_clean": True,
        "_phonetic": "/əˌkɒməˈdeɪʃn/",
        "_example": "We need to book our accommodation.",
        "_example_cn": "我们需要预订住宿。",
        "collocation": "student accommodation",
    }
    row = {
        "cn": "住宿",
        "pos": "n.",
        "phonetic": "",
        "example": "Existing example.",
        "example_cn": "现有例句。",
        "collocation": "",
    }
    result = apply_book_fields(row, entry)
    assert result == {"definition": True, "example": False, "dirty": False}
    assert row["cn"] == "住处；膳宿"
    assert row["pos"] == "n"
    assert row["phonetic"] == "/əˌkɒməˈdeɪʃn/"
    assert row["example"] == "Existing example."  # 例句只补空
    assert row["collocation"] == "student accommodation"


def test_apply_book_fields_keeps_definition_when_dirty():
    entry = {"_cn": "脏数据", "_pos": "n", "_definition_clean": False, "_phonetic": "/x/"}
    row = {"cn": "原释义", "pos": "n.", "phonetic": "", "example": "", "example_cn": ""}
    result = apply_book_fields(row, entry)
    assert result["dirty"] is True
    assert row["cn"] == "原释义"
    assert row["phonetic"] == "/x/"


def test_book_entry_repairs_trailing_n():
    book = {"accommodatio": {"_cn": "住处"}}
    assert book_entry(book, "accommodation") == {"_cn": "住处"}
    assert book_entry(book, "accommodations") is None
