# -*- coding: utf-8 -*-
"""
gen_module_tree.py —— 通用「系统功能模块图」生成器

风格：
  根节点居中 + 模块分上下两排 + 功能框竖排文字 + 宋体 + 无箭头 + 无填充色

用法：
  python gen_module_tree.py spec.json -o 输出.svg
  python gen_module_tree.py --from-md 结构.md --root "某某管理系统" -o 输出.svg

JSON spec 格式：
  {
    "root": "智慧社区物业管理系统",
    "modules": [
      {"title": "业主与认证模块", "funcs": ["业主注册", "登录认证", "权限校验", "个人资料"]},
      ...
    ],
    "split": null          // 可选：强制上排模块个数（不填=自动按两排等宽择最优）
  }

Markdown 表格输入（--from-md）支持这种行：
  | 1 业主与认证 | 业主注册、登录认证、权限校验、个人资料 |
自动识别表头/分隔行，剥离前导序号，补“模块”后缀，功能项按 、,，/／ 切分。

自检项（非零即有问题）：
  rect_out      —— 图元越出画布
  line_through  —— 有连线穿过根节点框内部
  missing       —— 文字缺失（先按文档序拼串再匹配，避免竖排拆字误报）
  text_over     —— 文字撑破所在的框（竖排功能名 > 框高，或根节点/模块名 > 框宽）

功能框高度会自动适配最长文案（只加不减：默认 152 是下限），
所以文案再长也不会撑爆框——真撑爆了会被 text_over 抓住并让退出码变 1。
"""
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
    """宋体估宽：汉字约 0.53em，西文约 1.0em"""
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


def row_width(mods):
    return sum(col_width(m) for m in mods) + GAP * (len(mods) - 1) if mods else 0


def row_ref_offset(mods):
    """该排「主干竖线应对准的点」相对整排左边缘的偏移

    奇数列 → 中间那一列的中心（根节点正对中间模块）
    偶数列 → 中间两列之间的间隙中点
    不这么做的话，列宽不等时母线/整排中心与中间模块中心会错开几 px，看着就是「线歪了」。
    """
    n = len(mods)
    if not n:
        return 0.0
    start = [0.0]                                   # start[j] = 第 j 列相对整排左边缘的偏移
    for m in mods:
        start.append(start[-1] + col_width(m) + GAP)
    if n % 2 == 1:
        j = n // 2
        return start[j] + col_width(mods[j]) / 2.0
    j = n // 2
    return start[j] - GAP / 2.0


def auto_split(mods):
    """保持原始顺序，枚举切分点，选「上下两排宽度差最小」的方案"""
    best, k_best = None, 1
    for k in range(1, len(mods)):
        diff = abs(row_width(mods[:k]) - row_width(mods[k:]))
        if best is None or diff < best:
            best, k_best = diff, k
    return k_best


def build_spec(root, modules, split=None, rows=2):
    """rows=1：全部模块单排横排（根在顶部居中）；rows=2：模块分上下两排（根在正中）"""
    if rows == 1:
        return {'root': root, 'top': list(modules), 'bot': [], 'rows': 1}
    k = split if (split and 0 < split < len(modules)) else auto_split(modules)
    return {'root': root, 'top': modules[:k], 'bot': modules[k:], 'rows': 2}


def draw(spec, out_path):
    top, bot = spec['top'], spec['bot']
    rows = spec.get('rows', 2)
    x0_single = None
    if rows == 1:
        # 单排：把「主干应对准的点」钉到画布中心，整排据此左偏/右偏，
        # 这样根节点、主干、中间模块三者严格共线（不会差几 px 显得歪）。
        total = row_width(top)
        ref = row_ref_offset(top)
        # 画布两侧都留出足够空间：偏移量 |ref - total/2| 要加到较窄的一侧
        W = max(total + 2 * MARGIN + 2 * abs(ref - total / 2.0),
                RW + 2 * MARGIN)
        cxc = W / 2.0
        x0_single = cxc - ref
        cy = MARGIN + RH / 2.0            # 根贴顶
    else:
        # 排宽比根节点框还窄时（模块很少），画布必须至少容得下根框，否则根框越界
        W = max(max(row_width(top), row_width(bot)) + MARGIN * 2, RW + MARGIN * 2)
        cxc = W / 2.0
        cy = 400.0
    H = cy + BUS_GAP + G1 + MODH + G2 + G3 + BH + 28

    svg = Svg(W, H)
    boxes = []
    over = []                                  # 文字撑破框的清单（供 text_over 自检）
    root_rect = (cxc - RW / 2, cy - RH / 2, RW, RH)
    svg.add(rect(*root_rect, sw=1.6))
    svg.add(T(cxc, cy + RF * 0.36, spec['root'], RF))
    if text_w(spec['root'], RF) > RW - 10:
        over.append(('root', spec['root'],
                     text_w(spec['root'], RF) - (RW - 10), '宽'))

    def draw_row(mods, updown, x0=None):
        """updown=+1 上排（功能框朝上）；-1 下排（功能框朝下）"""
        if not mods:
            return
        total = row_width(mods)
        if x0 is None:
            x0 = (W - total) / 2.0
        bus_y = cy + updown * -BUS_GAP
        if updown > 0:
            mod_bottom, mod_top = bus_y - G1, bus_y - G1 - MODH
            sub_y = mod_top - G2
            fb, ft = sub_y - G3, sub_y - G3 - BH
        else:
            mod_top, mod_bottom = bus_y + G1, bus_y + G1 + MODH
            sub_y = mod_bottom + G2
            ft, fb = sub_y + G3, sub_y + G3 + BH

        centers = []
        for m in mods:
            cw = col_width(m)
            centers.append((x0 + cw / 2.0, m, cw))
            boxes.append((x0, cw))
            x0 += cw + GAP

        # 主母线 + 主干：主干必须从根框的「外侧边」出发（上排取上边、下排取下边）
        svg.add(line(centers[0][0], bus_y, centers[-1][0], bus_y))
        svg.add(line(cxc, cy - updown * (RH / 2.0), cxc, bus_y))

        for ccx, m, cw in centers:
            svg.add(line(ccx, bus_y, ccx, mod_bottom if updown > 0 else mod_top))
            svg.add(rect(ccx - cw / 2, mod_top, cw, MODH))
            svg.add(T(ccx, mod_top + MODH / 2 + MF * 0.36, m['title'], MF))
            if text_w(m['title'], MF) > cw - 4:
                over.append(('module', m['title'],
                             text_w(m['title'], MF) - (cw - 4), '宽'))
            svg.add(line(ccx, mod_top if updown > 0 else mod_bottom, ccx, sub_y))
            gw = len(m['funcs']) * BW + (len(m['funcs']) - 1) * BG
            gx = ccx - gw / 2.0
            fcs = [gx + BW / 2.0 + i * (BW + BG) for i in range(len(m['funcs']))]
            svg.add(line(fcs[0], sub_y, fcs[-1], sub_y))
            for fx, fn in zip(fcs, m['funcs']):
                th, tw = vtext_h(fn, VF, VLH), vtext_w(fn, VF, VLH)
                if th > BH:
                    over.append(('func', fn, th - BH, '高'))
                if tw > BW:
                    over.append(('func', fn, tw - BW, '宽'))
                svg.add(line(fx, sub_y, fx, fb if updown > 0 else ft))
                svg.add(rect(fx - BW / 2, ft, BW, BH))
                for e in vtext(fx, ft + BH / 2.0, fn, VF, VLH):
                    svg.add(e)

    if rows == 1:
        draw_row(top, -1, x0_single)      # 单排：模块与功能框全部在根节点下方
    else:
        draw_row(top, +1)
        draw_row(bot, -1)
    mid = boxes[len(boxes) // 2] if (rows == 1 and boxes) else None
    svg.save(out_path)
    return root_rect, {'trunk_x': cxc, 'mid': mid, 'over': over}


# ---------------------------------------------------------------- 自检
def check(path, root_rect, expect, info=None):
    s = open(path, encoding='utf-8').read()
    W_, H_ = map(float, re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', s).groups())

    rects = [tuple(map(float, r)) for r in
             re.findall(r'<rect x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" '
                        r'height="([\d.]+)" fill="none"', s)]
    out_ = [b for b in rects if b[0] < 0 or b[1] < 0
            or b[0] + b[2] > W_ or b[1] + b[3] > H_]

    rx0, ry0, rw, rh = root_rect
    eps, through = 1.0, 0
    for m in re.finditer(r'<line x1="([-\d.]+)" y1="([-\d.]+)" '
                         r'x2="([-\d.]+)" y2="([-\d.]+)"', s):
        a, b, c, d = map(float, m.groups())
        if abs(b - d) < 0.5:
            if (ry0 + eps < b < ry0 + rh - eps
                    and min(max(a, c), rx0 + rw) - max(min(a, c), rx0) > eps):
                through += 1
        elif abs(a - c) < 0.5:
            if (rx0 + eps < a < rx0 + rw - eps
                    and min(max(b, d), ry0 + rh) - max(min(b, d), ry0) > eps):
                through += 1

    # 竖排会把一个词拆成多个 <text>（且 ASCII 段会 strip 掉空格），
    # 因此必须先把所有 <text> 内容按文档序拼成一整串、并去掉空白后再匹配。
    flat = ''.join(re.findall(r'<text[^>]*>([^<]*)</text>', s)).replace(' ', '')
    missing = [e for e in expect if e.replace(' ', '') not in flat]

    # 单排：主干竖线必须与中间那个模块框的中心严格共线（差 0.1px 以上眼睛就看得出歪）
    trunk_off = -1.0
    if info and info.get('mid'):
        box_x, box_w = info['mid']
        trunk_off = abs((root_rect[0] + root_rect[2] / 2.0) - (box_x + box_w / 2.0))

    # 文字撑破所在框：竖排功能名超过框高、根节点/模块名超过框宽
    over = (info or {}).get('over', [])

    print('%-28s size=%dx%d  rect_out=%d  line_through=%d  trunk_off=%.1f  missing=%d  '
          'text_over=%d'
          % (os.path.basename(path), int(W_), int(H_), len(out_), through,
             trunk_off, len(missing), len(over)))
    if missing:
        print('   MISSING:', missing)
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
    bad = bool(out_ or through or missing or over) or (trunk_off > 0.1)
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


def main(argv):
    out = argv[argv.index('-o') + 1] if '-o' in argv else '功能模块图.svg'
    if '--latin-upright' in argv:
        CFG['latin_upright'] = True
    rows = 1 if '--rows' in argv and argv[argv.index('--rows') + 1] == '1' else None
    if '--from-md' in argv:
        md = argv[argv.index('--from-md') + 1]
        modules = parse_md(md, SEP_WITH_SLASH if '--slash-split' in argv else SEP_DEFAULT)
        root = argv[argv.index('--root') + 1] if '--root' in argv else (
            re.sub(r'^#+\s*', '', open(md, encoding='utf-8').readline()).strip() or '系统')
        if '--order' in argv:
            # --order 1,2,4,5 ：按文档编号指定「放上排」的模块，其余按原顺序放下排
            idx = [int(x) - 1 for x in argv[argv.index('--order') + 1].split(',')]
            front = [modules[i] for i in idx]
            rest = [m for j, m in enumerate(modules) if j not in idx]
            modules = front + rest
            spec = build_spec(root, modules, split=len(idx), rows=rows or 2)
        else:
            spec = build_spec(root, modules, rows=rows or 2)
    else:
        js = json.load(open(argv[0], encoding='utf-8'))
        rows = rows or js.get('rows', 2)
        spec = build_spec(js['root'], js['modules'], js.get('split'), rows)
        modules = js['modules']

    global BH
    BH = fit_box_height(modules)               # 功能框高按最长文案自适应（只加不减）
    print('modules=%d  rows=%d  上排=%d  下排=%d  (上排宽%d / 下排宽%d)  box_h=%d  '
          'latin_upright=%s'
          % (len(modules), spec.get('rows', 2), len(spec['top']), len(spec['bot']),
             row_width(spec['top']), row_width(spec['bot']), BH, CFG['latin_upright']))
    rr, info = draw(spec, out)
    expect = [spec['root']] + [m['title'] for m in modules] + \
             [f for m in modules for f in m['funcs']]
    ok = check(out, rr, expect, info)
    print('SVG ->', os.path.abspath(out), '| self-check', 'OK' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
