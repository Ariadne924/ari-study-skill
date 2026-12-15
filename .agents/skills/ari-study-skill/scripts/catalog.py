"""Course-local cache. Read a page by byte offset without loading the deck."""
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
import json
import os
import re
import sys

from documents import parse

VERSION = 1
TYPES = {".ppt", ".pptx", ".pdf"}


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()


def save(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name, path)


def folder(course):
    return course / ".ari"


def load(course):
    path = folder(course) / "index.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["version"] != VERSION:
        raise ValueError("索引版本改变，请在新课程目录重建")
    return data["sources"]


def selected(course, source):
    docs = load(course)
    if not docs:
        raise ValueError("课程尚未建立索引")
    if source and source not in docs:
        raise ValueError("未知来源，先运行 list")
    return {source: docs[source]} if source else docs


def store(course, docs):
    save(folder(course)/"index.json", encode({"version": VERSION, "sources": docs}))


def fingerprint(path):
    stat = path.stat()
    return [stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns]


def index(course, paths, role, refresh):
    root, docs = folder(course), load(course)
    root.mkdir(exist_ok=True, parents=True)
    inputs, failures = set(), []
    for path in paths:
        if path.is_dir():
            inputs.update(p.resolve() for p in path.rglob("*") if p.is_file()
                          and p.suffix.lower() in TYPES and not p.name.startswith("~$")
                          and not p.is_relative_to(root))
        elif path.is_file() and path.suffix.lower() in TYPES:
            inputs.add(path.resolve())
        else:
            failures.append(f"未知输入 {path}")
    if not inputs:
        failures.append("未找到 PDF/PPT/PPTX 文件")
    for path in sorted(inputs):
        key = next((k for k, v in docs.items() if v["path"] == str(path)), None)
        key = key or f"S{1+max((int(k[1:]) for k in docs), default=0):03d}"
        old = docs.get(key, {})
        try:
            stamp = fingerprint(path)
            if (not refresh and old.get("stamp") == stamp and
                    (root / old["cache"]).is_file()):
                item, state = old, "命中缓存"
            else:
                h = sha256()
                with path.open("rb") as f:
                    for part in iter(lambda: f.read(1024**2), b""):
                        h.update(part)
                pages = parse(path)
                if stamp != fingerprint(path):
                    raise ValueError("解析期间文件已改变，请重试")
                records, offsets = bytearray(), []
                for p in pages:
                    offsets.append(dict(page=p["page"], chapter=p["chapter"],
                                        title=p["title"], offset=len(records),
                                        unreadable=not p["text"].strip()))
                    records.extend(encode(p)+b"\n")
                name = h.hexdigest() + path.suffix.lower() + ".jsonl"
                save(root / name, records)
                if old.get("sha256") == h.hexdigest():
                    for before, after in zip(old["pages"], offsets):
                        if "manual" in before:
                            after.update(manual=True, chapter=before["chapter"])
                item = dict(path=str(path), file=path.name, stamp=stamp, cache=name,
                            sha256=h.hexdigest(), pages=offsets)
                state = "已解析"
            item["role"] = role or old.get("role", "COURSE")
            docs[key] = item
            print(key, item["role"], path.name, stamp[0], "bytes",
                  len(item["pages"]), "页", state, "无文本", sum(p["unreadable"] for p in item["pages"]))
        except Exception as exc:
            failures.append(f"{path.name}: {exc}")
    store(course, docs)
    if failures:
        raise ValueError("\n".join(failures))


def ranges(spec, count):
    if not spec:
        return range(1, count+1)
    result = set()
    for block in spec.split(","):
        if not re.fullmatch(r"\d+(-\d+)?", block):
            raise ValueError("页码示例 1,3-5")
        bounds = block.split("-")
        a, b = int(bounds[0]), int(bounds[-1])
        if not 1 <= a <= b <= count:
            raise ValueError(f"{block} 超出页码范围 1-{count}")
        result.update(range(a, b+1))
    return sorted(result)


def assign(course, source, pages, chapter):
    docs = load(course)
    if source not in docs or not chapter.strip():
        raise ValueError("未知来源或空章节")
    doc = docs[source]
    if fingerprint(Path(doc["path"])) != doc["stamp"]:
        raise ValueError("来源已更改，请重新 index")
    for n in ranges(pages, len(doc["pages"])):
        doc["pages"][n-1].update(chapter=chapter.strip(), manual=True)
    store(course, docs)
    print(source, pages, "已标注", chapter)


def summary(course, source, details):
    for key, doc in selected(course, source).items():
        print(key, doc["role"], doc["file"], len(doc["pages"]), "页")
        last = None
        for p in doc["pages"]:
            if details or p["chapter"] != last:
                print(p["page"], p["chapter"], p["title"] if details else "")
            last = p["chapter"]


def read(course, source, pages, chapter, raw, fmt, limit, skip):
    if pages and not source:
        raise ValueError("按页读取需 --source")
    if skip < 0 or limit < 1:
        raise ValueError("读取数量必须为正，跳过数量不能为负")
    data, seen = [], 0
    for key, doc in selected(course, source).items():
        if fingerprint(Path(doc["path"])) != doc["stamp"]:
            raise ValueError(f"{key} 已更改，请重新 index")
        name = doc["cache"]
        if not re.fullmatch(r"[a-f0-9]{64}\.(pdf|pptx?)\.jsonl", name):
            raise ValueError("索引损坏")
        with (folder(course)/name).open("rb") as f:
            for n in ranges(pages, len(doc["pages"])):
                info = doc["pages"][n-1]
                if chapter and chapter.casefold() not in info["chapter"].casefold():
                    continue
                seen += 1
                if seen <= skip or len(data) >= limit:
                    continue
                f.seek(info["offset"])
                p = json.loads(f.readline())
                if info.get("manual"):
                    p["original_chapter"] = p["chapter"]
                    p["chapter"] = info["chapter"]
                    p["flags"].append("已校订章界，原索引章名 " + p["original_chapter"])
                if not raw:
                    p.pop("raw")
                data.append(dict(source=key, file=doc["file"], role=doc["role"], **p))
    if not data:
        raise ValueError("无匹配页面，请核对 list 或 --skip")
    if fmt == "json":
        print(encode(data).decode())
    else:
        for p in data:
            print(f"\n## {p['source']} · {p['role']} · {p['file']} · p.{p['page']} · {p['chapter']}")
            if p["label"]:
                print("PDF 页标", p["label"])
            for level, heading in p["headings"]:
                print("#" * min(6, level+2), heading)
            if p["flags"]:
                print("> " + " / ".join(p["flags"]))
            if p.get("margins") and not raw:
                print("> 已折叠页边文字，--raw 可查看")
            print("\n" + p["raw" if raw else "text"])
    if seen > skip+len(data):
        print(f"匹配 {seen} 页，续读相同条件加 --skip {skip+len(data)}", file=sys.stderr)
