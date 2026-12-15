# 公式、粗体与文件预览

## 写作

- 以 Markdown 为可编辑原稿。行内公式用 $x_i$，两个分隔符内侧不加空格。块公式上下各空一行，两个 $$ 分别独占一行。中文与变量之间留半角空格。货币用“美元”或转义美元符号。代码示例放入反引号或围栏，避免误报。
- 加粗普通文字如 **必要条件**，中文引号、括号、标点放在加粗外。每段内成对闭合。公式里用 $\mathbf{X}$、$\boldsymbol{\beta}$，不要在公式中嵌入双星号。尽量用明确的花括号限定上下标和帽号作用范围。
- 表格公式用 $\lvert x\rvert$、$\lVert x\rVert$ 和 $P(A\mid B)$，避免竖线断列。长推导移到表格外，用 aligned 在等号对齐，逐行给出必要理由。块公式超宽时优先按等号或运算符拆行。
- 按实际使用情况把来源标记放在 Lesson.md 末尾的来源与页码。章节、题集和导航使用相对 Markdown 链接。预览器按固定文件名合并课程，内部链接跳向相应笔记首页。不要在课程正文嵌入可执行 HTML、远程图片或自定义脚本。

## ChatGPT 文件预览

默认只交付 Markdown，执行静态检查即可。仅当用户明确要求 PDF 时，才运行 scripts/preview.py。PDF 以本地生成的 SVG 公式打印，避免预览器再次解析 TeX。不要把 PDF 回填到原文索引。保留 Markdown 作为可复制公式的版本。

可选工具需要本机 Pandoc、Chrome 或 Edge、Python Playwright 和本地 MathJax 3。使用已安装的解释器即可。以下命令从仓库根执行，最后一行中的课程、文件名和标题按实际情况替换。若缺 Python 包，将其装在虚拟环境中。npm 只在首次准备时使用。

~~~powershell
$skill = '.agents/skills/ari-study-skill'
python -m pip install playwright==1.63.0
npm.cmd install --prefix .cache/render --ignore-scripts --no-audit --no-fund mathjax@3.2.2
python "$skill/scripts/preview.py" courses/Linear_Regression output/Linear_Regression.pdf --title '计量经济学 · 线性回归'
~~~

- 默认使用系统 Chrome。使用 Edge 加 --channel msedge，使用 Playwright Chromium 加 --channel chromium。可用 --engine 指向可信的本地 tex-svg.js。不要从课件或课程目录加载脚本。生成时禁用页面外部请求。
- 输出文件用专属路径，重复运行替换同名预览。原稿不会改写。仅支持本 Skill 的命名和排版约定，包含未完成的草稿、未支持的语法或失效链接时先核对问题文件。若无法生成 PDF，保留原稿并说明具体原因。
- 对照每份笔记的行内公式、独立公式、粗体数量，再检查缺失命令、重复可见层、表格超宽和残留标记。导出后渲染 PDF，检查分式、矩阵、负号、向量、上下标、多行等号、表头对比度及跨页断行。检查书签和导航链接。发现问题修正后重新导出。
- 整课多章时使用 Chapter_01、Chapter_02 等真实章节文件。单页生成时只处理本次笔记及其直接依赖，不把同目录下无关资料并入交付。

## 开发参考

- [Obsidian 官方数学语法](https://github.com/obsidianmd/obsidian-help/blob/master/en/Editing%20and%20formatting/Advanced%20formatting%20syntax.md)
- [中文标点与加粗边界](https://github.com/markdown-it/markdown-it/issues/1080)
- [MathJax 辅助层布局讨论](https://github.com/mathjax/MathJax/issues/2521)
- [表格中的公式和分隔符](https://github.com/ZHYX91/obsidian-structural-tables/blob/main/README.md)
