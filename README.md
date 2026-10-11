# modfigure — 中文功能模块图生成器

把「模块 + 功能项」的清单，一键生成**矢量功能模块图**（SVG）：根节点 → 模块 → 功能，功能名中文竖排，无填充、无箭头。

Turn a plain list of modules and functions into a clean SVG tree diagram with vertically-set Chinese labels. Zero mandatory dependencies.

<p>
  <img src="examples/case1-community-double-row/output/png/example1-double-row.png" alt="example: double row layout" width="70%">
</p>

*示例：智慧社区物业管理系统，9 个模块自动分成上下两排（990×800）。同一个仓库里还有单排版式的示例，见 [`examples/`](examples)。*

---

## 快速开始

不需要 `pip install`，也没有强制依赖，Python 3.8+ 就能跑。

```bash
# 从 Markdown 表格读结构
python scripts/gen_module_tree.py \
  --from-md examples/case1-community-double-row/structure.md \
  -o out/example1.svg

# 从 JSON 读结构
python scripts/gen_module_tree.py \
  examples/case2-library-single-row/spec.json -o out/example2.svg
```

Windows 上有包装脚本，会自己找解释器：

```powershell
.\scripts\draw.ps1 --from-md .\examples\case1-community-double-row\structure.md -o .\out\fig.svg
```

跑完会打印一行自检结果，**四项全 0 才算生成合格**，不合格以退出码 1 结束：

```
example1-double-row.svg  size=990x800  rect_out=0  line_through=0  trunk_off=-1.0  missing=0
```

## 它产出的图长什么样

| 特性 | 说明 |
|---|---|
| 矢量 SVG | Word 2016+ / LibreOffice / 现代 LaTeX 可直接插入，缩放不模糊 |
| 无箭头、无填充色 | 全部 `fill="none"` + `stroke="black"` |
| 功能名竖排 | 汉字**逐字正立**堆叠，不是整体旋转 |
| 宋体优先 | 非 Windows 会回退到 Songti SC / Noto Serif CJK |
| 四项自检 | 图元越界、连线穿框、主干偏移、文字缺失，任一不为 0 即失败 |

## 两种版式

| 版式 | 触发方式 | 长什么样 | 适用 |
|---|---|---|---|
| **双排**（默认） | 不传 `--rows` | 根节点居中，模块上下两排镜像展开 | 模块多（8~12），图要紧凑 |
| **单排** | `--rows 1` 或 JSON 里 `"rows": 1` | 根节点贴顶，模块与功能框整排在其下方 | 模块少（5~8） |

## 输入格式

### A. Markdown 表格（`--from-md`）

自动跳过表头与 `|---|` 分隔行、剥离前导序号：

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
  "rows": 1,
  "modules": [
    { "title": "图书资源管理", "funcs": ["图书录入", "分类编目", "馆藏查询"] }
  ]
}
```

`rows` 和 `split` 都可省略（默认双排 + 自动择最优切分点）。

## 参数

| 参数 | 作用 |
|---|---|
| `--from-md <文件>` | 从 Markdown 表格读取结构 |
| `--root "<名称>"` | 根节点文字（不给则取 md 首行标题） |
| `--rows 1` | 单排版式 |
| `--order 1,2,4,5` | 手动指定「放上排」的模块编号，其余按原顺序放下排 |
| `--latin-upright` | ASCII 缩写（AI / RFID）改为逐字符正立堆叠，而非整串旋转 90° |
| `--slash-split` | 斜杠也算分隔符（**默认不算**，否则「预约／取消」这类名称会被拆成两项） |
| `-o <文件.svg>` | 输出路径 |

## 自检项

| 字段 | 含义 | 合格值 |
|---|---|---|
| `rect_out` | 图元越出画布 | 0 |
| `line_through` | 有连线穿过根节点框内部 | 0 |
| `trunk_off` | 主干竖线与中间模块框中心的水平偏差 | 0（双排模式下输出 `-1` 表示不适用） |
| `missing` | 文字缺失 | 0 |

每一项都对应一个曾经真实发生过的 bug，详见 `SKILL.md` 的「坑」章节。

## 可选：PNG 预览

**主产物是 SVG。** PNG 只用于快速预览，需要额外的 Node 依赖：

```bash
npm install @resvg/resvg-js --no-audit --no-fund
node scripts/render_svg2png.js out/example1.svg     # 输出到 out/png/
```

没有 Node 也能用：`render_svg2png.js` 会打印一句提示并**正常退出（code 0）**，不污染构建流程。

## 已知限制

1. **字体依赖。** 默认字体族是 Windows 的 `SimSun`。macOS 回退到 `Songti SC`、Linux 到 `Noto Serif CJK`，观感接近但字形不同。要求必须用宋体时，需自行安装并调整 `FONT_SONG`。
2. **字宽是估算的。** 布局用「汉字约 0.53em」估算文字宽度来决定框宽——这是宋体的实测经验值。**换成非等宽 CJK 字体时，估算可能偏小导致文字溢出框外**，此时请把模块名改短或用 `--order` 调整分布。
3. **自动切分只挑切分点，不重排顺序。** 保持你文档里的模块编号顺序，只在哪儿断开做选择。想要「两排宽度更均衡」就得打乱编号顺序——那时用 `--order` 手动指定。
4. **尽量别用命令行传中文。** Windows PowerShell 5.1 上直接敲 `--root "某某系统"` 没问题，但如果把调用语句写进一个 **.ps1 脚本**，那个脚本必须存成 UTF-8 **with BOM**，否则中文字面量会被读成 GBK，生成「内容乱码但自检依然全 0」的图。最稳的做法是把系统名写进 Markdown 首行标题或 JSON 的 `root` 字段。

## 作为 Agent Skill 使用

整目录放进你的 skills 目录即可当成 Agent Skill 用（Claude Code / WorkBuddy / Cursor 等），`SKILL.md` 里写了 agent 该怎么调用。命令行用法对人类更直接，Skill 版适合「帮我画张模块图」这类对话场景。

## 许可证

MIT License — 详见 [LICENSE](LICENSE)。
