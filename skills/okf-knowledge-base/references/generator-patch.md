# viewer/generator.py 消费端补丁（链接规范化）

> **本技能的 `scripts/okf_viewer/` 内置副本已包含此补丁**，直接用即可，无需再打。
> 本文件的作用：① 记录内置副本与上游 viewer 的差异（同步上游新版本时按此重放）；
> ② 作为给上游提 PR 的现成素材。

## 背景

官方 viewer 的一切链接解析以 **bundle 根**（viz.html 所在目录）为基准，且前端
`rewriteInternalLinks`（viz.js）只 rewire `/` 开头的 `.md` 链接。若 bundle 的正文
互链写成**文档相对**形式（`../core/x.md`）、frontmatter `resource` 写成
`../../Sources/...`（均符合 OKF 规范、也是自然写法），渲染出的 viz.html 链接会
整体错位一级：正文链接丢 rewire 后被当外链按错误 base 解析，resource 链接跳到
仓库之外。

本补丁在**生成 viz 时**做规范化（消费端宽容），对官方 bundle（ga4 /
stackoverflow，全用 `/` 绝对形式）零影响——已回归验证边数一致（8/8、54/54）。

改动位置：`src/reference_agent/viewer/generator.py`，共三处接线改动 +
一处顺带增强（`_extract_links`），与下方代码逐字一致。§5–§7 为 2026-09-16
追加的增量补丁（仓库根链接映射、脚注路径改写、第三方库内联），同步上游时
按节重放即可。

## 1. 链接正则升级为带锚点捕获组（替换原 `_LINK_RE`）

```python
_LINK_RE = re.compile(r"\]\(([^)\s]+\.md)(#[A-Za-z0-9_\-]*)?\)")
```

组 1 是 `.md` 目标，组 2 是可选 `#锚点`——保留锚点，规范化时不丢。

## 2. 新增两个规范化函数（放在常量定义之后）

```python
def _normalize_body_links(body: str, doc_dir: Path, bundle_root: Path) -> str:
    """Rewrite doc-relative ``.md`` links in a body to bundle-absolute form.

    The viewer resolves links against the bundle root (viz.html's directory),
    while OKF concepts may use paths relative to their own directory. Rewriting
    to ``/partition/concept.md`` here lets the frontend's
    ``rewriteInternalLinks`` turn them into in-graph navigation and keeps
    ``_extract_links`` from dropping them.
    """
    root_resolved = bundle_root.resolve()

    def _abs(m: "re.Match[str]") -> str:
        target = m.group(1)
        if "://" in target or target.startswith("/"):
            return m.group(0)
        resolved = (doc_dir / target).resolve()
        try:
            rel = resolved.relative_to(root_resolved).as_posix()
        except ValueError:
            return m.group(0)  # link leaves the bundle; leave as-is
        return f"](/{rel})" + (m.group(2) or "")   # ← 锚点原样保留

    return _LINK_RE.sub(_abs, body)


def _normalize_resource(value: str, doc_dir: Path, bundle_root: Path) -> str:
    """Normalize a frontmatter path so it resolves against the bundle root.

    URLs and already-absolute paths pass through untouched. Paths that stay
    inside the bundle become bundle-root-relative (``tables/events_.md``);
    paths outside it keep the right number of ``../`` hops from the bundle
    root, so viz.html can follow them to the host repository.
    """
    if not value or "://" in value or value.startswith("/"):
        return value
    resolved = (doc_dir / value).resolve()
    root_resolved = bundle_root.resolve()
    try:
        return resolved.relative_to(root_resolved).as_posix()
    except ValueError:
        return Path(os.path.relpath(resolved, root_resolved)).as_posix()
```

注意 `_normalize_resource` 对 `/` 开头路径**原样放行**（与 `_normalize_body_links`
不同：frontmatter 里的 `/` 开头路径是 bundle 内相对引用，viewer 按其原语义处理）；
`os.path.relpath` 返回 str，包一层 `Path(...).as_posix()` 统一为 `/` 分隔符。

## 3. 在 `_walk_concepts` 的 Concept 构造处接线

`body=` 与 `resource=`（含 `sources[].resource`）改为经规范化函数：

```python
        concept = Concept(
            id=concept_id,
            ...
            body=_normalize_body_links(doc.body or "", md_path.parent, bundle_root),
            ...
            resource=_normalize_resource(str(fm.get("resource") or ""), md_path.parent, bundle_root),
            ...
            sources=[{**s, "resource": _normalize_resource(str(s.get("resource")), md_path.parent, bundle_root)}
                     for s in sources if isinstance(s, dict) and s.get("resource")],
```

## 4.（顺带）`_extract_links` 支持绝对形式

原实现只认文档相对链接，与 SPEC §6.1 推荐的 `/x.md` 绝对形式矛盾（官方形态
bundle 会丢图边）。在 `_extract_links` 的 target 过滤处，把
`target.startswith("/")` 的分支改为解析：

```python
        if "://" in target:
            continue
        if target.startswith("/"):
            resolved = bundle_root_resolved / target.lstrip("/")
        else:
            resolved = (doc_dir / target).resolve()
        try:
            rel = resolved.relative_to(bundle_root_resolved).as_posix()
        except ValueError:
            continue
```

## 5.（2026-09-16 追加）仓库根绝对链接映射

链接约定改为仓库根基准（`/okf/分区/x.md`、`[^x]: /src/...`）后，`/okf/...`
形式的正文链接会按 bundle 根解析成不存在的 `okf/...`：`_extract_links` 抽出
指向不存在节点的边、前端 `rewriteInternalLinks` 降级为外链。新增
`_repo_root_abs(target, bundle_root)`：target 以 `/{bundle 目录名}/` 开头且
**去掉前缀后在 bundle 内真实存在**时，映射为 bundle 绝对形式（`/分区/x.md`）；
存在性检查防止 bundle 内恰好有同名分区时误伤。接线两处：
`_normalize_body_links`（改写正文链接）与 `_extract_links`（改解析 rel）。

对官方 bundle（`/` 开头即 bundle 绝对，无 `/{bundle名}/` 前缀形态）零影响。

## 6.（2026-09-16 追加）脚注定义行的仓库根路径改写

脚注归因行 `[^main-src]: /src/main.ts` 渲染成正文文本，其解析基准是
viz.html 所在目录（bundle 根）：`/` 开头会落到文件系统根（`file:///src/main.ts`，
用户实测踩坑），裸 `README.md`/`AGENTS.md`/`package.json` 会落到 bundle 内
不存在的位置。新增 `_rewrite_footnote_repo_paths(body, bundle_root)`：仅匹配
脚注定义行 `^(\[\^id\]: )(\S+)$`，路径在 bundle 内存在或是 URL 则原样保留、
在 bundle 内不存在但相对仓库根存在则改写为 bundle 根相对（`../src/...`、
`../README.md`）、两边都不存在则原样保留不瞎猜。只在生成端改写，源 bundle
文档保持仓库根基准写法不动。

## 7.（2026-09-16 追加）第三方库内联（离线化）

原模板经 jsdelivr CDN 加载 cytoscape@3.28.1 / marked@12.0.0，断网时 viz.html
失效。现两个库 vendor 在 `static/vendor/`（版本、来源、许可证见该目录
PROVENANCE.md），模板改用 `/*__VENDOR_CYTOSCAPE__*/` / `/*__VENDOR_MARKED__*/`
占位符，`generate_visualization` 经 `_load_vendor_js()` 内联——顺带把
`</script` 转义为 `<\/script`（string/regex 安全，防止提前闭合标签；当前两库
均不含该序列，属防御处理）。产出 viz.html 零外部引用，体积 +约 400KB。

## 验证方式

```bash
# 官方 bundle 回归：边数应与仓库中已提交的 viz.html 一致
python3 -c "
from pathlib import Path
from reference_agent.viewer import generate_visualization
print(generate_visualization(Path('bundles/ga4'), Path('/tmp/regress_ga4.html')))
"
```

补丁对上游是通用修复（官方 bundle 零影响、修复规范矛盾），值得整理成 PR 提给
github.com/GoogleCloudPlatform/open-knowledge-format；合入上游后，下次同步
`okf_viewer` 时即可去掉这处本地差异。
