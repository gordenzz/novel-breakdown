# novel-breakdown · 网文拆书

[![Tests](https://github.com/gordenzz/novel-breakdown/actions/workflows/tests.yml/badge.svg)](https://github.com/gordenzz/novel-breakdown/actions/workflows/tests.yml)
[MIT License](LICENSE) · [Python 3.11+](requirements.txt)

给中文网文作者和写作助手用的拆书技能。读长篇时按书和版本记住断点，写作时按具体问题找回场景、证据和适用条件。

> 例如，“主角第一次觉醒，读者怎么知道他能做什么？”可以先查已有笔记，再追到第一次主动试验和后果。日后补读到反例，还能回到原判断修订。

[一键安装](#一键安装) · [效果预览](#效果预览) · [阅读命令](references/reading.md) · [精读方法](references/craft.md) · [归档说明](references/archive.md) · [维护指南](CONTRIBUTING.md)

## 一键安装

有 Codex 时，可以直接发给助手这句话。

> 请用 $skill-installer 从 https://github.com/gordenzz/novel-breakdown 安装仓库根目录的 Skill。仓库路径为点号 `.`，安装名为 `novel-breakdown`。在我当前的 Python 3.11+ 环境安装 requirements.txt 中的依赖。若已有同名技能，先检查来源，不要覆盖。

也可以用以下单行命令直接安装。需要 Git 与 Python 3.11 或更高版本，建议先激活虚拟环境。默认安装到个人 Codex 技能目录，已设置 `CODEX_HOME` 时优先使用该目录。已有同名目录时请先核对内容，避免覆盖。

**Windows PowerShell**

```powershell
$dest = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }; $skill = Join-Path $dest 'skills/novel-breakdown'; git clone https://github.com/gordenzz/novel-breakdown.git "$skill"; if ($LASTEXITCODE -eq 0) { python -m pip install -r (Join-Path $skill 'requirements.txt') }
```

**macOS / Linux**

```sh
skill="${CODEX_HOME:-$HOME/.codex}/skills/novel-breakdown" && git clone https://github.com/gordenzz/novel-breakdown.git "$skill" && python3 -m pip install -r "$skill/requirements.txt"
```

安装后重启 Codex，打开存放自己资料的工作区。使用技能的 Python 环境需要能导入 `markdown` 和 `bs4`。

## 效果预览

![虚构书目《山口来信》的本地 HTML 合集，左侧搜索日期，右侧查看分析](examples/preview.png)

演示书目读完第 1、2 章，第 4 章只看了开头。重新接手时，第 3 章仍是下一章。输入“日期”可以直接定位写法和待验证的问题。

|你可以这样问|助手应给出的结果|
|---|---|
|“用 $novel-breakdown 接着拆《山口来信》。”|先核对第 3 章的来源，确认信的投递时间。缺原文就保留疑问。|
|“这一段为什么先写邮戳？”|对照两处日期，说明读者在哪一步发现疑点，并分析删掉第一处的影响。|
|“找出还有哪些书也用到了这种铺垫。”|按问题检索经验库，列出支持和不适用的场景。只有一个例子时标为待验证。|

## 能做什么

|场景|操作|
|---|---|
|隔了几个月，想接着读|按书名、作者、版本查进度，分开显示整章、半章和局部核对。跳读的两段各有提示。|
|想学一段对白、一次战斗或一个长线伏笔|把场面发生的事、写法判断和可以试的改法分开记录，追查后面的兑现和反例。|
|想比较几本热门作品|记录热度出处、指标和日期。区分单次观察、同书重复、跨书比较与作者自己的实践反馈。|
|要把材料交给另一个聊天|单本保留章节证据，交接表列明接读点，经验库按问题检索。可生成能离线搜索的 HTML 和合并 Markdown。|

宿主助手负责查找资料和分析文本。Python 脚本负责本地拆章、进度和档案，不调用在线模型。单独使用命令行也能管理阅读进度。

## 离线试跑

已安装时，从技能目录运行下面最后一条命令即可。也可单独克隆到本机，直接用命令行试跑，无需登录 GitHub 或配置模型密钥。

```sh
git clone https://github.com/gordenzz/novel-breakdown.git
cd novel-breakdown
python -m pip install -r requirements.txt
python -B -X utf8 examples/demo.py ../novel-breakdown-demo
```

打开 `../novel-breakdown-demo/拆书文档/网文拆书合集.html`，搜索“日期”。演示会创建虚构书目、生成交接表、核对两份合集并检索经验。目标目录已经存在时会停止。示例链接使用 example.org，无需联网。

### 在 Codex 中使用

仓库根目录就是完整的 Skill，入口为 [SKILL.md](SKILL.md)。新开聊天，在自己的阅读工作区试试下面这些请求。

- “用 $novel-breakdown 查这本书上次读到哪一段，接着追前面那封信的后果。”
- “用 $novel-breakdown 比较两本小说第一次展现异能的场面。分开写原文事实和判断，带上章号。”
- “用 $novel-breakdown 查经验库里写对白的办法，只给最贴近这场戏的例子。”

### 在自己的数据目录建库

把书籍和笔记放在代码仓库之外。进入一个可写的数据目录，在 PowerShell 中沿用上面的 `$skill` 或将它设为技能目录的完整路径。已有档案时跳过初始化。

```powershell
$lib = Join-Path $skill 'scripts/library.py'
python -B -X utf8 $lib init
```

1. 在 `拆书文档/单本/` 新建 `01 书名.md`，首行为 `# 《书名》`。仿照[虚构单本](examples/note.md)写明日期、作者、入口、阅读边界和下一步。只有片段时不要登记为完整章节。
2. 在 `拆书文档/阅读索引.json` 的数组里添加一条[书目对象](examples/entry.json)。把示例字段改成自己的核实结果。人气证据不足的样本放在 `候选观察/`，编号用“候选01”这类格式。
3. 在 `导读.md` 链接到单本。需要经验检索时，在 `写作经验库/` 写一份编号开头的主题 Markdown，用二级标题区分方法，并链接单本证据和更新主题索引。
4. 在同一个数据目录同步、生成和校验。

```powershell
python -B -X utf8 $lib sync
python -B -X utf8 $lib build
python -B -X utf8 $lib check
python -B -X utf8 $lib show 01
python -B -X utf8 $lib find 觉醒
```

如需直接分章读取 TXT、Markdown、HTML、EPUB 或 DOCX，查看[书库命令与断点确认](references/reading.md)。`next` 只取出内容，完整阅读并分析后再用 `save` 确认。仅在线阅读可用 `record`。已登记的范围写回索引时保持一致。

## 数据与维护

- **备份**整个数据目录，包括 `.novel-breakdown/shelf.sqlite3`、`拆书文档/` 和自有源文件。SQLite 默认以明文保存。仅复制合集无法恢复半章断点。
- **隐私**仅处理公开可读或有权使用的材料。生成器按可信的本地 Markdown 渲染，打开合集前检查外来 HTML。分享前检查私人笔记、路径与链接参数。
- **更新**在克隆目录运行 `git pull --ff-only`，再安装依赖并运行测试。对已有数据库先做备份。操作说明见[维护指南](CONTRIBUTING.md)。
- **出处与版本**见[方法研究](references/research.md)和[更新记录](CHANGELOG.md)。

## 许可与隐私

项目代码与随附文档使用 [MIT 许可证](LICENSE)。仓库只提供工具与虚构示例。你读的作品、私人档案和第三方材料不在此授权范围内。

本地脚本不会把书籍上传到 GitHub。使用 AI 助手时，你交给它的文本可能进入相应服务的上下文。请按自己的隐私要求选择材料。提交问题时只附最小的虚构复现样本，不要附上整个数据目录、账号凭据、真实路径或带私人信息的截图。
