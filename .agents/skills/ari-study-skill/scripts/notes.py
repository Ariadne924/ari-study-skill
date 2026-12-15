"""Non-destructive vault creation and structural (not semantic) checks."""
import json
import re
from urllib.request import Request, urlopen

from catalog import load
import preferences
from rendering import problems

FIXED = {"Lesson": "讲解", "Exercises": "习题", "Answers": "答案"}
LEVELS = ("基础题", "标准题", "进阶题", "综合题", "挑战题")
FIELDS = ("思路", "解答", "评分", "易错点", "变式")
DRAFT = "<!-- ARI:DRAFT -->"


def isbn(value):
    v = re.sub(r"[\s-]", "", value).upper()
    if re.fullmatch(r"\d{9}[\dX]", v):
        if sum((10-i)*int(x if x != "X" else 10) for i,x in enumerate(v)) % 11:
            raise ValueError("ISBN-10 校验失败")
        v = "978"+v[:9]
    elif not re.fullmatch(r"97[89]\d{10}", v):
        raise ValueError("需要 ISBN-10 或 ISBN-13")
    check = -sum(int(x)*(1+2*(i%2)) for i,x in enumerate(v[:12])) % 10
    if len(v) == 13 and check != int(v[-1]):
        raise ValueError("ISBN-13 校验失败")
    return v[:12]+str(check)


def lookup(value):
    """Fetch one public candidate. Never send a file name, path or course text."""
    number = isbn(value)
    key = "ISBN:" + number
    url = f"https://openlibrary.org/api/books?bibkeys={key}&format=json&jscmd=data"
    request = Request(url, headers={"User-Agent": "AriStudySkill/1.0"})
    with urlopen(request, timeout=15) as response:
        record = json.loads(response.read(2*1024**2)).get(key)
    if not record:
        raise ValueError("未找到候选，需另查出版社或图书馆")
    identifiers = record.get("identifiers", {})
    returned = identifiers.get("isbn_13", []) + identifiers.get("isbn_10", [])
    matches = False
    for candidate in returned:
        try:
            matches |= isbn(candidate) == number
        except ValueError:
            continue
    return {
        "status": "仅供比对，版次与题面待核",
        "isbn": number, "isbn_match": matches,
        "source": url, "record": record.get("key"),
        "title": record.get("title"), "subtitle": record.get("subtitle"),
        "authors": [a.get("name") for a in record.get("authors", [])],
        "publishers": [p.get("name") for p in record.get("publishers", [])],
        "publish_date": record.get("publish_date"),
        "edition": record.get("edition_name"),
        "contents": record.get("table_of_contents"),
    }


def active_files(course):
    return FIXED.copy()


def counterpart(code, solutions):
    if solutions:
        return f"[返回题目](Exercises.md#{code})"
    return f"[查看答案](Answers.md#{code})"


def draft_set(textbook, solutions):
    blocks = []
    for n, level in enumerate(("教材题",) if textbook else LEVELS, 1):
        code = ("T" if textbook else "A") + f"{n:02d}"
        if solutions:
            content = "\n\n".join(f"**{label}**" for label in FIELDS)
        else:
            content = ("原书章、题号 · " if textbook else "") + level + " · 10 分\n\n待填写题面"
        blocks.append(f"## {code}\n\n{content}\n\n{counterpart(code, solutions)}")
    return "\n\n".join(blocks)


def init(course, chapters):
    if chapters < 1:
        raise ValueError("至少需要一章")
    prefs = preferences.read(course)
    print(preferences.summary(prefs))
    course.mkdir(parents=True, exist_ok=True)
    for name, title in active_files(course).items():
        out = course / (name+".md")
        body = f"# {course.name} · {title}\n\n{DRAFT}\n\n"
        if name == "Lesson":
            values = " · ".join(prefs[k] for k in preferences.OPTIONS)
            body += f"<!-- 备课提示，完成后删除。{values}。 -->\n\n"
            body += "## 知识导图\n\n"
            body += "".join(f"## 第 {n} 章\n\n" for n in range(1, chapters+1))
            body += "[习题](Exercises.md)\n\n## 来源与页码\n"
        else:
            body += draft_set(False, name == "Answers")
            if prefs["exercise_source"]:
                body += "\n\n" + draft_set(True, name == "Answers")
        try:
            with out.open("x", encoding="utf-8") as f:
                f.write(body.rstrip() + "\n")
        except FileExistsError:
            print("保留", out)
        else:
            print("新建", out)


def split_items(body, prefix):
    items, errors = {}, []
    parts = re.split(r"(?m)^##[ \t]+", body)
    for part in parts[1:]:
        key, _, content = part.partition("\n")
        key = key.strip()
        if re.fullmatch(r"[AT][0-9]+", key) and not key.startswith(prefix):
            continue
        if not re.fullmatch(prefix+r"[0-9]{2,}", key) or int(key[1:]) == 0:
            errors.append(f"题号应为 {prefix}01 等独立标题，收到 {key}")
        elif key in items:
            errors.append(f"重复题号 {key}")
        else:
            items[key] = content.strip()
    if not items:
        errors.append("没有题目或解析")
    if list(items) != [f"{prefix}{i:02d}" for i in range(1, len(items)+1)]:
        errors.append(f"题号应从 {prefix}01 起连续排列")
    return items, errors


def pair_errors(questions, solutions, textbook=False):
    prefix = "T" if textbook else "A"
    prompts, errors = split_items(questions, prefix)
    answers, other = split_items(solutions, prefix)
    yield from errors + other
    for code in sorted(prompts.keys() ^ answers.keys()):
        yield f"{code} 题目与解析不配对"
    if prompts.keys() == answers.keys() and list(prompts) != list(answers):
        yield "题目与解析顺序不一致"
    if re.search(r"(?m)^[ \t>]*(?:[#*【]+[ \t]*)?(?:考查知识点|解题思路|思路|提示|解析|解答|完整推导|最终答案|答案|评分|易错点|变式|验算)(?:[*】\s：:]|$|标准)", questions):
        yield "题目文档含有解析性字段"
    order = []
    for code, text in prompts.items():
        link = counterpart(code, False)
        if link not in text:
            yield f"{code} 缺少对应解析链接"
        meta, _, question = text.partition("\n")
        if not question.replace(link, "").strip() or "待填写题面" in question:
            yield f"{code} 缺少题面"
        if not textbook:
            level = next((i for i, v in enumerate(LEVELS) if meta.startswith(v)), None)
            if level is None or not re.search(r"[1-9]\d*\s*分", meta):
                yield f"{code} 缺少难度或分值"
            else:
                order.append(level)
        elif not re.search(r"\d", meta.split("·", 1)[0]):
            yield f"{code} 缺少教材原题号"
    if not textbook:
        if order != sorted(order):
            yield "未按五级顺序排列"
        for i, level in enumerate(LEVELS):
            if i not in order:
                yield f"缺少{level}"
    for code, text in answers.items():
        link = counterpart(code, True)
        if link not in text:
            yield f"{code} 缺少返回题目链接"
        text = text.replace(link, "")
        labels = list(re.finditer(r"(?m)^\*\*(" + "|".join(FIELDS) + r")\*\*", text))
        filled = set()
        for i, label in enumerate(labels):
            end = labels[i+1].start() if i+1 < len(labels) else len(text)
            if text[label.end():end].strip():
                filled.add(label[1])
        for field in FIELDS:
            if field not in filled:
                yield f"{code} 缺少{field}"


def chapter_errors(body):
    text = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    prose = re.sub(r"(?m)^[ \t]*#+ .*|^[ \t]*\[.*?\]\(.*?\)[ \t]*$", "", text)
    if not re.search(r"[\u4e00-\u9fffA-Za-z]{2}", prose):
        yield "缺少章节正文"
    if "备课提示，完成后删除" in body:
        yield "仍含备课提示"
    if "(Exercises.md)" not in body:
        yield "缺少练习入口"


def check(course, chapters):
    docs, errors = load(course), []
    if chapters < 1:
        raise ValueError("至少需要一章")
    expected = active_files(course)
    contents = {}
    prefs = preferences.read(course)
    for name in expected:
        path = course/(name+".md")
        def fail(reason):
            errors.append(f"{name}: {reason}")
        if not path.is_file():
            fail("文件缺失")
            continue
        body = path.read_text(encoding="utf-8")
        contents[name] = body
        if not prefs["verification"] and "[TEXTBOOK]" in body:
            fail("未核实教材，不能引用指定教材")
        if DRAFT in body or not body.startswith("# ") or len(body.splitlines()) < 3:
            fail("空文件、缺标题或仍为草稿")
        for error in problems(body):
            fail(error)
        for target in re.findall(r"\]\(([^)#]+\.md)(?:#[^)]*)?\)", body):
            if "://" not in target and not (path.parent/target).is_file():
                fail("断链 "+target)
        for key, start, end in re.findall(r"\b(S\d{3,})\s+p\.(\d+)(?:[-–](\d+))?", body):
            if key not in docs or not 1 <= int(start) <= int(end or start) <= len(docs[key]["pages"]):
                fail(f"来源或页码越界 {key} p.{start}")
    lesson = contents.get("Lesson", "")
    for error in chapter_errors(lesson):
        errors.append("Lesson: " + error)
    if not re.search(r"(?m)^~~~mermaid\s*\n\s*mindmap\b|^```mermaid\s*\n\s*mindmap\b", lesson):
        errors.append("Lesson 需要 Mermaid 知识导图")
    _, heading, refs = lesson.partition("\n## 来源与页码\n")
    if not heading or ("[COURSE]" not in refs and "[TEXTBOOK]" not in refs):
        errors.append("讲解末尾需要课件或教材来源")
    if "[INSIGHT]" not in refs:
        errors.append("来源需要说明独立推导和原创题的范围")
    if prefs["exercise_source"] and "[TEXTBOOK]" not in refs:
        errors.append("来源需要教材版次和题面出处")
    if "[TEXTBOOK]" in refs:
        for field in ("verification", "exercise_source"):
            if prefs[field] and prefs[field] not in refs:
                errors.append(f"来源未列出当前教材依据 {field}，请核查是否沿用了旧版")
    if "Exercises" in contents and "Answers" in contents:
        q, a = contents["Exercises"], contents["Answers"]
        errors.extend(pair_errors(q, a))
        if prefs["exercise_source"]:
            errors.extend(pair_errors(q, a, textbook=True))
        elif re.search(r"(?m)^## T\d+\s*$", q + "\n" + a):
            errors.append("未核实题面，勿使用教材题")
    if errors:
        raise ValueError("\n".join(errors))
    print("通过结构检查", len(expected), "份笔记。仍需独立核对事实、版次和推导。")
