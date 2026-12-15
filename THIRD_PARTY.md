# 第三方依赖和参考资料

运行环境为 Python 3.11+，标准库随解释器提供。依赖由 pip 从发行包安装，仓库不分发解释器、依赖包、模型或原始课件。固定版本见 [requirements.txt](.agents/skills/ari-study-skill/requirements.txt)。升级依赖后重新检查发行包许可证并运行测试。

| 组件 | 用途 | 本次核对 |
| --- | --- | --- |
| [pypdf 6.16.2](https://pypi.org/project/pypdf/6.16.2/) | PDF 文本、书签、页标、无损内容流压缩和分卷 | BSD-3-Clause，[发行包声明及版权原文](.agents/skills/ari-study-skill/licenses/pypdf.txt) |
| [olefile 0.47](https://pypi.org/project/olefile/0.47/) | 旧版 PPT 的 OLE 复合文件流 | BSD 两条款及沿用的 PIL 许可，[发行包声明及版权原文](.agents/skills/ari-study-skill/licenses/olefile.txt) |

这两个固定版本在测试环境 Python 3.12 中不需要其他运行依赖。未启用加密、多媒体或 OCR 扩展。PowerPoint 内容解析部分依据公开规范编写，参见 [MS-PPT 幻灯片引用](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-ppt/cb3376a8-6bd6-4c62-b579-081eef2195b5)和[文本记录](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-ppt/307e6d12-7304-47a8-acbd-3e7b8041ad3c)。

参考 [MinerU 项目](https://github.com/opendatalab/MinerU)及其[输出格式说明](https://opendatalab.github.io/MinerU/reference/output_files/)，借鉴按页组织中间内容、分别提供结构化数据和 Markdown 的做法。这里使用本地文本层、原生 Office 记录和自有 JSONL 格式，物理页号统一从 1 开始。未复制或链接 MinerU 源码，未调用其 API、CLI、模型或托管服务，不声明格式兼容性。

可选的 isbn --online 通过 Python 标准库向 [Open Library Books API](https://openlibrary.org/dev/docs/api/books) 发送单个 ISBN，取回公开书目候选。不使用第三方 SDK，不传课程内容。默认 isbn 仅在本地计算校验位。

README 中的课程链接仅供本地验证。原课件、教材和论文的版权仍归各权利人。

## 可选 PDF 预览

独立调用本机 [Pandoc](https://github.com/jgm/pandoc) 3.12.1（GPL-2.0-or-later）和 Chrome 或 Edge。公式由 [MathJax](https://github.com/mathjax/MathJax) 3.2.2（Apache-2.0）渲染。浏览器自动化使用 Python Playwright 1.63.0（Apache-2.0）。测试环境的传递依赖包括 pyee 13.0.1（MIT）、greenlet 3.5.6（MIT 与 PSF-2.0）、typing_extensions 4.16.0（PSF-2.0）。这些工具由用户本地环境提供，未将二进制、脚本发行包或字体文件收入本仓库。
