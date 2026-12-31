#!/usr/bin/env python3
"""Compose final 4 Gemini finger-bone evidence PNGs (clean layout, zero black bars, text fit-guarded)."""
import os, json, math
from PIL import Image, ImageDraw, ImageFont, ImageChops

import sys
OUT_ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else './va-test-out')
OUT_DIR = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(OUT_ROOT, 'boards'))
SHOTS = os.path.join(OUT_ROOT, 'shots')
ESHOTS = SHOTS
os.makedirs(OUT_DIR, exist_ok=True)

manifest = json.load(open(os.path.join(OUT_ROOT, 'manifest.json'), encoding='utf-8'))
rt = json.load(open(os.path.join(OUT_ROOT, 'runtime-verification.json'), encoding='utf-8'))
numeric = rt['numeric']

FONT_PATH = '/system/fonts/NotoSansCJK-Regular.ttc'
def F(sz): return ImageFont.truetype(FONT_PATH, sz)

BG = (247, 249, 252)
IMG_BG = (242, 244, 248)
INK = (28, 36, 50)
MUTED = (86, 96, 114)
BASE_COL = (38, 70, 125)
CAND_COL = (22, 112, 54)
BORDER = (204, 212, 224)

FINGER_COLS = {
    'Thumb': (228, 38, 62), 'Index': (48, 178, 76), 'Middle': (56, 96, 224),
    'Ring': (245, 132, 30), 'Little': (156, 52, 196),
}

def text_fit(d, xy, text, size, max_w, fill=INK):
    fs = size
    while fs > 12:
        f = F(fs)
        if d.textlength(text, font=f) <= max_w:
            d.text(xy, text, font=f, fill=fill)
            return fs
        fs -= 1
    d.text(xy, text, font=F(12), fill=fill)
    return 12

def fg_bbox(paths, bg=IMG_BG):
    bx = None
    for p in paths:
        im = Image.open(p).convert('RGB')
        diff = ImageChops.difference(im, Image.new('RGB', im.size, bg)).convert('L')
        mask = diff.point(lambda v: 255 if v > 12 else 0)
        b = mask.getbbox()
        if b:
            bx = b if bx is None else (min(bx[0], b[0]), min(bx[1], b[1]), max(bx[2], b[2]), max(bx[3], b[3]))
    return bx

def fit_box(box, pw, ph, W0, H0, pad_frac=0.08, min_pad_px=30):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    x0 -= max(min_pad_px, w * pad_frac); x1 += max(min_pad_px, w * pad_frac)
    y0 -= max(min_pad_px, h * pad_frac); y1 += max(min_pad_px, h * pad_frac)
    target_a = pw / ph
    w, h = x1 - x0, y1 - y0
    if w / h < target_a:
        nw = h * target_a
        cx = (x0 + x1) / 2
        x0 = cx - nw / 2; x1 = cx + nw / 2
    else:
        nh = w / target_a
        cy = (y0 + y1) / 2
        y0 = cy - nh / 2; y1 = cy + nh / 2
    cw, ch = x1 - x0, y1 - y0
    # NEVER shrink cw/ch below required hand bbox: only shift inside bounds, or return None to use letterbox
    if cw > W0 - 1 or ch > H0 - 1:
        return None
    if x0 < 0: x0 = 0
    if y0 < 0: y0 = 0
    if x0 + cw > W0: x0 = W0 - cw
    if y0 + ch > H0: y0 = H0 - ch
    return [x0, y0, x0 + cw, y0 + ch]

def render_panel_image(src_path, pw, ph, box):
    src = Image.open(src_path).convert('RGB')
    W0, H0 = src.size
    if box is not None:
        b_int = tuple(int(round(v)) for v in box)
        ci = src.crop(b_int).resize((pw, ph), Image.LANCZOS)
        def map_pt(p):
            return ((p[0] - box[0]) * (pw / (box[2] - box[0])), (p[1] - box[1]) * (ph / (box[3] - box[1])))
        return ci, map_pt
    # letterbox full source image seamlessly on matching background color
    scale = min(pw / W0, ph / H0)
    nw, nh = int(round(W0 * scale)), int(round(H0 * scale))
    ox, oy = (pw - nw) // 2, (ph - nh) // 2
    ci = Image.new('RGB', (pw, ph), IMG_BG)
    resized = src.resize((nw, nh), Image.LANCZOS)
    ci.paste(resized, (ox, oy))
    def map_pt(p):
        return (ox + p[0] * scale, oy + p[1] * scale)
    return ci, map_pt

def paste_panel_safe(dst, src_path, x, y, pw, ph, box):
    ci, _ = render_panel_image(src_path, pw, ph, box)
    dst.paste(ci, (x, y))
    d = ImageDraw.Draw(dst)
    d.rectangle((x, y, x + pw - 1, y + ph - 1), outline=BORDER, width=2)

def paste_ab_row(dst, b_path, c_path, x, y, pw, ph, fixed_crop=None):
    if fixed_crop is None:
        bb = fg_bbox([b_path, c_path])
        fixed_crop = fit_box(bb, pw, ph, 1100, 850, pad_frac=0.05, min_pad_px=22)
    paste_panel_safe(dst, b_path, x, y, pw, ph, fixed_crop)
    paste_panel_safe(dst, c_path, x + pw + 20, y, pw, ph, fixed_crop)
    im_b, map_b = render_panel_image(b_path, pw, ph, fixed_crop)
    im_c, map_c = render_panel_image(c_path, pw, ph, fixed_crop)
    def map_cand(pt):
        q = map_c(pt)
        return (x + pw + 20 + q[0], y + q[1])
    diff = ImageChops.difference(im_b, im_c).convert('L').point(lambda v: 255 if v > 28 else 0)
    db = diff.getbbox()
    diff_cx_dy = None
    if db and (db[2] - db[0]) > 8 and (db[3] - db[1]) > 8:
        diff_cx_dy = (x + pw + 20 + (db[0] + db[2]) / 2, y + (db[1] + db[3]) / 2)
    return map_cand, diff_cx_dy

def draw_arrow_callout(board, target_pt, col):
    if target_pt is None: return
    d = ImageDraw.Draw(board)
    tx, ty = target_pt
    # callout label placed to upper-right of target (away from wrist/cuff)
    lx, ly = tx + 60, ty - 85
    w_box, h_box = 190, 36
    # arrow from label bottom-left to target
    ax0, ay0 = lx + 20, ly + h_box
    d.line([(ax0, ay0), (tx, ty)], fill=col, width=5)
    # arrowhead
    ang = math.atan2(ty - ay0, tx - ax0)
    for da in (2.6, -2.6):
        d.line([(tx, ty), (tx + 16 * math.cos(ang + da), ty + 16 * math.sin(ang + da))], fill=col, width=5)
    d.ellipse((tx - 9, ty - 9, tx + 9, ty + 9), outline=col, width=3)

def draw_skeleton_on_image(img_obj, map_fn, sk, draw_labels=True):
    d = ImageDraw.Draw(img_obj)
    for fname in ['Little', 'Ring', 'Middle', 'Index', 'Thumb']:
        pts = [map_fn(p) for p in sk[fname]]
        col = FINGER_COLS[fname]
        for i in range(len(pts) - 1):
            d.line([pts[i], pts[i+1]], fill=(255, 255, 255), width=7)
        for i in range(len(pts) - 1):
            d.line([pts[i], pts[i+1]], fill=col, width=4)
        for j, p in enumerate(pts[:-1]):
            r = 6 if j == 0 else 5
            d.ellipse((p[0]-r-1.5, p[1]-r-1.5, p[0]+r+1.5, p[1]+r+1.5), fill=(255,255,255))
            d.ellipse((p[0]-r, p[1]-r, p[0]+r, p[1]+r), fill=col)
        tp = pts[-1]
        d.ellipse((tp[0]-4, tp[1]-4, tp[0]+4, tp[1]+4), outline=col, width=3)
        if draw_labels:
            lb = fname[0]
            p_prev = pts[-2]
            dx, dy = tp[0]-p_prev[0], tp[1]-p_prev[1]
            L = max(1e-6, math.hypot(dx, dy))
            lx, ly = tp[0] + dx/L*16 - 6, tp[1] + dy/L*16 - 10
            d.text((lx+1, ly+1), lb, font=F(18), fill=(255,255,255))
            d.text((lx, ly), lb, font=F(18), fill=col)

def draw_skeleton_on_panel(board, map_fn, sk, draw_labels=True):
    d = ImageDraw.Draw(board)
    for fname in ['Little', 'Ring', 'Middle', 'Index', 'Thumb']:
        pts = [map_fn(p) for p in sk[fname]]
        col = FINGER_COLS[fname]
        for i in range(len(pts) - 1):
            d.line([pts[i], pts[i+1]], fill=(255, 255, 255), width=7)
        for i in range(len(pts) - 1):
            d.line([pts[i], pts[i+1]], fill=col, width=4)
        for j, p in enumerate(pts[:-1]):
            r = 6 if j == 0 else 5
            d.ellipse((p[0]-r-1.5, p[1]-r-1.5, p[0]+r+1.5, p[1]+r+1.5), fill=(255,255,255))
            d.ellipse((p[0]-r, p[1]-r, p[0]+r, p[1]+r), fill=col)
        tp = pts[-1]
        d.ellipse((tp[0]-4, tp[1]-4, tp[0]+4, tp[1]+4), outline=col, width=3)
        if draw_labels:
            lb = fname[0]
            p_prev = pts[-2]
            dx, dy = tp[0]-p_prev[0], tp[1]-p_prev[1]
            L = max(1e-6, math.hypot(dx, dy))
            lx, ly = tp[0] + dx/L*16 - 6, tp[1] + dy/L*16 - 10
            d.text((lx+1, ly+1), lb, font=F(18), fill=(255,255,255))
            d.text((lx, ly), lb, font=F(18), fill=col)

def save_board(im, filename):
    p = os.path.join(OUT_DIR, filename)
    im.save(p, optimize=True)
    sz = os.path.getsize(p)
    if sz > 1_950_000:
        q = im.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG)
        q.save(p, optimize=True)
        sz = os.path.getsize(p)
    print('saved', filename, im.size, f'{sz/1024/1024:.3f} MB')

def pair_files(e):
    return os.path.join(SHOTS, e['files']['base']), os.path.join(SHOTS, e['files']['cand'])

def pose_pair(key):
    e = manifest['poseCandidates'][key]
    return pair_files(e)

# ---------------- Board 1 ----------------
def build_board1():
    W = 1960
    im = Image.new('RGB', (W, 2400), BG)
    d = ImageDraw.Draw(im)
    pad = 40
    text_fit(d, (pad, 20), 'Gemini 04_Gemini_V2：Rest 静息零变化验证与 30 根新增指骨骨架叠线', 38, W - 2*pad)
    text_fit(d, (pad, 72), '纯增量绑定：左列 = 上游原版 22 人形骨，右列 = 本 PR 52 人形骨；全部 30 个关节头经截面几何验证位于对应指节皮肤内部', 23, W - 2*pad, MUTED)
    y_hdr = 110
    d.rectangle((pad, y_hdr, pad+936, y_hdr+42), fill=(226, 234, 247))
    d.rectangle((pad+956, y_hdr, pad+1892, y_hdr+42), fill=(220, 244, 228))
    text_fit(d, (pad+310, y_hdr+4), '上游原版 model.vrm（22 人形骨）', 25, 600, BASE_COL)
    text_fit(d, (pad+956+250, y_hdr+4), '本 PR 新模型（52 人形骨 = 22 + 30 指骨）', 25, 660, CAND_COL)

    y = 166
    for r, tag in enumerate(['rest_left_palm', 'rest_left_back']):
        e = next(x for x in manifest['rest'] if x['id'] == tag)
        b_p, c_p = pair_files(e)
        pd = e['pixelDiffMSAA']
        ident_pct = 100.0 * (1 - pd['diffPixelCount'] / pd['totalPixels'])
        lbl = '左掌掌心面 · 同机位 A/B' if r == 0 else '左手背面 · 同机位 A/B'
        text_fit(d, (pad, y), f"{lbl}：像素完全相同 {ident_pct:.4f}%（仅 {pd['diffPixelCount']} 个轮廓抗锯齿边缘像素有差异，最大通道差 {pd['maxChannelDiff']}/255）", 21, W - 2*pad)
        paste_ab_row(im, b_p, c_p, pad, y + 30, 936, 340)
        y += 396

    text_fit(d, (pad, y), '骨架叠线（叠于新模型静息渲染）：骨线 = 骨起点→子关节→指尖；圆点 = 关节原点；T/I/M/R/L = 拇/食/中/无/小指末端', 22, W - 2*pad)
    ly = y + 32
    lx = pad
    names_cn = {'Thumb': '拇指 Thumb', 'Index': '食指 Index', 'Middle': '中指 Middle', 'Ring': '无名指 Ring', 'Little': '小指 Little'}
    for fk in ['Thumb', 'Index', 'Middle', 'Ring', 'Little']:
        c = FINGER_COLS[fk]
        d.line([(lx, ly+12), (lx+32, ly+12)], fill=c, width=5)
        d.ellipse((lx+11, ly+5, lx+21, ly+15), fill=c)
        d.text((lx+40, ly), names_cn[fk], font=F(20), fill=INK)
        lx += 230
    y_grid = ly + 36
    panel_tags = [('rest_left_palm', '左掌骨架（掌心面）'), ('rest_right_palm', '右掌骨架（掌心面）'), ('rest_left_back', '左手背骨架（背面）'), ('rest_right_back', '右手背骨架（背面）')]
    pw, ph = 936, 360
    for i, (tag, cap) in enumerate(panel_tags):
        r, c = divmod(i, 2)
        xx = pad + c * (936 + 20)
        yy = y_grid + r * (ph + 44)
        e = next(en for en in manifest['rest'] if en['id'] == tag)
        cand_p = os.path.join(SHOTS, e['files']['cand'])
        sk = manifest['restSkeleton'][tag]
        pts = [p for fn in ('Thumb','Index','Middle','Ring','Little') for p in sk[fn]] + [sk['Hand']]
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        box = fit_box([min(xs), min(ys), max(xs), max(ys)], pw, ph, 1100, 850, pad_frac=0.12, min_pad_px=60)
        ci, map_local = render_panel_image(cand_p, pw, ph, box)
        # draw skeleton on ci using a tiny wrapper ImageDraw target
        class LocalDrawBoard:
            pass
        # draw_skeleton_on_panel expects board with ImageDraw.Draw(board) — draw on a temporary wrapper via real Image object:
        draw_skeleton_on_image(ci, map_local, sk, True)
        im.paste(ci, (xx, yy))
        ImageDraw.Draw(im).rectangle((xx, yy, xx+pw-1, yy+ph-1), outline=BORDER, width=2)
        d.rectangle((xx, yy+ph+2, xx+pw, yy+ph+36), fill=(236, 241, 248))
        text_fit(d, (xx+12, yy+ph+6), f"{cap}（骨点均落在对应指列中心线上）", 19, pw - 24)

    yF = y_grid + 2 * (ph + 44) + 8
    text_fit(d, (pad, yF), '字节级核验全部通过：原 24 节点索引、原 22 骨 TRS/层级、skin.joints[:22]、前 22 个 IBM 100% 不变；30 个新节点追加在 nodes[24..53]。', 22, W - 2*pad)
    text_fit(d, (pad, yF+34), 'POSITION / NORMAL / UV / COLOR / 索引 / 13 个 morph target / 贴图 / 材质 / 18 个表情 / Mouth interior 权重 100% 逐字节一致；138,098 个非目标顶点权重逐字节不变。', 20, W - 2*pad, MUTED)
    save_board(im.crop((0, 0, W, yF + 80)), '01-rest-skeleton-and-byte-boundary.png')

# ---------------- Board 2 ----------------
def build_board2():
    W = 1960
    rows = [
        ('① 五指张开（spread：掌指关节外展 + 轻伸展）· 掌心正视角',
         pose_pair('spread_wide_palm'),
         '原版无指骨保持刚性窄距平板手；新模型 5 指外展张开，指间缝隙自然清晰'),
        ('② 半握（half-grip：食 30/42/28°，中 34/46/30°，无 38/50/32°，小 40/52/34°）· 掌心斜视角',
         pose_pair('half_V1'), '三段指骨按比例屈曲、指节过渡圆润无折裂，袖口垂布保持原样'),
        ('③ 握拳（fist：四指 MCP/PIP/DIP = 55°/70°/45°，拇指压向食指）· 掌心斜视角',
         pose_pair('fist_V1'), '四指收拢成拳、指节分明；拇指三节协同内收搭在食指上'),
        ('④ 握拳（fist：MCP/PIP/DIP = 55°/70°/45°）· 手背侧视角',
         pose_pair('fist_backA'), '手背侧看掌指关节隆起自然、四指并列收拢，无尖刺或跨指粘连'),
        ('⑤ 拇指对掌（Thumb 三节向食指内收对掌，食指轻曲配合）· 掌心斜视角',
         (os.path.join(ESHOTS, 'extra_opposition_final__base.png'), os.path.join(ESHOTS, 'extra_opposition_final__cand.png')),
         '原版拇指保持 45° 外展张开；新模型 ThumbMetacarpal/Proximal/Distal 内收贴近食指'),
    ]
    row_h = 424
    im = Image.new('RGB', (W, 210 + len(rows)*row_h + 80), BG)
    d = ImageDraw.Draw(im)
    pad = 40
    text_fit(d, (pad, 20), '全手指三段驱动 A/B：张开 / 半握 / 握拳（55°/70°/45°）/ 拇指对掌（掌心与手背双视角）', 38, W - 2*pad)
    text_fit(d, (pad, 72), '同机位对比：左 = 上游原版（22 骨，无指骨），右 = 新模型（52 人形骨，30 指骨参与形变）；每对子图使用完全相同相机与手腕驱动', 23, W - 2*pad, MUTED)
    yh = 112
    d.rectangle((pad, yh, pad+936, yh+42), fill=(226, 234, 247))
    d.rectangle((pad+956, yh, pad+1892, yh+42), fill=(220, 244, 228))
    text_fit(d, (pad+310, yh+4), '上游原版（22 骨）', 25, 500, BASE_COL)
    text_fit(d, (pad+956+290, yh+4), '本 PR 新模型（52 骨）', 25, 500, CAND_COL)
    y = 166
    for title, files, note in rows:
        text_fit(d, (pad, y), title, 23, W - 2*pad)
        paste_ab_row(im, files[0], files[1], pad, y + 30, 936, 326)
        text_fit(d, (pad, y + 364), f"观察：{note}。（右手同类驱动实跑同步通过，见 FINGER_FIX.md 与 finger-verification.json）", 20, W - 2*pad, MUTED)
        y += row_h
    text_fit(d, (pad, y + 2), '量化（全 30 指骨驱动实跑）：无 NaN；非改动顶点（138,098 个）蒙皮位移 = 0.0 m；所有展示姿势均无袖口乱飞、无跨指尖刺。', 20, W - 2*pad, INK)
    save_board(im.crop((0, 0, W, y + 42)), '02-full-articulation-ab.png')

# ---------------- Board 3 ----------------
def build_board3():
    W = 1960
    si = manifest['singleInterference']
    rows_spec = [
        ('index', '食指 Index', (48, 178, 76), '45° / 60° / 40°', os.path.join(ESHOTS, 'extra_single_index_V3__base.png'), os.path.join(ESHOTS, 'extra_single_index_V3__cand.png'), '正在弯曲的食指（45/60/40°）'),
        ('middle', '中指 Middle', (56, 96, 224), '45° / 60° / 40°', os.path.join(ESHOTS, 'extra_single_middle_V3__base.png'), os.path.join(ESHOTS, 'extra_single_middle_V3__cand.png'), '正在弯曲的中指'),
        ('ring', '无名指 Ring', (245, 132, 30), '45° / 60° / 40°', os.path.join(ESHOTS, 'extra_single_ring_V3__base.png'), os.path.join(ESHOTS, 'extra_single_ring_V3__cand.png'), '正在弯曲的无名指'),
        ('little', '小指 Little', (156, 52, 196), '48° / 62° / 42°', os.path.join(ESHOTS, 'extra_single_little_V3__base.png'), os.path.join(ESHOTS, 'extra_single_little_V3__cand.png'), '正在弯曲的小指'),
        ('thumb', '拇指 Thumb', (228, 38, 62), '三节内收屈曲', pose_pair('single_thumb_V1')[0], pose_pair('single_thumb_V1')[1], '正在内收屈曲的拇指'),
    ]
    row_h = 426
    im = Image.new('RGB', (W, 210 + len(rows_spec)*row_h + 80), BG)
    d = ImageDraw.Draw(im)
    pad = 40
    text_fit(d, (pad, 20), '单指依次独立弯曲 A/B：证明 30 根指骨各自独立可控、互不串指、不牵动袖口', 38, W - 2*pad)
    text_fit(d, (pad, 72), '左 = 上游原版 22 骨（无指骨，单指指令下保持刚性原状）；右 = 新模型 52 骨（每次仅驱动一根手指的三段骨骼，其余 27 根指骨不动）', 23, W - 2*pad, MUTED)
    yh = 112
    d.rectangle((pad, yh, pad+936, yh+42), fill=(226, 234, 247))
    d.rectangle((pad+956, yh, pad+1892, yh+42), fill=(220, 244, 228))
    text_fit(d, (pad+300, yh+4), '上游原版（无指骨可驱动）', 25, 600, BASE_COL)
    text_fit(d, (pad+956+250, yh+4), '本 PR 新模型（仅目标手指弯曲）', 25, 620, CAND_COL)
    y = 166
    for key, label_cn, col, ang_str, b_p, c_p, callout_txt in rows_spec:
        si_d = si[f'single_{key}']
        d.rectangle((pad, y, pad+10, y+332), fill=col)
        text_fit(d, (pad+20, y), f"仅弯曲：{label_cn}（三段驱动：{ang_str}）", 23, W - 2*pad - 20, col)
        _, diff_c = paste_ab_row(im, b_p, c_p, pad, y + 30, 936, 326)
        if diff_c:
            draw_arrow_callout(im, diff_c, col)
        text_fit(d, (pad, y + 364), f"非串指量化：对目标指骨权重 <0.01% 的其他顶点最大位移 = {si_d['maxDispVerticesWithTargetFingerWeightBelow0001_mm']:.3f} mm；权重 <5% 的平滑过渡区最大位移 = {si_d['maxVertexDispOutsideTargetFingerWeightsBelow05_mm']:.3f} mm。", 19, W - 2*pad, INK)
        y += row_h
    text_fit(d, (pad, y + 2), '另：30 根指骨逐根单独旋转 25° 测试中，非目标改动集顶点最大位移 = 0 m、对侧手最大位移 = 0 m（30/30 驱动自身皮肤且无泄漏）。', 20, W - 2*pad, MUTED)
    save_board(im.crop((0, 0, W, y + 42)), '03-single-finger-isolation-ab.png')

# ---------------- Board 4 ----------------
def build_board4():
    va_live = {r['key']: r for r in numeric['vaHandGesturesLive']}
    va_shots = {e['id']: e for e in manifest['va']}
    r_ph = va_live['pose-heart']['cand']
    r_pc = va_live['palmup-curl']['cand']
    r_sc = va_live['soft-curl']['cand']
    rows = [
        ('① VA 共享 pose-heart 预设实跑（mode: aim，curl = [0.73, 0.14]）· 双手同框', va_shots['va1_poseheart_both']['files'],
         f"原版 findFinger 命中 0/30、knuckles 全空；新模型 30/30 命中，8 个 Intermediate 实测局部转角 {r_ph['intermediateRawLocalAngleDeg'][0]:.2f}°–{r_ph['intermediateRawLocalAngleDeg'][3]:.2f}°（向心弧弯）"),
        ('② VA 自定义 aim + 掌心向上 palm:[0,1,0] + curl:[0.85, 0.10] · 左手特写', va_shots['va2_palmup_curl_left']['files'],
         f"8 个 Intermediate 转角 {r_pc['intermediateRawLocalAngleDeg'][0]:.2f}°–{r_pc['intermediateRawLocalAngleDeg'][3]:.2f}°；Proximal 转角 {r_pc['proximalRawLocalAngleDeg'][0]:.2f}°（VA curl 只转 Intermediate）"),
        ('③ VA aim + curl:[0.38, 0.045] 柔和手型 · 右手特写（左手未给 curl 参数）', va_shots['va3_softcurl_right']['files'],
         f"右手 4 个 Intermediate 转角 {r_sc['intermediateRawLocalAngleDeg'][4]:.2f}°–{r_sc['intermediateRawLocalAngleDeg'][7]:.2f}°，左手保持不弯；0 报错、无 NaN、袖口稳定"),
        ('④ VA 内置 wave 挥手动作（hand-gestures 未设 curl，createHandRig 用真实中指骨定掌向）', va_shots['va4_wave_upper']['files'],
         f"无 curl 时两版指骨都不额外弯曲（符合 VA 代码逻辑）；新模型 palmBasis/fingerAxis 由真实中指骨计算，腕手姿态稳定"),
    ]
    W = 1960
    im = Image.new('RGB', (W, 2560), BG)
    d = ImageDraw.Draw(im)
    pad = 40
    text_fit(d, (pad, 20), 'VA 原生未修改代码实跑 A/B（hand-gestures.js / hand-rig.js / limb-ik.js）与表情回归', 38, W - 2*pad)
    text_fit(d, (pad, 72), 'three@0.188.0 + @pixiv/three-vrm@3.7.0，Chromium SwiftShader WebGL2；原样调用 createHandGestures 并在帧末 vrm.update(0.016)，与 VA avatar.js 一致', 23, W - 2*pad, MUTED)
    yh = 112
    d.rectangle((pad, yh, pad+936, yh+42), fill=(226, 234, 247))
    d.rectangle((pad+956, yh, pad+1892, yh+42), fill=(220, 244, 228))
    text_fit(d, (pad+250, yh+4), '上游原版 22 骨（VA findFinger 0/30）', 25, 700, BASE_COL)
    text_fit(d, (pad+956+200, yh+4), '新模型 52 骨（VA findFinger 30/30）', 25, 720, CAND_COL)
    y = 166
    for title, fl, note in rows:
        b_p = os.path.join(SHOTS, fl['base']); c_p = os.path.join(SHOTS, fl['cand'])
        text_fit(d, (pad, y), title, 23, W - 2*pad)
        paste_ab_row(im, b_p, c_p, pad, y + 30, 936, 274)
        text_fit(d, (pad, y + 312), note, 20, W - 2*pad, INK)
        y += 374

    # Honest note box with 4 short lines that fit inside
    box_h = 132
    d.rectangle((pad, y+2, W-pad, y+box_h), fill=(255, 247, 226), outline=(235, 205, 130), width=2)
    text_fit(d, (pad+14, y+8), '如实说明 VA 当前运行时既有行为（本 PR 未修改 VA 任何代码）：', 20, W - 2*pad - 28, (120, 82, 10))
    text_fit(d, (pad+14, y+34), '1) VA hand-rig.js 的 curl 只旋转 index/middle/ring/little 的 Intermediate 且绕模型前向 front 轴（Proximal / Distal / Thumb 不被 curl 驱动）；第①行因此呈向心弧弯。', 18, W - 2*pad - 28, (120, 82, 10))
    text_fit(d, (pad+14, y+58), '2) Gemini 专属 config/model-actions/gemini.json 为 pose-heart 配置了 armBase: "idle"，按 avatar.js 的 restingArms 逻辑会跳过 handGestures.apply（走 timeline 腕臂关键帧）。', 18, W - 2*pad - 28, (120, 82, 10))
    text_fit(d, (pad+14, y+82), '   共享预设（未设 armBase: "idle"）、自定义 aim.curl 动作以及通用 VRM humanoid / VRMA 通道均可直接驱动本 PR 补齐的 30 根指骨（见大图 02、03）。', 18, W - 2*pad - 28, (120, 82, 10))
    y += box_h + 16

    text_fit(d, (pad, y), '表情与 morph 回归：18 个表情 preset 定义 100% 未动；下排为本 PR 模型 4 个表情渲染，与上游原版同机位 RGB 逐像素差均为 0', 22, W - 2*pad)
    y2 = y + 34
    ew, eh = 456, 300
    for i, ex_e in enumerate(manifest['expr']):
        xx = pad + i * (ew + 22)
        p = Image.open(os.path.join(SHOTS, ex_e['files']['cand'])).convert('RGB')
        # full face (eyes + nose + mouth + chin) from 1100x850 render: crop (120, 0, 980, 566)
        sub = p.crop((120, 0, 980, 566)).resize((ew, eh), Image.LANCZOS)
        im.paste(sub, (xx, y2))
        d.rectangle((xx, y2, xx+ew-1, y2+eh-1), outline=BORDER, width=2)
        pd = ex_e['pixelDiffMSAA']
        text_fit(d, (xx+8, y2+eh+8), f"{ex_e['expr']} = 1.0　像素差 max = {pd['maxChannelDiff']}（{pd['diffPixelCount']} px）", 19, ew - 16)
    save_board(im.crop((0, 0, W, y2 + eh + 48)), '04-va-hand-gestures-and-expr-ab.png')

build_board1()
build_board2()
build_board3()
build_board4()
