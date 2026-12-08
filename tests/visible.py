"""HTML을 유저가 보는 것(글 · 순서 · 링크 · 이미지 alt)으로만 읽는다.

태그 이름 · class · 래퍼 div 같은 HTML 세부는 결과에 남기지 않는다.
글은 블록 요소 경계에서만 나눠, 래퍼가 늘거나 줄어도 같은 조각이 나오게 한다.
"""
import re
from html.parser import HTMLParser

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}
HIDDEN = {"script", "style", "svg", "noscript", "template", "head"}
BLOCK = {"address", "article", "aside", "blockquote", "br", "dd", "div", "dl",
         "dt", "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4",
         "h5", "h6", "header", "hr", "li", "main", "nav", "ol", "p", "pre",
         "section", "table", "td", "th", "tr", "ul", "time", "button", "label",
         "option", "select", "textarea"}


class Node:
    def __init__(self, tag, attrs):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def walk(self):
        yield self
        for c in self.children:
            if isinstance(c, Node):
                yield from c.walk()

    def find_all(self, tag=None, **attrs):
        out = []
        for n in self.walk():
            if tag and n.tag != tag:
                continue
            if all(n.attrs.get(k.rstrip("_").replace("_", "-")) == v for k, v in attrs.items()):
                out.append(n)
        return out

    def find(self, tag=None, **attrs):
        found = self.find_all(tag, **attrs)
        return found[0] if found else None


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("document", {})
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, [(k, v if v is not None else "") for k, v in attrs])
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag, [(k, v or "") for k, v in attrs]))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def parse(html):
    if isinstance(html, bytes):
        html = html.decode("utf-8")
    p = _Parser()
    p.feed(html)
    p.close()
    return p.root


def _norm(s):
    return re.sub(r"\s+", " ", s).strip()


def chunks(node):
    """보이는 글 조각 목록(문서 순서). 블록 요소 경계에서만 나눈다."""
    out, buf = [], []

    def flush():
        t = _norm("".join(buf))
        if t:
            out.append(t)
        buf.clear()

    def visit(n):
        if isinstance(n, str):
            buf.append(n)
            return
        if n.tag in HIDDEN:
            return
        block = n.tag in BLOCK
        if block:
            flush()
        if n.tag == "input" and n.attrs.get("type") in ("submit", "button"):
            buf.append(" %s " % (n.attrs.get("value") or "Submit"))
        for c in n.children:
            visit(c)
        if block:
            flush()

    visit(node)
    flush()
    return out


def text(node):
    return " ".join(chunks(node))


def links(node):
    """[(보이는 글, href)] 문서 순서. 글이 없으면 aria-label."""
    out = []
    for a in node.find_all("a"):
        if "href" not in a.attrs:
            continue
        label = text(a) or a.attrs.get("aria-label", "")
        out.append([label, a.attrs["href"]])
    return out


def images(node):
    return [img.attrs.get("alt", "") for img in node.find_all("img")]


def main(html):
    root = parse(html)
    return root.find("main") or root.find("body") or root


def page_view(html):
    """화면 본문(main)의 글 · 링크 · 이미지 alt."""
    m = main(html)
    return {"text": chunks(m), "links": links(m), "images": images(m)}
