# Ari's Study Skill

把课件变成能从头读懂的复习讲义，再做几道题检验自己学会了没有。

Ari's Study Skill 是一个课程学习与期末复习 Skill。它用课件确定学习范围和关键定义，再按概念之间的关系组织讲解。从直观例子讲起，逐步讲到公式、推导和适用条件。你可以复习整门课，也可以只讲一章或一个概念。

## 你会拿到什么

| 文档 | 内容 |
| --- | --- |
| **讲解** · `Lesson.md` | 开头是树状知识导图，正文按章讲概念、例子和推导，文末直接列出出处和页码。 |
| **习题** · `Exercises.md` | 从基础到挑战的独立题面。 |
| **答案** · `Answers.md` | 按题号提供解题思路、完整推导和评分。 |

三份文件都是 Markdown，可以单独打开。一起放进 Obsidian 时，习题和答案可以按题号互相跳转。

## 怎么用

在你的 Agent 中加载本项目的 [`SKILL.md`](.agents/skills/ari-study-skill/SKILL.md)。支持 Skills 的 Agent 可以导入整个 Skill 目录。其他能读取项目文件并运行脚本的 Agent，也可以直接按这个文件里的说明工作。

把课件文件或路径交给 Agent，告诉它你想学哪部分。支持 PPT、PPTX 和 PDF。有指定教材的话，**先告诉它书名就行**。需要核对版次、目录或指定习题时，再补相关信息或那几页。

比如，你可以直接说：

> 用 Ari's Study Skill 帮我学这份课件里的最小二乘法。先用一个小例子讲清楚为什么要拟合直线，再完整推导斜率和截距。最后给我几道题，答案单独放。

<details>
<summary>首次在本地运行时安装解析依赖</summary>

需要 Python 3.11 或以上。在仓库根目录创建虚拟环境。

~~~sh
python -m venv .venv
~~~

在 Windows PowerShell 中安装依赖。

~~~powershell
& .venv/Scripts/python.exe -m pip install -r .agents/skills/ari-study-skill/requirements.txt
~~~

在 macOS 或 Linux 上安装依赖。

~~~sh
.venv/bin/python -m pip install -r .agents/skills/ari-study-skill/requirements.txt
~~~

</details>

如果课件主要是扫描图或截图，优先使用原始 PPTX 或带文本层的 PDF。工具会标明未能提取的内容和页码。

第三方依赖的许可证和致谢见 [THIRD_PARTY.md](THIRD_PARTY.md)。
