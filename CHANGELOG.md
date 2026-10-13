# Changelog

本项目的所有重要变更都记在这里。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [0.3.0] - 2026-10-13

### Fixed
- **文案过长会撑爆功能框，且自检完全查不出来。** 功能框是竖排、按行距逐字累加的固定高度
  （152 px，行距 20 px），所以超过 **8 个汉字**（8×20 = 160 px）文字就从框里冒出来；
  ASCII 在 `--latin-upright` 下每个字母同样占 20 px，`MBTI偏好探索` 就是 160 px。
  此前四项自检只查框与连线的位置，**管不到字在框里放不放得下**，于是会产出一张
  「自检全 0、退出码 0，但字明显冒在框外」的图，只能靠肉眼发现。
- 双排版式在「排宽窄于根节点框」时画布偏窄，根节点框被顶出画布（2 个模块的窄图即可复现）。
  此前只会报 `rect_out=1`，不给出路；现在画布至少容得下根框（`max(排宽, RW) + 边距×2`）。

### Added
- 功能框高度**按最长文案自动适配**：`box_h = max(152, 最长文案竖排净高 + 16)`，同图所有框等高。
  **只加不减**——文案都短时仍是 152，两个官方案例的 SVG 重新生成后字节完全一致（已实测比对 sha256）。
- 新增自检项 `text_over`（**硬失败**，计入退出码）：查竖排文字是否超过框高、根节点/模块名是否超过框宽，
  触发时打印是哪条文案、超了几 px。文字溢出属任何情况下都不该出现的缺陷，与「连线交叉」那种
  合理布局取舍不同，因此不做成警告项。
- 自检行新增 `box_h` 字段，一眼能看出这次是否为长文案加高了框。
- 排版与测量共用同一段分段逻辑（`_vtext_items`），避免「画的算法」和「量的算法」日后漂移：
  旧写法里两处各算一遍高度，一旦改动不同步，`text_over` 就会变成永远为 0 的空检查。
- README 新增「功能名太长、或带英文缩写怎么办」：给出汉字 / ASCII / `--latin-upright`
  三种内容的像素占用与「≈7 个汉字当量」的阈值。
- SKILL.md 新增坑 7，记录该缺陷的完整成因与两道防线。

### Verified
- 两个官方案例重新生成，SVG sha256 与原产物**完全一致**（`c528a8f9…` / `eebea34d…`）→ 向后兼容。
- 反向测试：把框高强行压回 152、或把框宽调到 14 px，`text_over` 均正确报数并返回退出码 1。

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
