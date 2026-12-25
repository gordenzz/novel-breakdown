# 维护指南

## 本地验证

使用 Python 3.11 或以上版本，在项目根目录运行以下命令。

```sh
python -m pip install -r requirements.txt
python -B -X utf8 -m unittest discover -s tests -v
```

所有测试在临时目录生成虚构文本。复现问题时请提供操作系统、Python 版本、最小输入和期望结果。不要上传整本小说、个人批注、令牌、数据库或带账号信息的错误日志。

## 修改约定

- 技能入口放在 `SKILL.md`，按需加载的写作方法和流程放在 `references/`。修改触发范围时一起核对 `agents/openai.yaml`。
- 阅读、断点、归档和显示分别由 `read_book.py`、`shelf.py`、`library.py`、`render.py` 负责。修改数据格式时保留现有档案的读法，写明迁移办法，并加回归测试。
- 修复问题时优先添加能复现错误的用例。修改命令行参数时，检查 README、示例和相应指南。
- 通过分支和 Pull Request 提交。写明动机、改动、验证结果、旧数据影响。CI 在 Windows 与 Linux 上运行。

## 发布

1. 核对更新记录、安装文档和工作流结果，用空目录运行 README 示例。
2. 检查 `git ls-files`，确认只有可分发的源码、文档和虚构测试材料。
3. 版本号按主版本、次版本、修订号排列。用带说明的 `vX.Y.Z` 标签记录发布点，推送标签前再次确认目标远端。
