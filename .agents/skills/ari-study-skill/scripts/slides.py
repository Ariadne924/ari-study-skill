"""Read the slide list, never archive or drawing order. No Office execution."""
from pathlib import PurePosixPath
from posixpath import normpath
from struct import unpack_from
from xml.etree import ElementTree as ET
from zipfile import ZipFile

P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"


def math_text(node, flags):
    """Parenthesize arguments in linear notation. Flag unsupported constructs."""
    tag = node.tag.split("}")[-1]
    if tag == "t":
        return node.text or ""
    if tag.endswith("Pr") or tag in ("ctrlPr", "argSz"):
        return ""
    def part(key, default=""):
        item = node.find(M + key)
        return math_text(item, flags) if item is not None else default

    def prop(name, default):
        item = node.find(f"{M}{tag}Pr/{M}{name}")
        return item.get(M + "val", default) if item is not None else default

    if tag == "f":
        return f"({part('num')})/({part('den')})"
    if tag in ("sSub", "sSup", "sSubSup", "sPre", "nary"):
        base = prop("chr", "∫") if tag == "nary" else "(" + part("e") + ")"
        sub, sup = part("sub"), part("sup")
        limits = ("_(" + sub + ")" if sub else "") + ("^(" + sup + ")" if sup else "")
        if tag == "sPre":
            return limits + base
        return base + limits + ("(" + part("e") + ")" if tag == "nary" else "")
    if tag == "rad":
        return f"root[{part('deg') or '2'}]({part('e')})"
    if tag in ("acc", "bar"):
        return prop("chr", "bar" if tag == "bar" else "̂") + "(" + part("e") + ")"
    if tag == "d":
        args = [math_text(x, flags) for x in node.findall(M + "e")]
        return prop("begChr", "(") + prop("sepChr", "|").join(args) + prop("endChr", ")")
    if tag in ("limLow", "limUpp"):
        return part("e") + ("_" if tag == "limLow" else "^") + "(" + part("lim") + ")"
    if tag not in {"oMath", "oMathPara", "r", "e", "num", "den", "deg", "sub",
                   "sup", "lim", "func", "fName", "box", "m", "mr", "eqArr"}:
        flags.add("部分公式结构未解析，需核对")
    pieces = [math_text(child, flags) for child in node]
    sep = {"m": "; ", "mr": ", ", "eqArr": "\n", "oMathPara": " "}.get(tag, "")
    value = sep.join(x for x in pieces if x)
    return "[" + value + "]" if tag in ("m", "mr") else value


def xml(archive, name):
    if archive.getinfo(name).file_size > 64 * 1024**2:
        raise ValueError(f"XML part too large: {name}")
    root = ET.fromstring(archive.read(name))
    for alt in list(root.iter(MC + "AlternateContent")):
        choice = alt.find(MC + "Choice")
        if choice is None:
            choice = alt.find(MC + "Fallback")
        for child in list(alt):
            if child is not choice:
                alt.remove(child)
    return root


def paragraph(node, flags):
    if node.tag == A + "t":
        return node.text or ""
    if node.tag == A + "br":
        return "\n"
    if node.tag == A + "tab":
        return "\t"
    if node.tag in (M + "oMath", M + "oMathPara"):
        flags.add("OMML 线性化，核对上下标与符号")
        return math_text(node, flags)
    if node.tag == A + "r":
        run = node.find(A + "rPr")
        text = node.findtext(A + "t", "")
        shift = float(run.get("baseline", "0")) if run is not None else 0
        if shift:
            return ("^" if shift > 0 else "_") + "(" + text + ")"
        return text
    return "".join(paragraph(child, flags) for child in node)


def pptx_pages(path):
    with ZipFile(path) as archive:
        rels = xml(archive, "ppt/_rels/presentation.xml.rels")
        targets = {r.attrib["Id"]: r.attrib["Target"] for r in rels
                   if r.get("TargetMode") != "External" and r.get("Type", "").endswith("/slide")}
        doc = xml(archive, "ppt/presentation.xml")
        for item in doc.findall(f"{P}sldIdLst/{P}sldId"):
            flags, lines, title = set(), [], ""
            target = targets[item.attrib[R + "id"]]
            name = normpath(str(PurePosixPath("ppt") / target)).lstrip("/")
            slide = xml(archive, name)
            if slide.get("show") in ("0", "false"):
                flags.add("隐藏页")
            if any(x.tag in (P+"pic", P+"oleObj", A+"blip") or x.tag.endswith("}chart")
                   for x in slide.iter()):
                flags.add("未提取图片、图表或嵌入对象")
            for shape in slide.iter():
                if shape.tag not in (P+"sp", P+"cxnSp", A+"tc"):
                    continue
                holder = shape.find(".//" + P + "ph")
                kind = holder.get("type") if holder is not None else ""
                body = [paragraph(p, flags) for p in shape.iter(A + "p")]
                if kind in ("title", "ctrTitle"):
                    title = " ".join(body).strip()
                lines.extend(body)
            yield title, "\n".join(lines), flags


# Binary MS-PPT (97–2003). Follow the latest persist directory, not stale edits.
def u32(data, offset=0):
    return unpack_from("<I", data, offset)[0]


def records(data, offset=0):
    while offset < len(data):
        vi, kind, size = unpack_from("<HHI", data, offset)
        start = offset + 8
        offset = start + size
        if offset > len(data):
            raise ValueError("PPT record exceeds container")
        yield kind, vi >> 4, vi & 15, data[start:offset]


def slides_directory(data, edit):
    objects, visited = {}, set()
    while edit:
        if edit in visited:
            raise ValueError("Circular PPT edit history")
        visited.add(edit)
        kind, _, _, atom = next(records(data, edit))
        if kind != 4085:
            raise ValueError("Invalid PPT UserEditAtom")
        if len(visited) == 1:
            root = u32(atom, 16)
        kind, _, _, table = next(records(data, u32(atom, 12)))
        if kind != 6002:
            raise ValueError("Unsupported PPT directory (encrypted?)")
        pos = 0
        while pos < len(table):
            entry = u32(table, pos)
            pos += 4
            for i in range(entry >> 20):
                objects.setdefault((entry & 0xFFFFF) + i, u32(table, pos))
                pos += 4
        edit = u32(atom, 8)
    kind, _, _, doc = next(records(data, objects[root]))
    if kind != 1000:
        raise ValueError("Unsupported PPT document")
    slides = []
    for kind, instance, _, container in records(doc):
        if kind == 4080 and instance == 0:
            for rec in records(container):
                if rec[0] == 1011:
                    slides.append((objects[u32(rec[3])], []))
                elif slides:
                    slides[-1][1].append(rec)
    return slides


def textboxes(data, depth=0):
    if depth > 64:
        raise ValueError("PPT nesting too deep")
    for kind, _, version, payload in records(data):
        if kind == 0xF00D:
            yield list(records(payload))
        elif version == 15:
            yield from textboxes(payload, depth+1)


def ppt_pages(path):
    import olefile
    with olefile.OleFileIO(str(path)) as ole:
        current = ole.openstream("Current User").read()
        if u32(current, 12) != 0xE391C05F or not u32(current, 16):
            raise ValueError("Encrypted or unsupported PPT")
        data = memoryview(ole.openstream("PowerPoint Document").read())
    for offset, outline in slides_directory(data, u32(current, 16)):
        kind, _, _, slide = next(records(data, offset))
        if kind != 1006:
            raise ValueError("Invalid PPT slide reference")
        title, lines = "", []
        for group in [outline, *textboxes(slide)]:
            role = None
            for typ, _, _, atom in group:
                if typ == 3999:
                    role = u32(atom)
                if typ in (4000, 4008):
                    value = bytes(atom).decode("utf-16-le" if typ == 4000 else "latin1", "replace")
                    if role in (0, 6) and not title:
                        title = value
                    lines.append(value)
        yield title, "\n".join(lines), {"旧版 PPT 仅提取文本，未解析嵌入公式、图形及字体映射"}
