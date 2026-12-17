# -*- coding: utf-8 -*-
"""
gen_module_tree.py —— 通用「系统功能模块图」生成器（单排标准版）

版式（唯一）：
  根节点贴顶居中 → 主母线 → 模块框一层横排 → 子母线 → 功能框（竖排中文）
  宋体、无箭头、无填充色、连线全黑。

  双排（根居中、模块上下两排）已在 v9 移除：那种版式在文案变长时上排必然越界，
  且与毕设样例的「第 1、2 层横排、第 3 层竖排」规范不符。旧 spec 里的
  rows / split 会被忽略并给出提示。

用法：
  python gen_module_tree.py spec.json -o 输出.svg
  python gen_module_tree.py --from-md 结构.md --root "某某管理系统" -o 输出.svg

可选开关：
  --latin-upright   拉丁串逐字符正立堆叠（AI / JWT 这类短缩写）
  --compact-cols    列宽按内容（各列不等宽）：图更紧凑，但列宽不等时主干会落在
                    某个模块框上方而不是间隙正上方，视觉上不如默认整齐
  --uniform-cols    v11 起已是**默认**行为，保留只为兼容旧命令（等同于不传任何列宽开关）

JSON spec 格式：
  {
    "root": "智慧社区物业管理系统",
    "modules": [
      {"title": "业主与认证模块", "funcs": ["业主注册", "登录认证", "权限校验"]},
      ...
    ]
  }

Markdown 表格输入（--from-md）支持这种行：
  | 1 业主与认证 | 业主注册、登录认证、权限校验 |
自动识别表头/分隔行，剥离前导序号，补“模块”后缀，功能项按 、,，/／ 切分。

自检项（非零即有问题）：
  rect_out      —— 图元越出画布
  line_through  —— 有连线穿过根节点框内部
  trunk_off     —— 主干竖线与「整排中心」「根框中心」的水平偏差，须 0
                   （整排左右留白对称，根框正对整排中心，主干落在主母线上）
  margin_off    —— 模块排左右留白之差，须 0（否则整张图看着偏）
  col_diff      —— 模块框最大宽度与最小宽度之差；默认（等宽列）须 0
  missing       —— 文字缺失（先按文档序拼串、反转义、去空白再匹配）
  text_over     —— 文字撑破所在的框（竖排功能名 > 框高，或根节点/模块名 > 框宽）

功能框高度会自动适配最长文案（只加不减：默认 152 是下限）。
"""
import html
import os
import re
import sys
import json
import math

# ---------------------------------------------------------------- 基础图元
FONT_SONG = ("'SimSun','宋体','Songti SC','STSong','Noto Serif CJK SC',"
             "'Source Han Serif SC','Noto Serif SC',serif")

# 运行期开关（由命令行设置，vtext 会读）
CFG = {'latin_upright': False}


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def text_w(s, fs=14):
    """宋体估宽：汉字约 1.0em，西文约 0.53em"""
    return sum(fs * (1.0 if ord(ch) > 127 else 0.53) for ch in s)


class Svg:
    def __init__(self, w, h, font=None):
        self.w, self.h = int(math.ceil(w)), int(math.ceil(h))
        self.font = font or FONT_SONG
        self.body = []

    def add(self, s):
        self.body.append('  ' + s)

    def save(self, path):
        head = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
                'viewBox="0 0 %d %d" font-family=%s>'
                % (self.w, self.h, self.w, self.h, '"' + self.font.replace("'", "") + '"'))
        doc = (head + '\n'
               + '<rect x="0" y="0" width="%d" height="%d" fill="white"/>\n' % (self.w, self.h)
               + '\n'.join(self.body) + '\n</svg>\n')
        d = os.path.dirname(os.path.abspath(path))
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(doc)
        return path


def T(x, y, s, fs=14, anchor='middle', bold=False):
    w = '600' if bold else 'normal'
    return ('<text x="%.1f" y="%.1f" font-size="%d" text-anchor="%s" font-weight="%s" '
            'fill="black">%s</text>' % (x, y, fs, anchor, w, esc(s)))


def rect(x, y, w, h, sw=1.5, dash=None):
    d = ' stroke-dasharray="%s"' % dash if dash else ''
    return ('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="none" '
            'stroke="black" stroke-width="%s"%s/>' % (x, y, w, h, sw, d))


def line(x1, y1, x2, y2, sw=1.4, dash=None, marker=False):
    d = ' stroke-dasharray="%s"' % dash if dash else ''
    m = ' marker-end="url(#ar)"' if marker else ''
    return ('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="black" '
            'stroke-width="%s"%s%s/>' % (x1, y1, x2, y2, sw, d, m))


def _vtext_items(text, fs=18, lh=20):
    """把文字切成竖排片段 → [(文本, 是否旋转, 该片段占高)]

    汉字逐字正立堆叠（各占一个行距）；连续 ASCII 段整体旋转 90°（占高 = 字符数 ×
    字号 × 0.62，即西文平均字宽）。CFG['latin_upright'] 时拉丁串改为逐字符正立。
    排版与「量尺寸」共用这一段逻辑，避免两处算法漂移。
    """
    runs, cur, cur_ascii = [], '', None
    for ch in text:
        a = ord(ch) < 128
        if cur and a != cur_ascii:
            runs.append((cur, cur_ascii))
            cur = ''
        cur += ch
        cur_ascii = a
    if cur:
        runs.append((cur, cur_ascii))

    items = []
    for s, is_ascii in runs:
        if is_ascii:
            s = s.strip()
            if not s:
                continue
            if CFG['latin_upright']:
                for ch in s:                       # 逐字符正立，各占一行
                    items.append((ch, False, lh))
            else:
                items.append((s, True, len(s) * fs * 0.62))
        else:
            for ch in s:
                items.append((ch, False, lh))
    return items


def vtext_h(text, fs=18, lh=20):
    """竖排后占用的总高度（= 各片段占高之和）"""
    return sum(i[2] for i in _vtext_items(text, fs, lh))


def vtext_w(text, fs=18, lh=20):
    """竖排后占用的最大宽度（非汉字按 1em 保守估，旋转的 ASCII 段同理）"""
    ws = [fs * (0.75 if rot else 1.0) for _, rot, _ in _vtext_items(text, fs, lh)]
    return max(ws) if ws else 0.0


def vtext(cx, cy, text, fs=18, lh=20):
    """竖排文字：汉字逐字正立堆叠；连续 ASCII 段整体旋转 90°（符合中文竖排排版习惯）

    注意 rotate(90) 才是标准方向（等同 Word/CSS vertical-rl 对拉丁文的处理）。
    若设了 CFG['latin_upright']（命令行 --latin-upright），拉丁串改为逐字符正立堆叠，
    适合 AI / JWT 这类短缩写（与部分参考图一致）。
    """
    items = _vtext_items(text, fs, lh)
    total = sum(i[2] for i in items)
    y = cy - total / 2.0
    out = []
    for s, is_ascii, hgt in items:
        if is_ascii:
            out.append('<text x="0" y="0" font-size="%.1f" text-anchor="middle" fill="black" '
                       'transform="translate(%.1f,%.1f) rotate(90)">%s</text>'
                       % (fs, cx, y + hgt / 2.0, esc(s)))
        else:
            out.append(T(cx, y + hgt / 2.0 + fs * 0.36, s, fs))
        y += hgt
    return out


# ---------------------------------------------------------------- 布局参数
BW, BG, BH = 30, 10, 152          # 功能框：宽 / 间距 / 高（BH 是下限，实际会按文案加高）
BH_PAD = 16                       # 功能框自动加高时上下预留的总量
VF, VLH = 18, 20                  # 竖排文字：字号 / 行距
MF, MODH = 14, 36                 # 模块框：字号 / 高
RW, RH, RF = 300, 46, 16          # 根节点框：宽 / 高 / 字号
GAP, MARGIN = 40, 40              # 列间距 / 画布边距
BUS_GAP, G1, G2, G3 = 86, 40, 34, 24   # 根→主母线 / 模块→主母线 / 模块→子母线 / 子母线→功能框
BOTTOM_PAD = 28                   # 功能框底边到画布底边的留白

# 运行期开关（由命令行设置）
CFG = {'latin_upright': False, 'uniform_cols': True}


def fit_box_height(modules, base=None, pad=BH_PAD):
    """功能框高度 = max(基准高, 最长文案竖排净高 + 留白)

    **只加不减**：文案都短时仍是基准高（默认 152），既有图件的尺寸一字不变；
    文案长时整体加高，保证不撑爆。同图内所有功能框等高，视觉整齐。
    """
    base = BH if base is None else base
    need = [vtext_h(f, VF, VLH) for m in modules for f in m['funcs']]
    return max(base, int(math.ceil((max(need) if need else 0) + pad)))


def col_width(mod):
    """模块列宽 = max(该模块所有功能框总宽, 模块标题宽 + 26)"""
    n = len(mod['funcs'])
    gw = n * BW + (n - 1) * BG
    return max(gw, text_w(mod['title'], MF) + 26)


def col_widths(mods):
    """每列的宽度。

    **默认等宽**（全部取最大值）：模块框等宽、主干必然正对中间两列的间隙，
    视觉最整齐 —— 列宽不等时主干会落在某个模块框上方而不是间隙正上方，看着像歪了。
    代价是宽列多的图会变宽、窄列的模块框里留白。

    `--compact-cols` 时改回按内容取宽，图更紧凑。
    """
    ws = [col_width(m) for m in mods]
    if CFG['uniform_cols'] and ws:
        return [max(ws)] * len(ws)
    return ws


def row_width(mods):
    return sum(col_widths(mods)) + GAP * (len(mods) - 1) if mods else 0


def row_center_from_svg_rects(mod_rects):
    """由 SVG 里**实际画出来**的模块框反推整排中心（自检用，不复用 draw 的中间量）"""
    if not mod_rects:
        return None
    return (min(x for x, _ in mod_rects) + max(x + w for x, w in mod_rects)) / 2.0


def validate_modules(modules, src):
    """输入校验：空列表 / 空标题 / 空功能项都给出可读报错，而不是抛 IndexError"""
    if not modules:
        sys.exit('错误：%s 里没有解析出任何模块（至少要一行「| 模块 | 功能项 |」）' % src)
    for i, m in enumerate(modules, 1):
        title = (m.get('title') or '').strip()
        if not title:
            sys.exit('错误：第 %d 个模块缺少 title' % i)
        funcs = [str(f).strip() for f in (m.get('funcs') or []) if str(f).strip()]
        if not funcs:
            sys.exit('错误：模块「%s」没有功能项（funcs 为空），功能模块图每个模块至少要有一个功能框' % title)
        m['title'] = title
        m['funcs'] = funcs


def draw(root, modules, out_path):
    """单排布局：根贴顶居中，模块与功能框全部在其下方

    整排**左右留白严格相等**，根框与主干都对准整排中心。
    （v9 之前是把「中间两列的间隙中点」钉到画布中心，列宽不等时整排会整体偏向一侧，
    左 40px 右 160px 那种，看着就是「不对称」。）
    """
    total = row_width(modules)
    widths = col_widths(modules)
    cols = []
    x = 0.0
    for cw in widths:
        cols.append((x, cw))
        x += cw + GAP

    W = max(total + 2 * MARGIN, RW + 2 * MARGIN)
    cxc = W / 2.0
    x0 = cxc - total / 2.0

    cy = MARGIN + RH / 2.0                       # 根贴顶
    bus_y = cy + BUS_GAP                         # 主母线
    mod_top = bus_y + G1
    mod_bottom = mod_top + MODH
    sub_y = mod_bottom + G2                      # 子母线
    ft = sub_y + G3                              # 功能框顶
    fb = ft + BH                                 # 功能框底
    H = fb + BOTTOM_PAD

    svg = Svg(W, H)
    over = []                                    # 文字撑破框的清单（供 text_over 自检）
    root_rect = (cxc - RW / 2, cy - RH / 2, RW, RH)
    svg.add(rect(*root_rect, sw=1.6))
    svg.add(T(cxc, cy + RF * 0.36, root, RF))
    if text_w(root, RF) > RW - 10:
        over.append(('root', root, text_w(root, RF) - (RW - 10), '宽'))

    centers = []
    x = x0
    for m, (_, cw) in zip(modules, cols):
        centers.append((x + cw / 2.0, m, cw))
        x += cw + GAP

    # 主母线 + 主干：主干从根框的**下边**出发（取外侧边，否则会把根框捅穿）
    svg.add(line(centers[0][0], bus_y, centers[-1][0], bus_y))
    svg.add(line(cxc, cy + RH / 2.0, cxc, bus_y))

    for ccx, m, cw in centers:
        svg.add(line(ccx, bus_y, ccx, mod_top))
        svg.add(rect(ccx - cw / 2, mod_top, cw, MODH))
        svg.add(T(ccx, mod_top + MODH / 2 + MF * 0.36, m['title'], MF))
        if text_w(m['title'], MF) > cw - 4:
            over.append(('module', m['title'], text_w(m['title'], MF) - (cw - 4), '宽'))
        svg.add(line(ccx, mod_bottom, ccx, sub_y))
        n = len(m['funcs'])
        gw = n * BW + (n - 1) * BG
        gx = ccx - gw / 2.0
        fcs = [gx + BW / 2.0 + i * (BW + BG) for i in range(n)]
        svg.add(line(fcs[0], sub_y, fcs[-1], sub_y))
        for fx, fn in zip(fcs, m['funcs']):
            th, tw = vtext_h(fn, VF, VLH), vtext_w(fn, VF, VLH)
            if th > BH:
                over.append(('func', fn, th - BH, '高'))
            if tw > BW:
                over.append(('func', fn, tw - BW, '宽'))
            svg.add(line(fx, sub_y, fx, ft))
            svg.add(rect(fx - BW / 2, ft, BW, BH))
            for e in vtext(fx, ft + BH / 2.0, fn, VF, VLH):
                svg.add(e)

    svg.save(out_path)
    return root_rect, {'trunk_x': cxc, 'over': over}


# ---------------------------------------------------------------- 自检
RECT_RE = re.compile(r'<rect x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" '
                     r'height="([\d.]+)" fill="none"')
LINE_RE = re.compile(r'<line x1="([-\d.]+)" y1="([-\d.]+)" '
                     r'x2="([-\d.]+)" y2="([-\d.]+)"')


def check(path, root_rect, expect, info=None):
    s = open(path, encoding='utf-8').read()
    W_, H_ = map(float, re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', s).groups())

    rects = [tuple(map(float, r)) for r in RECT_RE.findall(s)]
    out_ = [b for b in rects if b[0] < 0 or b[1] < 0
            or b[0] + b[2] > W_ or b[1] + b[3] > H_]

    rx0, ry0, rw, rh = root_rect
    eps, through = 1.0, 0
    for m in LINE_RE.finditer(s):
        a, b, c, d = map(float, m.groups())
        if abs(b - d) < 0.5:
            if (ry0 + eps < b < ry0 + rh - eps
                    and min(max(a, c), rx0 + rw) - max(min(a, c), rx0) > eps):
                through += 1
        elif abs(a - c) < 0.5:
            if (rx0 + eps < a < rx0 + rw - eps
                    and min(max(b, d), ry0 + rh) - max(min(b, d), ry0) > eps):
                through += 1

    # 竖排会把一个词拆成多个 <text>（且 ASCII 段会 strip 掉空格），写入时又把
    # & < > 转义成了实体 —— 因此必须先反转义、再按文档序拼成一整串、去空白后匹配。
    flat = html.unescape(''.join(re.findall(r'<text[^>]*>([^<]*)</text>', s))).replace(' ', '')
    missing = [e for e in expect if e.replace(' ', '') not in flat]

    # 主干竖线必须同时对准「整排中心」与「根框中心」（差 0.1px 以上眼睛就看得出歪）；
    # 模块排左右留白也必须相等，否则整张图看着偏向一侧。
    # 这些量都从 SVG 里**实际画出的**图元反推，而不是复用 draw 的中间量，
    # 这样 draw 与 check 两处算法一旦漂移就会被抓到。
    mod_rects = sorted((b[0], b[2]) for b in rects if abs(b[3] - MODH) < 0.5
                       and not (abs(b[0] - rx0) < 0.5 and abs(b[2] - rw) < 0.5))
    trunk_x, trunk_missing = None, False
    root_bottom = ry0 + rh
    for m in LINE_RE.finditer(s):
        a, b, c, d = map(float, m.groups())
        if abs(a - c) < 0.5 and abs(min(b, d) - root_bottom) < 0.5 and max(b, d) > root_bottom + 1:
            trunk_x = a
            break
    row_cx = row_center_from_svg_rects(mod_rects)
    if trunk_x is None or row_cx is None:
        trunk_off = -1.0
        trunk_missing = True
        margin_off = -1.0
        col_diff = -1.0
    else:
        root_cx = rx0 + rw / 2.0
        trunk_off = max(abs(trunk_x - row_cx), abs(trunk_x - root_cx))
        row_l = min(x for x, _ in mod_rects)
        row_r = max(x + w for x, w in mod_rects)
        margin_off = abs(row_l - (W_ - row_r))
        ws = [w for _, w in mod_rects]
        col_diff = max(ws) - min(ws)

    # 文字撑破所在框：竖排功能名超过框高、根节点/模块名超过框宽
    over = (info or {}).get('over', [])

    print('%-28s size=%dx%d  rect_out=%d  line_through=%d  trunk_off=%.1f  margin_off=%.1f  '
          'col_diff=%.1f  missing=%d  text_over=%d'
          % (os.path.basename(path), int(W_), int(H_), len(out_), through,
             trunk_off, margin_off, col_diff, len(missing), len(over)))
    if missing:
        print('   MISSING:', missing)
    if trunk_missing:
        print('   TRUNK: 在 SVG 里没找到从根框下边出发的主干竖线，或没找到模块框')
    elif margin_off > 0.1:
        print('   MARGIN: 模块排左右留白不等（差 %.1f px），整张图会偏向一侧' % margin_off)
    if not trunk_missing and col_diff > 0.1 and CFG['uniform_cols']:
        print('   COLS: 模块框不等宽（差 %.1f px），主干可能落在某个模块框上方而不是间隙正上方'
              % col_diff)
    for kind, text, amt, axis in over:
        print('   TEXT_OVER: %s「%s」超出框%s %.1f px' % (kind, text, axis, amt))
    if over:
        axes = {a for _, _, _, a in over}
        tip = []
        if '高' in axes:
            tip.append('竖排超高：功能框已自动加高仍不够（估算外的字体更挤），'
                       '把文案拆短或调小 VF / VLH')
        if '宽' in axes:
            tip.append('横向超宽：把功能框调宽（BW）、字号调小，或把文案改短')
        print('   提示：%s。' % '；'.join(tip))
    bad = bool(out_ or through or missing or over or trunk_missing) \
        or trunk_off > 0.1 or margin_off > 0.1 \
        or (CFG['uniform_cols'] and col_diff > 0.1)
    return not bad


# ---------------------------------------------------------------- 输入解析
NUM_PREFIX = re.compile(r'^\s*(\d+[\.、]?\s*)+')
SEP_DEFAULT = r'[、,，]+'          # 默认：顿号/逗号才是「功能项」分隔符
SEP_WITH_SLASH = r'[、,，/／]+'     # --slash-split：连斜杠也拆（慎，「预约／取消」会被拆成两项）


def parse_md(path, sep=SEP_DEFAULT):
    """解析『| 模块 | 功能项 |』形式的 Markdown 表格"""
    mods = []
    for raw in open(path, encoding='utf-8').read().splitlines():
        row = raw.strip()
        if not row.startswith('|'):
            continue
        cells = [c.strip() for c in row.strip('|').split('|')]
        if len(cells) < 2:
            continue
        if set(cells[0]) <= set('-: ') or set(cells[1]) <= set('-: '):
            continue                                   # 分隔行 |---|---|
        title, funcs = cells[0], cells[1]
        if title in ('模块', '子模块', '功能模块') or funcs in ('功能', '功能点'):
            continue                                   # 表头
        title = NUM_PREFIX.sub('', title).strip()
        if not title.endswith('模块'):
            title += '模块'
        funcs = [f.strip() for f in re.split(sep, funcs) if f.strip()]
        if title and funcs:
            mods.append({'title': title, 'funcs': funcs})
    return mods


def argval(argv, name):
    return argv[argv.index(name) + 1] if name in argv else None


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    out = argval(argv, '-o') or '功能模块图.svg'
    if '--latin-upright' in argv:
        CFG['latin_upright'] = True
    if '--uniform-cols' in argv:
        CFG['uniform_cols'] = True          # v11 起已是默认，留着兼容旧命令
    if '--compact-cols' in argv:
        CFG['uniform_cols'] = False

    for flag, val in (('--rows', argval(argv, '--rows')), ('--split', argval(argv, '--split'))):
        if val is not None:
            print('提示：%s 已废弃（双排版式已移除），本图固定为单排；该参数被忽略。' % flag)

    if '--from-md' in argv:
        md = argval(argv, '--from-md')
        if not os.path.isfile(md):
            sys.exit('错误：找不到输入文件 %s' % md)
        modules = parse_md(md, SEP_WITH_SLASH if '--slash-split' in argv else SEP_DEFAULT)
        root = argval(argv, '--root') or (
            re.sub(r'^#+\s*', '', open(md, encoding='utf-8').readline()).strip() or '系统')
        src = md
    else:
        spec_path = argv[0]
        if not os.path.isfile(spec_path):
            sys.exit('错误：找不到输入文件 %s' % spec_path)
        try:
            js = json.load(open(spec_path, encoding='utf-8'))
        except Exception as e:
            sys.exit('错误：%s 不是合法 JSON：%s' % (spec_path, e))
        for key in ('rows', 'split'):
            if key in js:
                print('提示：spec 里的 %s 已废弃（双排版式已移除），本图固定为单排；该字段被忽略。' % key)
        if not js.get('root'):
            sys.exit('错误：spec 缺少 root（根节点文字）')
        if not isinstance(js.get('modules'), list):
            sys.exit('错误：spec 缺少 modules 数组')
        root, modules, src = js['root'], js['modules'], spec_path

    validate_modules(modules, src)

    order = argval(argv, '--order')
    if order:
        try:
            idx = [int(x) - 1 for x in order.split(',')]
        except ValueError:
            sys.exit('错误：--order 只能写模块编号，收到：%s' % order)
        bad = [i + 1 for i in idx if i < 0 or i >= len(modules)]
        if bad:
            sys.exit('错误：--order 里的编号 %s 越界（共 %d 个模块，编号 1~%d）'
                     % (bad, len(modules), len(modules)))
        modules = [modules[i] for i in idx] + \
                  [m for j, m in enumerate(modules) if j not in idx]

    global BH
    BH = fit_box_height(modules)               # 功能框高按最长文案自适应（只加不减）
    print('modules=%d  版式=单排  排宽=%d  box_h=%d  latin_upright=%s  列宽=%s'
          % (len(modules), row_width(modules), BH, CFG['latin_upright'],
             '等宽' if CFG['uniform_cols'] else '按内容'))
    rr, info = draw(root, modules, out)
    expect = [root] + [m['title'] for m in modules] + \
             [f for m in modules for f in m['funcs']]
    ok = check(out, rr, expect, info)
    print('SVG ->', os.path.abspath(out), '| self-check', 'OK' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
