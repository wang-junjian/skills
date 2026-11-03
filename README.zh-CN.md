# Agent Skills

中文 · [English](README.md)

个人 Agent Skills 集合，打包成可安装的 marketplace，只基于一条规则：
**技能就是一个含 `SKILL.md` 的文件夹，其余都是打包。**

格式由 [Agent Skills 规范](https://agentskills.io/specification) 定义，
Claude Code、Codex、Cursor、Gemini CLI 及 75+ 智能体通用。写一次，到处能装。

## 安装

```bash
# skills CLI 支持的任意智能体
npx skills add wang-junjian/agent-skills

# Claude Code
/plugin marketplace add wang-junjian/agent-skills
/plugin install skill-authoring@wang-junjian-skills

# 本地开发
ln -s "$PWD/skills/skill-authoring" ~/.workbuddy/skills/skill-authoring
```

## 技能列表

| 技能 | 作用 |
|---|---|
| [`skill-authoring`](skills/skill-authoring/SKILL.md) | 创作、校验、发布 Agent Skills；搭建 marketplace；修复「装了但不触发」的技能 |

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
