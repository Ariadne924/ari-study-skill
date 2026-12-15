"""Static checks for generated Obsidian Markdown, without rendering dependencies."""
import re


def formula_errors(formula):
    if not formula.strip():
        yield "空公式"
    if "**" in formula:
        yield "公式中不要使用 Markdown 粗体"
    depth = 0
    for brace in re.findall(r"(?<!\\)[{}]", formula):
        depth += 1 if brace == "{" else -1
        if depth < 0:
            break
    if depth:
        yield "公式花括号不配对"
    stack = []
    for action, env in re.findall(r"\\(begin|end)\{([^{}]+)\}", formula):
        if action == "begin":
            stack.append(env)
        elif not stack or stack.pop() != env:
            yield "公式环境不匹配 " + env
            return
    if stack:
        yield "未关闭公式环境 " + stack[-1]


def problems(body, counts=None):
    fence = None
    opened = None
    block = []
    for no, raw in enumerate(body.splitlines(), 1):
        line = re.sub(r"^(?:\s*> ?)+", "", raw)
        if fence:
            if re.fullmatch(r"\s*" + fence[0] + "{" + str(len(fence)) + r",}\s*", line):
                fence = None
            continue
        if opened:
            if line.strip() == "$$":
                if counts is not None:
                    counts["display"] += 1
                for err in formula_errors("\n".join(block)):
                    yield f"L{opened} {err}"
                opened = None
            else:
                block.append(line)
            continue
        marker = re.match(r"\s*(" + r"\x60{3,}|~{3,})", line)
        if marker:
            fence = marker[1]
            continue
        line = re.sub(r"(\x60+).*?\1", "CODE", line)
        if line.strip() == "$$":
            opened = no
            block = []
            continue
        line = line.replace(r"\$", "USD").replace(r"\*", "STAR")
        if "$$" in line:
            yield f"L{no} 块公式的两个 $$ 应各自独占一行"
            continue
        if line.count("$") % 2:
            yield f"L{no} 行内公式未闭合，货币符号请转义"
            continue
        pieces = line.split("$")
        if counts is not None:
            counts["inline"] += len(pieces)//2
        for tex in pieces[1::2]:
            if tex.strip() != tex:
                yield f"L{no} 行内公式边缘有空白"
            if line.lstrip().startswith("|") and "|" in tex:
                yield f"L{no} 表格公式请用 \\mid、\\lvert 或 \\lVert 等命令代替竖线"
            for err in formula_errors(tex):
                yield f"L{no} {err}"
        prose = "MATH".join(pieces[::2])
        if counts is not None:
            counts["strong"] += prose.count("**")//2
        if re.search(r"\\(?:[()[\]]|frac\b|hat\b|sum\b|mathbf\b|begin\{)", prose):
            yield f"L{no} 数学命令需要包在 $ 或 $$ 内"
        if prose.count("**") % 2:
            yield f"L{no} 粗体标记未闭合"
        for label in re.findall(r"\*\*(.+?)\*\*", prose):
            if label.strip() != label:
                yield f"L{no} 粗体边缘有空白"
    if opened:
        yield f"L{opened} 块公式未闭合"
    if fence:
        yield "代码块未闭合"
