---
name: open-source-ai-researcher
description: This skill should be used when the user wants to look up, research, or analyze an open-source AI project by providing a GitHub URL. Given a GitHub URL, it researches the project and outputs structured information including project name, category, GitHub URL, positioning, use cases, dependencies, and license. Triggered by any request containing a GitHub.com URL to an open-source AI/ML project, or phrases like "研究这个项目", "分析这个开源项目", "帮我查一下这个项目", "open-source AI research", "GitHub project analysis".
license: MIT
metadata:
  version: "0.1.0"
  author: wang-junjian
---

# 开源 AI 项目研究助手

## Overview

Given a GitHub repository URL (typically an open-source AI/ML project), research the project and produce a structured record with the following fields:

- **项目名称（Project Name）**
- **类别（Category）**
- **GitHub URL**
- **定位（Positioning）**
- **应用场景（Use Cases）**
- **依赖（Dependencies）**
- **许可证（License）**

Refer to `references/field_definitions.md` for the exact meaning and collection method of each field.

## Workflow

### Step 1: Extract Repository Info

Parse the GitHub URL to extract the owner and repo name:
- `https://github.com/{owner}/{repo}` → owner, repo

### Step 2: Fetch and Research the Repository

Use WebFetch to retrieve key content from the GitHub repository page and README:

1. **Fetch the main repository page** (`https://github.com/{owner}/{repo}`):
   - Look for: About section / description, License badge, Topics / tags
   - Read the README content

2. **Fetch the LICENSE file** (`https://github.com/{owner}/{repo}/blob/main/LICENSE`) if needed:
   - Confirm the exact license type

3. **Optionally search the web** for additional context on the project's positioning and use cases if the README is insufficient

### Step 3: Fill All Fields

For each field, extract or derive the information from the researched content:

| 字段 | 数据来源 |
|------|---------|
| 项目名称 | README / About section / README 标题 |
| 类别 | 根据项目定位、仓库 Topics 自行判断归类 |
| GitHub URL | 用户提供的 URL |
| 定位 | README 首段 / About / Slogan 提炼 |
| 应用场景 | README 的 "Use Cases"、"Features" 章节 |
| 依赖 | README 的 Quick Start、Requirements、docker-compose.yml |
| 许可证 | 仓库 License 标签 / LICENSE 文件 |

### Step 4: Format and Present Output

Present the result in a clean, structured format. For example:

```markdown
## 项目研究报告

### 项目名称
xxx

### 类别
xxx

### GitHub URL
https://github.com/xxx/xxx

### 定位
xxx

### 应用场景
- xxx
- xxx

### 依赖
- xxx
- xxx

### 许可证
xxx（说明：是否可在商业/内部项目中使用）
```

If any field cannot be determined from the available information, state "无法确定" and note why.

## Guidelines

- 优先使用 WebFetch 从 GitHub 官方页面获取信息
- 对于 README 内容，确保获取完整信息而非摘要
- 如果项目描述不清晰，允许通过 WebSearch 补充信息
- 许可证分析要包含合规建议（能否在商业/内部项目中使用）
- 依赖分析要列出具体版本要求（如有）
- 类别判断要有依据，参考仓库 Topics 标签和项目自述

## Resources

### references/
- `field_definitions.md`: 字段定义文档，包含每个字段的含义说明和获取方式
