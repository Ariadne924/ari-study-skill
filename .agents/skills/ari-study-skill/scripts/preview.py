"""Render the existing Markdown notes to a local, self-contained PDF."""
from argparse import ArgumentParser
import html
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import unquote
from notes import active_files, DRAFT
from rendering import problems

SCRIPT = Path(__file__).resolve().parent
ENGINE = Path(".cache/render/node_modules/mathjax/es5/tex-svg.js")


def sources(course):
    names = list(active_files(course))
    return [course/(n+".md") for n in names if (course/(n+".md")).is_file()]


def convert(path, anchors):
    body = path.read_text(encoding="utf-8-sig")
    expected = dict(inline=0, display=0, strong=0)
    errors = list(problems(body, expected))
    if DRAFT in body or errors:
        raise ValueError(f"{path.name} 草稿或排版错误 {errors}")
    # Restrict the input to markup. Do not execute or import raw HTML or TeX.
    args = ["pandoc", "-f", "markdown-raw_html-raw_tex-smart+tex_math_dollars",
            "-t", "html5", "--mathjax", "--wrap=none"]
    result = subprocess.run(args, input=body, capture_output=True, encoding="utf-8", check=True)
    def link(m):
        url = html.unescape(m[1])
        if url.startswith(("https://", "http://", "#")):
            return m[0]
        dest = (path.parent / unquote(url.split("#")[0])).resolve()
        if dest not in anchors:
            raise ValueError(f"{path.name} 找不到内部笔记 {url}")
        return 'href="#' + anchors[dest] + '"'

    fragment = re.sub(r'href="([^"]*)"', link, result.stdout)
    actual = dict(inline=fragment.count('class="math inline"'),
                  display=fragment.count('class="math display"'),
                  strong=fragment.count("<strong>"))
    if expected != actual:
        raise ValueError(f"{path.name} 排版数量不符，原稿 {expected}，转换结果 {actual}")
    fragment = re.sub(r'\[(COURSE|TEXTBOOK|EXTENSION|INSIGHT)\]',
                      r'<span class="source \1">\1</span>', fragment)
    return fragment


def render(course, output, engine, channel, title):
    from playwright.sync_api import sync_playwright
    if not shutil.which("pandoc") or not engine.is_file():
        raise ValueError("缺少 Pandoc 或本地 MathJax。参见 references/rendering.md")
    if output.suffix.lower() != ".pdf":
        raise ValueError("预览输出须为 PDF")
    paths = sources(course)
    if not paths:
        raise ValueError("未找到课程笔记")
    anchors = {p.resolve(): f"note-{i}" for i, p in enumerate(paths)}
    sections = []
    for i, path in enumerate(paths):
        fragment = convert(path, anchors)
        name = path.stem
        marker = f"{i+1:02d} / {len(paths):02d}　 {name.replace('_', ' ').upper()}"
        sections.append(f'<section id="note-{i}" class="{html.escape(name)}">'
                        f'<div class="marker">{html.escape(marker)}</div>{fragment}</section>')
    page_title = html.escape(title or course.name)
    doc = '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>' + page_title
    doc += '</title><style>' + (SCRIPT/"preview.css").read_text(encoding="utf-8") + '</style>'
    doc += '<body>' + ''.join(sections) + '</body></html>'
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=channel or None)
        page = browser.new_page()
        page.route("**/*", lambda route: route.abort())
        page.emulate_media(media="print")
        page.set_content(doc)
        page.evaluate("""() => {
          window.MathJax = {
            startup: {typeset:false},
            options: {enableMenu:false},
            tex: {packages: {'[-]':['autoload','require','html','noerrors','noundefined']},
                  formatError: (_, err) => { throw err; }},
            svg: {fontCache:'none'}
          };
        }""")
        page.add_script_tag(path=str(engine))
        stats = page.evaluate((SCRIPT/"typeset.js").read_text(encoding="utf-8"))
        if stats["errors"]:
            raise ValueError("预览未通过\n" + "\n".join(stats["errors"][:12]))
        header = ('<div style="width:100%;margin:0 16mm;font:9px Arial,sans-serif;'
                  'color:#435675;display:flex;justify-content:space-between">'
                  '<b>ARI　 /　 STUDY NOTES</b><span>'+page_title+'</span></div>')
        footer = ('<div style="margin:0 16mm;width:100%;font:10px Arial;color:#465373;'
                  'text-align:right"><span class="pageNumber"></span>　/　'
                  '<span class="totalPages"></span></div>')
        pdf = page.pdf(format="A4", print_background=True, outline=True, tagged=True,
                       display_header_footer=True, header_template=header, footer_template=footer,
                       margin=dict(top="16mm", bottom="16mm", left="16mm", right="16mm"))
        browser.close()
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_bytes(pdf)
    print(output, len(paths), "份笔记", stats)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("course", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--engine", type=Path, default=ENGINE)
    cli.add_argument("--channel", choices=["chrome", "msedge", "chromium"], default="chrome")
    cli.add_argument("--title")
    args = cli.parse_args()
    render(args.course, args.output, args.engine, args.channel, args.title)
