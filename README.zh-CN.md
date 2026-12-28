# Agent Skills

中文 · [English](README.md)

个人 Agent Skills 集合，打包成可安装的 marketplace，只基于一条规则：
**技能就是一个含 `SKILL.md` 的文件夹，其余都是打包。**

格式由 [Agent Skills 规范](https://agentskills.io/specification) 定义，
Claude Code、Codex、Cursor、Gemini CLI 及 75+ 智能体通用。写一次，到处能装。

## 安装

```bash
# skills CLI 支持的任意智能体
npx skills add wang-junjian/skills

# Claude Code
/plugin marketplace add wang-junjian/skills
/plugin install skill-authoring@wang-junjian-skills
# 把 skill-authoring 换成下表任意技能名

# 本地开发
ln -s "$PWD/skills/skill-authoring" ~/.workbuddy/skills/skill-authoring
```

## 技能列表

| 技能 | 作用 |
|---|---|
| [`ai-daily-news`](skills/ai-daily-news/SKILL.md) | 每日 AI 要闻分类卡片，零依赖单文件 HTML，可离线打开 |
| [`ai-research-doc`](skills/ai-research-doc/SKILL.md) | 研究 / 复盘 / 论文解读 → 风格强制统一的零依赖单文件 HTML，手写 SVG 图表 |
| [`ai-weekly`](skills/ai-weekly/SKILL.md) | 按九大主题生成 AI 行业周报，固定 Markdown 模板，可选生成 PDF 与封面 |
| [`doc-desensitizer`](skills/doc-desensitizer/SKILL.md) | 本地脱敏 / 上传前扫描 / 占位符还原，把内部资料安全地交给外部智能体 |
| [`hifi-prototype-to-source`](skills/hifi-prototype-to-source/SKILL.md) | 把只有 dist 打包产物的高保真原型还原成可维护源码工程，像素级比对收敛到与原原型一致（支持 Vue 3 / React 预设） |
| [`md-to-html-series`](skills/md-to-html-series/SKILL.md) | 把一组 Markdown 批量生成为零外链浅色单文件 HTML 系列，Mermaid 预渲染为静态 SVG，图表可点击放大，可选生成导航页 |
| [`okf-knowledge-base`](skills/okf-knowledge-base/SKILL.md) | 从代码库生成 OKF v0.2 知识库，校验链接并渲染离线知识图谱 |
| [`open-source-ai-researcher`](skills/open-source-ai-researcher/SKILL.md) | 输入 GitHub URL，输出结构化项目档案（定位、场景、依赖、许可证） |
| [`skill-authoring`](skills/skill-authoring/SKILL.md) | 创作、校验、发布 Agent Skills；搭建 marketplace；修复「装了但不触发」的技能 |
| [`web-demo-video`](skills/web-demo-video/SKILL.md) | 无窗口、可复现的网页操作录屏，可选中文旁白与字幕 |

部分技能带可选运行依赖（`playwright`、`pyyaml`、`reportlab`、`pypdf`），
每个 `SKILL.md` 里写明自己的环境要求；技能目录本身不含 `node_modules`
或生成产物。

机器可读的完整清单在 [`index.json`](index.json)，每次构建重新生成。

## 方法

对比了五个仓库——[anthropics](https://github.com/anthropics/skills)、
[google](https://github.com/google/skills)、[openai](https://github.com/openai/skills)、
[MiniMax](https://github.com/MiniMax-AI/skills)、
[vercel-labs](https://github.com/vercel-labs/agent-skills)——真正共享的只有一层：

| 层 | 文件 | 谁读 |
|---|---|---|
| 技能 | `SKILL.md` frontmatter：`name`、`description` | 五者全部 |
| 分发包 | `.claude-plugin/marketplace.json` | Claude Code 系 |
| 索引 | `index.json` / `skills.sh.json` | 各自站点 |

其余结论都是推论：`name` 和 `description` 对了，技能就可移植；错了，再多
清单也救不回来。

六步创作循环——判定、写描述、控体量、验触发、打包、持续维护——写在
[`skill-authoring`](skills/skill-authoring/SKILL.md) 里面。

## 工具

零依赖，仅用 Python 3 标准库。

```bash
python3 tools/lint.py                  # 校验 ./skills
python3 tools/lint.py --path <目录>     # 校验任意技能库
python3 tools/new_skill.py my-skill --category research
python3 tools/build_index.py           # 重新生成 index.json
python3 tools/build_index.py --check   # CI 闸门：索引过期即失败
```

`lint.py` 执行的是公开契约：name 格式与目录一致性、description 长度与触发词、
正文体量、license 存在性、引用完整性，外加可移植性（`/Users/...` 绝对路径）
与密钥样式扫描。

## 参与

暂不接受外部 PR。欢迎 fork 自用——工具链和 `skill-authoring` 是值得复用的部分。

## 许可

MIT，见 [LICENSE](LICENSE)。
