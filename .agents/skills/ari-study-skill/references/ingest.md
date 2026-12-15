# 本地解析手册

使用 Python 3.11+。以本文件上一级为 Skill 根。下例的 PY 指 Python 解释器，RUN 指根下 scripts/study.py，OUT 指一门课的目录，执行时替换为实际路径并给带空格路径加引号。仓库已有 .venv 时优先用其中的解释器。否则在工作目录建立隔离环境并用该环境安装根下 requirements.txt。PPTX 只需标准库，PDF 使用 pypdf，旧版 PPT 使用 olefile。缺依赖时先处理可读文件。

~~~text
PY RUN prefs OUT
PY RUN index OUT "课程课件目录" "另一个文件.pdf" --role COURSE
PY RUN index OUT "教材.pdf" --role TEXTBOOK
PY RUN index OUT "试卷目录" --role EXAM
PY RUN index OUT "错题.pdf" --role ERROR
PY RUN list OUT
PY RUN list OUT --source S001 --details
PY RUN assign OUT --source S001 --pages 23-38 --chapter "第三章 线性模型"
PY RUN read OUT --source S001 --pages 1,3-5
PY RUN read OUT --chapter "第三章" --limit 4 --skip 0
PY RUN read OUT --source S002 --pages 81-82 --raw --format json
PY RUN isbn 9781961584327
PY RUN init OUT --chapters 8
PY RUN check OUT --chapters 8
~~~

- 首次使用先确认偏好。下列操作按材料选择，不要求提供教材。教材未指定时跳过教材索引与 ISBN 步骤。详见 [课程偏好](preferences.md)。
- index 递归读取指定目录。混合资料按角色分别指定文件，避免把整个仓库当输入。增量加入，路径相同更新原编号，路径变化保留旧记录。list 检查是否有旧版，不要混用。若同名、同大小且时间戳可能被保留，用 --refresh。解析器升级后也这样重建。部分失败时成功项已保存，排除失败项后续做，明确报告失败。
- 首次索引逐文件读取并记录大小和 SHA-256。OUT/.ari/index.json 保存来源、章页、字节偏移，JSONL 含原始提取串、清洗文本、标题、书签层级和警告。read 按偏移读取，默认最多 6 页，按提示用相同参数替换 --skip 续读。密集页降到 1–2 页，长证明跨批时保留上批符号与未证步骤。--chapter 为章名子串匹配，若仅凭文件名、章号相近或多章同页，改用 --source 和 --pages，切勿用笔记编号推断教材页。
- 页码从 1 起，含封面与隐藏页；PDF 页标可能不同。--raw 恢复清洗前的提取串，不能复原图片。PPTX 读取 XML 顺序和可编辑公式，PDF 提取文本层并保留原始断行与空段。标题候选和章节只有书签或原文能证实。无书签优先明确章号，其他按文件名归档。公式排列异常要回查，禁止凭语感补符号。
- 目录和页段核实后才用 assign 校订有误或缺失的章界。每页只设一个主章，跨章页在 Lesson.md 的来源节同时登记。原始章名仍在 JSON 的 original_chapter 中。同文件内容刷新保留校订，文件内容改变则重新核对。
- 大文件先看字节数、可用内存和本地传输限制。平时用分页索引，无需另存。确需减小 PDF 副本，执行 PY RUN pack 原件.pdf 私有副本目录，只有压缩变小且逐页文本一致才保留。需分卷加 --chunk 80，文件名标原物理页范围。副本只供阅读，目录、签名和元数据可能变化。索引原件，或按分卷起页换算并记录原件页码。不要压缩 PPTX。
- 仅把目标 Markdown 导入 Obsidian。缓存含本机路径及原文，留在本地，勿上传或加入同步目录。指定同步库时在私有工作目录运行流程，完成后仅复制笔记。
