"""富文本清洗：只保留阅读排版需要的标签，去掉脚本、样式与全部属性。"""
from __future__ import annotations

import html as _html
import re
from html.parser import HTMLParser

ALLOWED = {
    "p", "div", "br", "strong", "b", "em", "i", "u", "s",
    "h2", "h3", "h4", "ul", "ol", "li", "blockquote",
}
VOID = {"br"}
DROP_CONTENT = {"script", "style", "iframe", "object", "embed", "noscript", "template", "svg"}


class _Sanitizer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.stack: list[str] = []
        self.drop: str | None = None
        self.drop_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if self.drop is not None:
            if tag == self.drop:
                self.drop_depth += 1
            return
        if tag in DROP_CONTENT:
            self.drop, self.drop_depth = tag, 1
            return
        if tag not in ALLOWED:
            return
        self.out.append(f"<{tag}>")
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.drop is not None:
            return
        tag = tag.lower()
        if tag in ALLOWED and tag in VOID:
            self.out.append(f"<{tag}>")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self.drop is not None:
            if tag == self.drop:
                self.drop_depth -= 1
                if self.drop_depth <= 0:
                    self.drop, self.drop_depth = None, 0
            return
        if tag in VOID or tag not in ALLOWED:
            return
        if tag not in self.stack:
            return
        while self.stack:
            top = self.stack.pop()
            self.out.append(f"</{top}>")
            if top == tag:
                break

    def handle_data(self, data: str) -> None:
        if self.drop is not None:
            return
        self.out.append(_html.escape(data, quote=False))

    def handle_comment(self, data: str) -> None:
        return

    def result(self) -> str:
        # 补齐未闭合标签
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        return "".join(self.out)


def sanitize_html(raw: str, limit: int = 200_000) -> str:
    """返回只含白名单标签、无属性的 HTML；超长内容抛 ValueError。"""
    if len(raw) > limit:
        raise ValueError("内容过长")
    parser = _Sanitizer()
    parser.feed(raw)
    parser.close()
    return parser.result().strip()


def is_blank(html: str) -> bool:
    """去掉标签后没有可见文字（只剩空段落/换行）。"""
    text = re.sub(r"<[^>]*>", "", html)
    return not _html.unescape(text).strip()
