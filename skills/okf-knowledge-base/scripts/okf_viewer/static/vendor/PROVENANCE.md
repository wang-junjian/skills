# Vendored 第三方库（离线内联用）

`generate_visualization` 会把这两个文件内联进产出的 viz.html，使其真正
自包含、离线可用（此前经 jsdelivr CDN 加载，断网即失效）。

| 文件 | 上游 | 版本 | 许可证 |
|---|---|---|---|
| `cytoscape.min.js` | https://github.com/cytoscape/cytoscape.js （dist/cytoscape.min.js） | 3.28.1 | MIT（文件头部含完整许可文本） |
| `marked.min.js` | https://github.com/markedjs/marked （marked.min.js） | 12.0.0 | MIT（文件头部含完整许可文本） |

同步方法：按上表 URL 下载对应版本的 min.js 覆盖本目录同名文件，跑一遍
`node --check` 语法校验，再渲染任意 bundle 确认图谱与 markdown 正文正常。
内联时 generator 会把 `</script` 转义为 `<\/script` 防止提前闭合 script 标签
（当前两库均不含该序列，属防御性处理）。

来源记录：2026-09-16 经 cdn.jsdelivr.net 下载（jsdelivr 与 npm registry 内容一致）。
