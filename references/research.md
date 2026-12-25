# 2.0 方法取舍 · 2026-12-25

按公开 GitHub 文件阅读比较，以下描述为本技能的设计取舍。未安装或运行第三方代码，也不要求额外的模型、账号或联网服务。

|实际查阅|采用与调整|
|---|---|
|[open-novel-fanqie 的 P1 子技能](https://github.com/kongxcer555/open-novel-fanqie/blob/main/.claude/skills/p1-%E6%8B%86%E4%B9%A6/SKILL.md)、[JSON 模板](https://github.com/kongxcer555/open-novel-fanqie/blob/main/.claude/skills/p1-%E6%8B%86%E4%B9%A6/assets/%E5%A5%97%E8%B7%AFJSON%E6%A8%A1%E6%9D%BF.json)、[调用脚本](https://github.com/kongxcer555/open-novel-fanqie/blob/main/.claude/skills/p1-%E6%8B%86%E4%B9%A6/scripts/deepseek.ts)|先比简介和开局，再把猜想拿到后段检验。保留改判轨迹，按问题分批读，不限制结局，也不用外部模型上传正文。|
|[FuFu 的题材与拆书研究](https://github.com/usagifufu/FuFu-Novel-Writing/blob/7441bfd6c27e2d79be8a3b09d566910e58cbcfc8/references/genre-research.md)、[跨书检索](https://github.com/usagifufu/FuFu-Novel-Writing/blob/7441bfd6c27e2d79be8a3b09d566910e58cbcfc8/references/cross-book-recall.md)|把适用场景、操作和出处放在一起，限制日常回查的条数。保留失败反馈，不把几本书的口吻拼成一个模板。|
|[船板的主入口](https://github.com/Anarcadia/chuanban-chaishu-skills/blob/52c3b6fd500b45e6418d5e5594d68b9f832fca15/skills/chai-shu/SKILL.md)、[分章工作流](https://github.com/Anarcadia/chuanban-chaishu-skills/blob/52c3b6fd500b45e6418d5e5594d68b9f832fca15/skills/fen-zhang-jie-gai-kuo/SKILL.md)、[拆分脚本](https://github.com/Anarcadia/chuanban-chaishu-skills/blob/52c3b6fd500b45e6418d5e5594d68b9f832fca15/workspace/novel_splitter.py)|先找已有产物，区分进度与分析，注意序章和特殊章节。采用按书和实际区间接续，保留中间缺口。|
|[chinese-webnovel-skills 拆书](https://github.com/tance-mang/chinese-webnovel-skills/blob/main/skills/deconstruct/SKILL.md)、[趋势](https://github.com/tance-mang/chinese-webnovel-skills/blob/main/skills/trends/SKILL.md)|分开核实市场样本和结构。新书保留热度入口和抓取新旧。读者规模不证明某招致胜。|
|[xt-webnovel-writing 的文本分析模块](https://github.com/xiaotiewinner/xt-webnovel-writing/blob/ec01aa97ee2a1dc594eb9bf0dc76ee459b2cd1b7/webnovel-text-analysis/workflow.md)|按章节、简介、诊断等任务选择观察范围。按信息进入顺序看开篇，不固定字数节点。|
|[wenfeng-skill](https://github.com/XTmingyue/wenfeng-skill/blob/aed604e9f1e97bd275dc9a4151179e854431797a/SKILL.md)|找反复出现且能用于决策的观察，交代取样限制。只归纳写作动作。|
|[novel-deconstruct](https://github.com/QQ-L-XX/novel-deconstruct/blob/master/SKILL.md)|分开看对白、旁白和场景中的隐含意图。词频只用于发现疑点，未引入硬阈值和平台抓取工具。|
