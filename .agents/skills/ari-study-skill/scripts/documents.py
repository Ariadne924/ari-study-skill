"""PDF text layer, page structure and conservative cleanup."""
from collections import Counter, defaultdict
from pathlib import Path
import math
import re
import tempfile

from slides import ppt_pages, pptx_pages

CHAPTER = re.compile(r"^(?:第\s*[零〇一二两三四五六七八九十百\d]+\s*(?:[章节讲篇]|单元)|"
                     r"(?:chapter|lecture|unit|part)\s+[0-9IVXLCDM]+\b)", re.I)
SECTION = re.compile(r"^(?:\d+(?:\.\d+){1,4}(?=[\s、:：\u4e00-\u9fff])|§\s*\d+)")
PAGE = re.compile(r"^(?:[-–—]\s*)?(?:第\s*|page\s*)?\d+(?:\s*(?:/|of)\s*\d+)?\s*(?:页|[-–—])?$", re.I)


def bookmarks(reader):
    by_page = defaultdict(list)

    def visit(items, level):
        for item in items:
            if isinstance(item, list):
                visit(item, level+1)
            else:
                number = reader.get_destination_page_number(item)
                if number is not None and number >= 0:
                    by_page[number+1].append((level, str(item.title)))
    try:
        visit(reader.outline, 1)
    except Exception as exc:
        by_page[0].append((0, f"PDF 书签不完整 ({type(exc).__name__})"))
    return by_page


def pdf_pages(path):
    from pypdf import PdfReader
    with path.open("rb") as stream:
        reader = PdfReader(stream)
        if reader.is_encrypted and not reader.decrypt(""):
            raise ValueError("PDF 加密，请提供可读取的版本")
        toc = bookmarks(reader)
        labels = reader.page_labels if "/PageLabels" in reader.root_object else None
        for n, page in enumerate(reader.pages, 1):
            flags = {"PDF 文本层，公式顺序和上下标需核对，非文本图形未读取"}
            if n == 1 and toc.get(0):
                flags.add(toc[0][0][1])
            try:
                raw = page.extract_text() or ""
                if "/Resources" in page and "/XObject" in page["/Resources"]:
                    flags.add("未解析外部图形对象")
            except Exception as exc:
                raw = ""
                flags.add(f"本页提取失败 ({type(exc).__name__})")
            yield "", raw, flags, toc[n], labels[n-1] if labels else None


def clean(raw):
    # Preserve indentation, paragraph boundaries, repeated terms and math operators.
    lines = []
    for line in raw.replace("\u200b", "").replace("\ufeff", "").splitlines():
        line = line.rstrip()
        if line or (lines and lines[-1]):
            lines.append(line)
    return "\n".join(lines).strip("\n")


def margin_key(line, number):
    # Exported slides sometimes paint the same page number twice.
    return re.sub(rf"\s+(?:{number}{number}|{number})$", " #", line.strip())


def trim_margins(pages):
    counts = [Counter(), Counter()]
    for p in pages:
        lines = p["text"].splitlines()
        if len(lines) >= 3:
            for i in (0, -1):
                counts[i][margin_key(lines[i], p["page"])] += 1
    for p in pages:
        lines = p["text"].splitlines()
        if len(lines) < 3:
            continue
        for i in (-1, 0):
            edge = lines[i].strip()
            key = margin_key(edge, p["page"])
            repeated = counts[i][key] >= max(3, math.ceil(.7 * len(pages)))
            # Remove only recognizable running furniture. Never drop arbitrary definitions.
            furniture = key.endswith(" #") or re.search(
                r"©|copyright|版权所有|大学|university|学院|课程讲义|lecture notes", edge, re.I)
            labelled = bool(re.search(r"page|第|页|of", edge, re.I))
            if ((PAGE.fullmatch(edge) and labelled) or
                    (repeated and furniture and len(edge) <= 80
                    and not CHAPTER.match(edge) and not re.search(r"[+=≤≥∑$]", edge))):
                if edge and (not edge.isdigit() or int(edge) == p["page"]):
                    p.setdefault("margins", []).append(lines.pop(i))
                    p["headings"] = [h for h in p["headings"] if h[1] != edge]
        p["text"] = "\n".join(lines).strip("\n")


def parse(path):
    suffix = path.suffix.lower()
    is_pdf = suffix == ".pdf"
    if is_pdf:
        source = pdf_pages(path)
    else:
        slides = {".pptx": pptx_pages, ".ppt": ppt_pages}[suffix]
        source = ((t, r, f, [], None) for t, r, f in slides(path))
    pages, chapter, hierarchy = [], path.stem, []
    toc_active = False
    for n, (title, raw, flags, marks, label) in enumerate(source, 1):
        content = clean(raw)
        if not content.strip():
            flags.add("无法提取可读文本，禁止补全")
        if re.search(r'[\ufffd\x00\ue000-\uf8ff]|\(cid:\d+\)|(?m:^[!"#$%&]{3,}$)', raw):
            flags.add("疑似缺字或字体编码异常")
        title_lines = [s.strip() for s in title.splitlines() if s.strip()]
        title = " ".join(title.split())
        headings = []
        for level, value in marks:
            toc_active = True
            hierarchy = hierarchy[:level-1] + [value]
            headings.append([level, value])
            if level == 1:
                chapter = value
        candidates = [s.strip() for s in content.splitlines() if s.strip()][:5]
        for line in (title_lines or candidates):
            if len(line) > 100 or not line:
                continue
            if CHAPTER.match(line) and not marks and not toc_active:
                if not re.match(r"^第[^章讲篇]+节", line):
                    chapter, hierarchy = line, [line]
                    headings.append([1, line])
                    break
                else:
                    headings.append([2, line])
            elif SECTION.match(line):
                headings.append([min(6, 1 + line.split()[0].count(".")), line])
        pages.append(dict(page=n, label=label, chapter=chapter, outline=hierarchy,
                          headings=headings, title=title, raw=raw, text=content, flags=sorted(flags)))
    if not pages:
        raise ValueError("未找到可读取的页面")
    if is_pdf:
        trim_margins(pages)
    for p in pages:
        if not p["title"] and p["text"]:
            p["title"] = p["text"].splitlines()[0][:120]
            p["inferred_title"] = True
    return pages


def pack_pdf(path, destination, chunk):
    """Make optional study copies. Check text equality against the original."""
    from pypdf import PdfReader, PdfWriter
    if path.suffix.lower() != ".pdf" or chunk < 0:
        raise ValueError("只支持 PDF，拆分页数须为正")
    destination.mkdir(parents=True, exist_ok=True)
    with path.open("rb") as stream, tempfile.TemporaryDirectory(dir=destination) as tmp:
        reader = PdfReader(stream)
        count = len(reader.pages)
        step = chunk or count
        if not count:
            raise ValueError("空 PDF")
        files = []
        for start in range(0, count, step):
            end = min(start+step, count)
            writer = PdfWriter()
            for n in range(start, end):
                page = writer.add_page(reader.pages[n])
                page.compress_content_streams()
            out = Path(tmp) / f"{path.stem}.p{start+1}-{end}.pdf"
            if (destination / out.name).exists():
                raise FileExistsError(out.name)
            writer.write(out)
            check = PdfReader(out)
            if len(check.pages) != end-start or any(
                p.extract_text() != reader.pages[start+i].extract_text()
                for i, p in enumerate(check.pages)
            ):
                raise ValueError("压缩后文本发生变化，放弃副本")
            files.append(out)
        if not chunk and files[0].stat().st_size >= path.stat().st_size:
            print("压缩无收益，保留原件即可")
            return
        for out in files:
            dest = destination / out.name
            out.rename(dest)
            print(dest, dest.stat().st_size)
