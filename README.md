# modfigure — 中文功能模块图生成器

把「模块 + 功能项」的清单，一键生成**矢量功能模块图**（SVG）：根节点 → 模块 → 功能，功能名中文竖排，无填充、无箭头。

Turn a plain list of modules and functions into a clean SVG tree diagram with vertically-set Chinese labels. Zero mandatory dependencies.

**设计取向：内容交给 LLM，几何交给脚本。** 大模型负责从需求文档里抽出模块与功能项、整理成 Markdown 表格或 JSON；生成器只做确定性渲染——坐标、换行、列宽、连线、自检全部由代码计算。这样出图结果稳定可复现，不会因「模型凭感觉排版」而每次都不一样。

<p>
  <img src="examples/case1-community-single-row/output/png/example1-single-row.png" alt="example: system function module figure" width="100%">
</p>

*示例：智慧社区物业管理系统，9 个模块一层横排（1750×463）。另一个 JSON 输入的示例见 [`examples/`](examples)。*

---

## 快速开始

不需要 `pip install`，也没有强制依赖，Python 3.8+ 就能跑。

```bash
# 从 Markdown 表格读结构
python scripts/gen_module_tree.py \
  --from-md examples/case1-community-single-row/structure.md \
  -o out/example1.svg

# 从 JSON 读结构（RFID 逐字母竖排）
python scripts/gen_module_tree.py \
  examples/case2-library-single-row/spec.json --latin-upright -o out/example2.svg
```

Windows 上有包装脚本，会自己找解释器：

```powershell
.\scripts\draw.ps1 --from-md .\examples\case1-community-single-row\structure.md -o .\out\fig.svg
```

Linux / macOS 用 `.\scripts\draw.sh`，参数原样转发。

跑完会打印自检结果，**七项全 0 才算生成合格**，不合格以退出码 1 结束：

```
modules=9  版式=单排  排宽=1670  box_h=152  latin_upright=False  列宽=等宽
example1-single-row.svg  size=1750x463  rect_out=0  line_through=0  trunk_off=0.0  margin_off=0.0  col_diff=0.0  missing=0  text_over=0
SVG -> .../example1-single-row.svg | self-check OK
```

注意：自检**先写文件再校验**。七项不全 0 时 SVG 已经落盘（内容是最后一次布局的结果），只是退出码为 1——别把它当成品交付。
输出目录不存在时会自动创建。`box_h` 是功能框实际高度，大于 152 表示脚本为长文案自动加高了（见下）。

## 它产出的图长什么样

| 特性 | 说明 |
|---|---|
| 矢量 SVG | Word 2016+ / LibreOffice 可直接插入，缩放不模糊（LaTeX 需 `svg` 宏包等额外转换步骤） |
| 无箭头、无填充色 | 图元一律 `fill="none"` + `stroke="black"`；另有一张白色底衬 `rect` 铺满画布 |
| 功能名竖排 | 汉字**逐字正立**堆叠，不是整体旋转 |
| 宋体优先 | 非 Windows 会回退到 Songti SC / Noto Serif CJK |
| 七项自检 | 图元越界、连线穿框、主干偏移、左右留白、列宽一致、文字缺失、文字撑框，任一不为 0 即失败 |

## 为什么适合配合 Agent 使用

这个工具把「写什么」和「怎么画」彻底分开：

| 环节 | 谁来做 | 理由 |
|---|---|---|
| 理解需求、抽取模块与功能项 | LLM | 本来就是模型擅长的：读文档、归纳层级、统一措辞 |
| 拼成 Markdown 表格 / JSON | LLM | 纯文本，模型输出稳定，格式错了肉眼就能看出来 |
| 坐标、换行、列宽、连线 | 脚本 | 确定性计算，不靠模型猜 |
| 判断这张图对不对 | 脚本自检 | 七项几何检查全 0 才产出；失败时打印具体是哪一项、哪个图元 |

对 agent 来说这是一份很干净的契约：**产出一份文本 → 跑一条命令 → 读那一行自检输出**。
不需要让模型去看图片，也不需要它估算像素坐标——那正是它最容易出错的地方。
自检不过时，终端会指明问题，agent 据此调整输入文本再跑一次即可。

## 版式与列宽

**版式只有一种**：根节点贴顶居中 → 主母线 → 模块框一层横排 → 子母线 → 竖排功能框。
（0.4.0 起移除了双排版式：文案一长上排必然越界，且与「第 1、2 层横排、第 3 层竖排」的常见规范不符。
旧 spec / 命令行里的 `rows`、`split` 会打印废弃提示并被忽略。）

列宽有两种模式：

| 模式 | 触发方式 | 效果 | 代价 |
|---|---|---|---|
| **等宽**（默认） | 不传列宽开关 | 所有列取最大宽，模块框等宽、主干**必然**正对中间两列的间隙 | 图更宽；窄列的模块框里会留白 |
| 按内容（紧凑） | `--compact-cols` | 各列按自己的功能框数 / 标题字数定宽，整排居中 | 列宽不等时主干可能落在某个模块框上方，看着像歪了 |

实测 8 模块（左 3 列 150 / 右 5 列 110）：等宽 1560×463，紧凑 1360×463。
默认等宽是为了「完全对称 + 主干正对间隙」；图太宽、插进文档会缩太小时才加 `--compact-cols`。

## 输入格式

### A. Markdown 表格（`--from-md`）

自动跳过表头与 `|---|` 分隔行、剥离前导序号，并**给模块标题补「模块」后缀**（`1 业主与认证` → `业主与认证模块`）：

```
| 模块 | 功能项 |
|---|---|
| 1 业主与认证 | 业主注册、登录认证、权限校验、个人资料 |
| 3 物业缴费 | 账单生成、在线缴费、欠费催缴、票据管理 |
```

### B. JSON spec（需要精确控制时）

```json
{
  "root": "在线图书借阅平台",
  "modules": [
    { "title": "图书资源管理", "funcs": ["图书录入", "分类编目", "馆藏查询"] }
  ]
}
```

模块顺序即文档顺序。

## 功能名太长、或带英文缩写怎么办

功能框是**竖排**的，文字按行距逐字往下堆，所以「放得下多少」是可以算出来的，不必目测：

| 内容 | 占用高度 |
|---|---|
| 1 个汉字 | 20 px |
| 1 个 ASCII 字符（默认整串旋转 90°） | 11.16 px（约 0.56 个汉字） |
| 1 个 ASCII 字符（`--latin-upright` 逐字符正立） | 20 px（= 1 个汉字） |

框高下限 152 px ⇒ 约 **7 个汉字当量**。像 `业主注册信息管理`（8 字 = 160 px），或
`MBTI偏好探索` 配 `--latin-upright`（4 + 4×20 = 160 px），都会超出 8 px——
**旧版会闷声产出一张「自检全 0 但字冒在框外」的图**。

现在有两道防线：

- **功能框按最长文案自动加高**：`box_h = max(152, 净高 + 16)`，同图所有框等高。
  文案都不长时仍是 152。
- **`text_over` 自检兜底**（硬失败）：真溢出会打印 `TEXT_OVER: func「…」超出框高 8.0 px` 并以退出码 1 结束。

想主动压低图高就**把文案拆短**（`智能家居设备管理` → `设备管理`），而不是缩字号——
字号 18 是对齐参考图定的，改小会让整图与样例不一致。

## 参数

| 参数 | 作用 |
|---|---|
| `--from-md <文件>` | 从 Markdown 表格读取结构 |
| `--root "<名称>"` | 根节点文字（不给则取 md 首行标题） |
| `--order 1,2,4,5` | 把这些编号的模块**提到最前**，其余保持原顺序 |
| `--latin-upright` | ASCII 缩写（AI / RFID）改为逐字符正立堆叠，而非整串旋转 90° |
| `--compact-cols` | 列宽按内容（各列不等宽），图更紧凑 |
| `--uniform-cols` | 已是默认行为，保留只为兼容旧命令 |
| `--slash-split` | 斜杠也算分隔符（**默认不算**，否则「预约／取消」这类名称会被拆成两项） |
| `-o <文件.svg>` | 输出路径；父目录不存在时自动创建 |
| `--rows` / `--split` | **已废弃**，只打印提示 |

输入有问题时给的是可读报错并以退出码 1 结束（文件不存在、JSON 不合法、缺 `root` / `modules`、
模块没有功能项、`--order` 编号越界），不会甩裸 traceback。

## 自检项

| 字段 | 含义 | 合格值 |
|---|---|---|
| `rect_out` | 图元越出画布 | 0 |
| `line_through` | 有连线穿过根节点框内部 | 0 |
| `trunk_off` | 主干竖线与「整排中心」「根框中心」的水平偏差 | 0 |
| `margin_off` | 模块排左右留白之差（否则整张图偏向一侧） | 0 |
| `col_diff` | 模块框最大宽与最小宽之差 | 默认 0；`--compact-cols` 时不判失败 |
| `missing` | 文字缺失 | 0 |
| `text_over` | 文字撑破所在框（竖排功能名超过框高，或根节点/模块名超过框宽） | 0 |

每一项都对应一个曾经真实发生过的 bug，详见 `SKILL.md` 的「坑」章节。
`trunk_off` / `margin_off` / `col_diff` 的基准量由自检**从 SVG 里实际画出的模块框反推**，
不复用布局阶段的中间量——两处算法一旦漂移就会被抓到。

## 可选：PNG 预览

**主产物是 SVG。** PNG 只用于快速预览，需要额外的 Node 依赖：

```bash
npm install @resvg/resvg-js --no-audit --no-fund
node scripts/render_svg2png.js out/example1.svg     # 输出到 out/png/
```

没有 Node 也能用：`render_svg2png.js` 会打印一句提示并**正常退出（code 0）**，不污染构建流程。

## 已知限制

1. **字体依赖。** 默认字体链是
   `SimSun → 宋体 → Songti SC → STSong → Noto Serif CJK SC → Source Han Serif SC → Noto Serif SC → serif`，
   **完全不联网**，不加载任何远程字体（产物 SVG 里没有外链、`@font-face` 或 `<image>`）。
   观感接近但字形不同：Windows 是宋体、macOS 是华文宋体、Linux 是思源宋体。要求必须某一种时，自行调整 `FONT_SONG`。
2. **字宽是估算的。** 布局用「汉字 1.0em / 西文 0.53em」估算文字宽度来决定框宽——这是宋体的实测经验值。**换成非等宽 CJK 字体时，估算可能偏小导致文字横向溢出框外**，此时调大 `BW` 或把模块名改短。
   竖向不再依赖估算：功能框高按最长文案的净高原样适配，并有 `text_over` 自检兜底（详见上一节）。
3. **模块很多时图会很宽。** 等宽列下 9 模块含宽列可达 2470px，插入 Word 按页宽缩放即可，但字会跟着变小；模块超过 12 个建议按子系统拆成两张图，或者加 `--compact-cols`。
4. **尽量别用命令行传中文。** Windows PowerShell 5.1 上直接敲 `--root "某某系统"` 没问题，但如果把调用语句写进一个 **.ps1 脚本**，那个脚本必须存成 UTF-8 **with BOM**，否则中文字面量会被读成 GBK，生成「内容乱码但自检依然全 0」的图。最稳的做法是把系统名写进 Markdown 首行标题或 JSON 的 `root` 字段。

## 作为 Agent Skill 使用

整目录放进你的 skills 目录即可当成 Agent Skill 用（Claude Code / WorkBuddy / Cursor 等）。
**这是它被设计出来的主要用法**：`SKILL.md` 是给 agent 看的调用手册，里面写了「先问清什么 → 写成什么格式的文本 → 跑哪条命令 → 看哪行输出判断成败」。

- 对话场景（推荐）：「帮我画张模块图」 → agent 读 `SKILL.md`，把需求整理成 spec 文本，跑命令，凭自检结果决定交付还是重试。
- 命令行场景：人自己写 Markdown 表格 / JSON 直接跑，README 就是这份说明书。

## 变更记录

见 [CHANGELOG.md](CHANGELOG.md)。

## 许可证

MIT License — 详见 [LICENSE](LICENSE)。
