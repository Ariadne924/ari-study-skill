"""Per-course preferences. Bibliographic evidence is recorded, never inferred."""
import json
from catalog import folder, load, save, encode

OPTIONS = {
    "style": ("教材式", "引导式", "学术式", "应试式"),
    "math": ("L4", "L3", "L2", "L1"),
    "detail": ("标准", "精简", "详细"),
    "prereq": ("必要时", "不补充", "系统"),
}
DEFAULTS = {k: choices[0] for k, choices in OPTIONS.items()}


def read(course):
    path = folder(course) / "preferences.json"
    settings = dict(DEFAULTS, book=None, verification=None, exercise_source=None)
    if path.exists():
        settings.update(json.loads(path.read_text(encoding="utf-8")))
    for name, choices in OPTIONS.items():
        if settings[name] not in choices:
            raise ValueError(f"无效偏好 {name}")
    book = settings["book"]
    if book and book["mode"] == "upload":
        entry = load(course).get(book["value"], {})
        if entry.get("role") != "TEXTBOOK" or entry.get("sha256") != book["sha256"]:
            settings.update(verification=None, exercise_source=None)
            settings["book"] = None
    if not book or book["mode"] == "none":
        settings.update(verification=None, exercise_source=None)
    return settings


def update(course, *, book=None, upload=None, no_book=False, verified_with=None,
           exercise_source=None, **options):
    current = read(course)
    changes = {k: v for k, v in options.items() if v is not None}
    if not (changes or book is not None or upload is not None or no_book
            or verified_with is not None or exercise_source is not None):
        return current
    for k, v in changes.items():
        if k not in OPTIONS or v not in OPTIONS[k]:
            raise ValueError(f"无效偏好 {k}")
    current.update(changes)
    selected = current["book"]
    if no_book:
        selected = {"mode": "none"}
    elif book is not None:
        if not book.strip():
            raise ValueError("书目信息为空")
        selected = {"mode": "specified", "value": book.strip()}
    elif upload is not None:
        source = load(course).get(upload)
        if not source or source["role"] != "TEXTBOOK":
            raise ValueError("先用 --role TEXTBOOK 索引用户指定的教材，再选择来源编号")
        selected = {"mode": "upload", "value": upload, "sha256": source["sha256"]}
    if selected != current["book"]:
        current.update(book=selected, verification=None, exercise_source=None)
    if verified_with is not None:
        if not selected or selected["mode"] == "none" or not verified_with.strip():
            raise ValueError("记录核验依据前需要明确教材和版次证据")
        if current["verification"] != verified_with.strip():
            current.update(verification=verified_with.strip(), exercise_source=None)
    if exercise_source is not None:
        if not current["verification"] or not exercise_source.strip():
            raise ValueError("核对版次后再记录题面来源")
        current["exercise_source"] = exercise_source.strip()
    folder(course).mkdir(parents=True, exist_ok=True)
    save(folder(course)/"preferences.json", encode(current))
    return current


def summary(settings):
    values = " · ".join(settings[k] for k in OPTIONS)
    book = settings["book"]
    if not book:
        return values + " · 教材未选择或来源已变更，先确认；当前不引用教材"
    if book["mode"] == "none":
        return values + " · 无指定教材"
    status = "待核版次" if not settings["verification"] else "版次依据 " + settings["verification"]
    return (f"{values} · {book['value']} · {status} · 题面 "
            + (settings["exercise_source"] or "未核实"))
