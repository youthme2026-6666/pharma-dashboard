"""把各种格式的管线文件转成带表格分隔的文字：HTML（含 SEC 申报）、PDF、Excel。只用标准库（PDF 用 pypdf，导入放在函数里）。"""
import html as H
import io
import re
import zipfile
from html.parser import HTMLParser
from xml.etree import ElementTree as ET


class _Text(HTMLParser):
    """HTML -> 文字：表格一行一行，单元格用 | 隔开（空单元格也保留，表头和数据的列才对得上）；块元素换行。"""
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "section", "article", "ul", "ol", "dt", "dd"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.cell, self.row, self.in_cell, self.skip, self.span = [], [], None, False, 0, 1

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.in_cell, self.cell = True, []
            try:
                self.span = max(1, min(int(dict(attrs).get("colspan") or 1), 12))
            except ValueError:
                self.span = 1
        elif tag in self.BLOCK:
            (self.cell if self.in_cell else self.out).append("\n" if not self.in_cell else " ")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)
        elif tag in ("td", "th"):
            t = re.sub(r"\s+", " ", "".join(self.cell)).strip()
            if self.row is not None:
                self.row.extend([t] + [""] * (self.span - 1))
            self.in_cell = False
        elif tag == "tr":
            row = self.row or []
            while row and not row[-1]:
                row.pop()
            if any(row):
                self.out.append("\n" + " | ".join(row) + "\n")
            self.row = None
        elif tag in self.BLOCK and not self.in_cell:
            self.out.append("\n")

    def handle_data(self, d):
        if not self.skip:
            (self.cell if self.in_cell else self.out).append(d)


def tidy(t):
    t = t.replace("​", "").replace("\xa0", " ").replace(" ", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r" *\n *", "\n", t)
    return re.sub(r"\n{2,}", "\n", t).strip()


def html_text(raw):
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", "replace")
    p = _Text()
    p.feed(raw)
    p.close()
    return tidy("".join(p.out))


def pdf_text(raw):
    """PDF -> 文字，每页前面加“=== page N”。管线图常把阶段写在页眉，按页保留才能对上。"""
    from pypdf import PdfReader          # 只有读 PDF 时才需要
    r = PdfReader(io.BytesIO(raw))
    out = []
    for i, pg in enumerate(r.pages, start=1):
        try:
            t = pg.extract_text() or ""
        except Exception as e:  # noqa: BLE001 —— 个别页面读不出来不影响其他页
            t = "（这一页读不出文字：%s）" % type(e).__name__
        out.append("=== page %d\n%s" % (i, t))
    return tidy("\n".join(out))


_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def _col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def xlsx_text(raw):
    """Excel -> 文字：每张表“=== sheet N”，每行单元格按列号放（空单元格留空，不让后面的值往前挪）。"""
    z = zipfile.ZipFile(io.BytesIO(raw))
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", _NS):
            shared.append("".join(t.text or "" for t in si.iter("{%s}t" % _NS["m"])))
    out = []
    sheets = sorted((n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n)),
                    key=lambda n: int(re.search(r"(\d+)\.xml$", n).group(1)))
    for k, name in enumerate(sheets, start=1):
        out.append("=== sheet %d" % k)
        root = ET.fromstring(z.read(name))
        for row in root.iter("{%s}row" % _NS["m"]):
            cells = {}
            for c in row.findall("m:c", _NS):
                v = c.find("m:v", _NS)
                isv = c.find("m:is", _NS)
                if c.get("t") == "s" and v is not None:
                    val = shared[int(v.text)]
                elif isv is not None:
                    val = "".join(t.text or "" for t in isv.iter("{%s}t" % _NS["m"]))
                else:
                    val = v.text if v is not None else ""
                cells[_col(c.get("r"))] = re.sub(r"\s+", " ", val or "").strip()
            if any(cells.values()):
                out.append(" | ".join(cells.get(i, "") for i in range(max(cells) + 1)))
    return tidy("\n".join(out))


def links(raw, base=""):
    """网页里的链接：[(绝对地址, 文字)]。"""
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", "replace")
    out = []
    for m in re.finditer(r"<a\b[^>]*href=[\"']([^\"'#]+)[\"'][^>]*>(.*?)</a>", raw, re.I | re.S):
        href = H.unescape(m.group(1)).strip()
        if href.startswith("//"):
            href = "https:" + href
        elif href.startswith("/") and base:
            href = re.match(r"https?://[^/]+", base).group(0) + href
        elif not href.startswith("http") and base:
            href = base.rsplit("/", 1)[0] + "/" + href
        out.append((href, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(2))).strip()))
    return out
