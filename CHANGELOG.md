# Changelog

本项目的所有重要变更都记在这里。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [0.2.0] - 2026-10-12

### Changed
- 字体回退链补全：由 `SimSun → 宋体 → serif` 扩展为
  `SimSun → 宋体 → Songti SC → STSong → Noto Serif CJK SC → Source Han Serif SC → Noto Serif SC → serif`。
  macOS / Linux 上不再依赖系统 `serif` 的默认解析，**跨平台字形可预期**。
- README「已知限制 · 字体依赖」条目同步更新。
- 两个示例的 SVG 按新字体链重新生成（上一版只改了源码，仓库里的产出仍是旧链）。
  PNG 重新渲染后字节不变——渲染走的是系统 SimSun，本来就命中链首。
- 删除未被使用的 `FONT_YAHEI` 常量：它仍是旧短链 `Microsoft YaHei,SimSun,PingFang SC,sans-serif`，
  留着会让人误以为「字体链补全」没生效。全图实际只用 `FONT_SONG` 一条链。
- 删除 SVG 里那个从未被引用的箭头 `marker` 定义。README 承诺「一根箭头都不能有」，
  而产物里却带着一个 `<defs><marker id="ar">`，属于历史遗留死代码。

### Fixed
- `-o` 指向的目录不存在时不再抛 `FileNotFoundError`：`Svg.save()` 会自动创建父目录。
  README「快速开始」第一条命令就是 `-o out/example1.svg`，此前照抄会直接崩。
  行为与 usecasefigure 一致。

### Added
- 新增本文件 `CHANGELOG.md`。
- README 新增「为什么适合配合 Agent 使用」：明确「LLM 出文本、脚本出几何、自检判成败」的分工，
  并说明 `SKILL.md` 是给 agent 的调用手册。
- README 修正三处与实现不符的描述：自检输出是**三行**不是一行；「全部 `fill="none"`」之外
  还有一张白色底衬 `rect`；Markdown 输入会自动补「模块」后缀（此前只在 `SKILL.md` 里写了）。

> 说明：生成器只使用系统字体链，**不联网、不加载远程字体**——产物 SVG 内没有外链、
> `@font-face` 或 `<image>`，字体名完全交给本地系统解析。

## [0.1.0] - 2026-10-11

首个版本。

### Added
- `scripts/gen_module_tree.py`：模块清单 → 矢量 SVG 功能模块图。
- 两种输入：Markdown 表格（`--from-md`）与 JSON spec。
- 两种版式：双排（默认，模块上下镜像展开）与单排（`--rows 1`）。
- 功能名**逐字正立**竖排；ASCII 缩写默认整串旋转 90°，`--latin-upright` 可改为逐字符正立。
- 宋体优先、无填充、无箭头，适合中文文档与论文插图。
- 四项几何自检：`rect_out` / `line_through` / `trunk_off` / `missing`，任一不为 0 即以退出码 1 结束。
- Windows 包装脚本 `scripts/draw.ps1` 与 `scripts/draw.sh`。
- 可选 PNG 预览 `scripts/render_svg2png.js`（需 Node + `@resvg/resvg-js`，缺失时静跳过）。
- `SKILL.md`：作为 Agent Skill 使用时的调用说明。
