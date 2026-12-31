import json, struct, io, math, pickle
import numpy as np
from PIL import Image

import sys, os
fn = sys.argv[1] if len(sys.argv) > 1 else "model.vrm"
OUT_DIR = sys.argv[2] if len(sys.argv) > 2 else "."
os.makedirs(OUT_DIR, exist_ok=True)
b = open(fn, "rb").read()
clen = struct.unpack_from("<I", b, 12)[0]
j = json.loads(b[20:20+clen])
bo = 20 + clen
bl = struct.unpack_from("<I", b, bo)[0]
binb = b[bo+8:bo+8+bl]

def acc_arr(ai):
    a = j["accessors"][ai]
    bv = j["bufferViews"][a["bufferView"]]
    off = bv.get("byteOffset",0) + a.get("byteOffset",0)
    stride = bv.get("byteStride")
    ct = a["componentType"]
    n = {"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4,"MAT4":16}[a["type"]]
    dt = {5126:np.float32, 5121:np.uint8, 5123:np.uint16, 5125:np.uint32}[ct]
    isz = np.dtype(dt).itemsize * n
    s = stride or isz
    out = np.zeros((a["count"], n), dtype=dt)
    for i in range(a["count"]):
        out[i] = np.frombuffer(binb, dtype=dt, count=n, offset=off + i*s)
    return out

prim = j["meshes"][1]["primitives"][0]
pos = acc_arr(prim["attributes"]["POSITION"]).astype(np.float64)
nrm = acc_arr(prim["attributes"]["NORMAL"]).astype(np.float64)
uv = acc_arr(prim["attributes"]["TEXCOORD_0"]).astype(np.float64)
idx_tri = acc_arr(prim["indices"]).astype(np.int64).reshape(-1, 3)
J = acc_arr(prim["attributes"]["JOINTS_0"])
W = acc_arr(prim["attributes"]["WEIGHTS_0"]).astype(np.float64)

tex_idx = j["materials"][1]["emissiveTexture"]["index"]
src = j["textures"][tex_idx]["source"]
bv = j["bufferViews"][j["images"][src]["bufferView"]]
o = bv.get("byteOffset", 0)
im_tex = Image.open(io.BytesIO(binb[o:o+bv["byteLength"]])).convert("RGB")
TW, TH = im_tex.size
tex_np = np.asarray(im_tex, dtype=np.float32)

def sample_tex(u, v):
    px = np.clip((np.mod(u, 1.0) * TW).astype(int), 0, TW-1)
    py = np.clip((np.mod(v, 1.0) * TH).astype(int), 0, TH-1)
    return tex_np[py, px]

# General plane cross-section returning closed loops of 3D points (ordered around loop)
def plane_loops(origin, normal, bbox_min, bbox_max):
    # find triangles intersecting plane
    tp = pos[idx_tri]
    tsel = np.all((tp.max(1) >= bbox_min) & (tp.min(1) <= bbox_max), axis=1)
    tids = np.where(tsel)[0]
    d = (pos[idx_tri[tids]] - origin) @ normal
    cross = (d.min(1) < -1e-9) & (d.max(1) > 1e-9)
    tids_c = tids[cross]
    dc = d[cross]
    segs = []
    for k in range(len(tids_c)):
        ti = tids_c[k]
        pts = []
        cols = []
        for a, b_ in [(0,1),(1,2),(2,0)]:
            if (dc[k,a] < 0 and dc[k,b_] > 0) or (dc[k,a] > 0 and dc[k,b_] < 0):
                t = dc[k,a] / (dc[k,a] - dc[k,b_])
                p = pos[idx_tri[ti,a]] + t * (pos[idx_tri[ti,b_]] - pos[idx_tri[ti,a]])
                u = uv[idx_tri[ti,a]] + t * (uv[idx_tri[ti,b_]] - uv[idx_tri[ti,a]])
                c = sample_tex(np.array([u[0]]), np.array([u[1]]))[0]
                pts.append(p)
                cols.append(c)
        if len(pts) == 2:
            cm = 0.5*(cols[0]+cols[1])
            mid = 0.5*(pts[0]+pts[1])
            if not (bbox_min[0] <= mid[0] <= bbox_max[0] and bbox_min[1] <= mid[1] <= bbox_max[1] and bbox_min[2] <= mid[2] <= bbox_max[2]):
                continue
            # skin filter
            is_skin = (cm[0] > 168) and (cm[0]-cm[2] > 13) and (cm[0]-cm[1] > 14)
            if is_skin:
                segs.append((pts[0], pts[1]))
    if not segs: return []
    # Order segments into loops by nearest endpoint (tolerance 0.35mm)
    unused = list(range(len(segs)))
    loops = []
    while unused:
        i0 = unused.pop(0)
        chain = [segs[i0][0], segs[i0][1]]
        extended = True
        while extended:
            extended = False
            end = chain[-1]
            best = None
            bestd = 0.0006
            for ii, idx_u in enumerate(unused):
                a, b_ = segs[idx_u]
                da = np.linalg.norm(a - end)
                db = np.linalg.norm(b_ - end)
                if da < bestd:
                    bestd = da; best = (ii, idx_u, b_, True)
                if db < bestd:
                    bestd = db; best = (ii, idx_u, a, False)
            if best is not None:
                ii, idx_u, npt, _ = best
                unused.pop(ii)
                chain.append(npt)
                extended = True
                if np.linalg.norm(chain[-1] - chain[0]) < 0.0006:
                    break
            # also check front extension not needed if we connect forward only
        if len(chain) >= 5:
            loops.append(np.array(chain[:-1] if np.linalg.norm(chain[-1]-chain[0])<0.0006 else chain))
    return loops

def poly_centroid_and_area(pts2d):
    # shoelace
    x = pts2d[:,0]; y = pts2d[:,1]
    x2 = np.roll(x, -1); y2 = np.roll(y, -1)
    cross = x*y2 - x2*y
    A = 0.5 * cross.sum()
    if abs(A) < 1e-12:
        return pts2d.mean(0), 0.0
    cx = ((x + x2) * cross).sum() / (6*A)
    cy = ((y + y2) * cross).sum() / (6*A)
    return np.array([cx, cy]), abs(A)

# Step 1: For each hand, get X-slice loop table at 0.5mm resolution to identify separated finger loops and directions
out_summary = {}
for sgn, sname in [(1, "Left"), (-1, "Right")]:
    # outward coordinate u = sgn * x
    print(f"\n================ {sname} hand ================")
    x_lo, x_hi = (0.335, 0.443) if sgn > 0 else (-0.443, -0.335)
    bmin = np.array([x_lo, 0.235, -0.045])
    bmax = np.array([x_hi, 0.295, 0.040])
    # Finger seeds from X=0.415 cross-section (all 4 fingers separated at u=0.415)
    # find Z seeds at u=0.415
    ls = []
    for s in np.arange(0.409, 0.441, 0.0005):
        xp = s * sgn
        loops = plane_loops(np.array([xp, 0, 0]), np.array([1.0, 0, 0]), bmin, bmax)
        # compute true centroid & bbox in (y,z)
        items = []
        for lp in loops:
            c2, A = poly_centroid_and_area(lp[:,1:])
            if A < 4e-6: continue  # skip tiny <4 mm^2 fragments
            mn = lp[:,1:].min(0); mx = lp[:,1:].max(0)
            items.append({'s': s, 'yz': np.array([c2[0], c2[1]]), 'A': A, 'zmin': mn[1], 'zmax': mx[1], 'ymin': mn[0], 'ymax': mx[0]})
        # sort by z descending (index has highest z among the 4, little lowest; thumb has higher z still but separated in x earlier)
        # At s >= 0.409, thumb is GONE (thumb tip u~0.399), so all loops with z in [-0.034, 0.016] are the 4 fingers!
        items = [it for it in items if it['zmin'] > -0.036 and it['zmax'] < 0.017]
        items.sort(key=lambda it: -it['yz'][1])  # z high -> low: index, middle, ring, little
        ls.append((s, items))
        if s in (0.4095, 0.412, 0.415, 0.42, 0.425, 0.43):
            print(f"s={s:.4f}: " + ", ".join(f"[z={it['yz'][1]:.4f} y={it['yz'][0]:.4f} A={it['A']*1e6:.1f}mm2 dz={(it['zmax']-it['zmin'])*1000:.1f} dy={(it['ymax']-it['ymin'])*1000:.1f}]" for it in items))

    # Track each finger backwards/forwards by matching nearest z from anchor at s=0.415 (or nearest expected track)
    # Identify tracks starting at s=0.415 (4 items sorted z desc = Index, Middle, Ring, Little)
    anchor = [it for s, items in ls if abs(s - 0.415) < 1e-6 for it in items]
    print("anchor at 0.415 count:", len(anchor))
    if len(anchor) < 4:
        # find nearest s to 0.415 with 4 items
        for s, items in ls:
            if len(items) == 4:
                anchor = items; s_a = s; break
    else:
        s_a = 0.415
    names = ['Index', 'Middle', 'Ring', 'Little']
    tracks = {}
    for fi, fname in enumerate(names):
        tracks[fname] = {}
        if fi < len(anchor):
            tracks[fname][s_a] = anchor[fi]
            # propagate forward and backward by nearest z within 3.5mm
            z_cur = anchor[fi]['yz'][1]
            for s, items in sorted(ls, key=lambda t: t[0]):
                if s <= s_a: continue
                cand = [it for it in items if abs(it['yz'][1] - z_cur) < 0.0035]
                if cand:
                    best = min(cand, key=lambda it: abs(it['yz'][1] - z_cur))
                    tracks[fname][s] = best
                    z_cur = best['yz'][1]
            z_cur = anchor[fi]['yz'][1]
            for s, items in sorted(ls, key=lambda t: -t[0]):
                if s >= s_a: continue
                cand = [it for it in items if abs(it['yz'][1] - z_cur) < 0.0035]
                if cand:
                    best = min(cand, key=lambda it: abs(it['yz'][1] - z_cur))
                    tracks[fname][s] = best
                    z_cur = best['yz'][1]

    # Print fitted centerlines and distal tips for 4 fingers
    hand_res = {}
    for fname in names:
        pts = sorted(tracks[fname].items())
        # use range from s>=0.4095 (fully separated) to max s with good area
        p_sep = [(s, d['yz'][0], d['yz'][1], d['A'], d['zmax']-d['zmin'], d['ymax']-d['ymin']) for s, d in pts if s >= 0.4095]
        # smooth quadratic fit y(u), z(u) over separated part
        arr = np.array(p_sep)
        us = arr[:,0]
        py = np.polyfit(us, arr[:,1], 2)
        pz = np.polyfit(us, arr[:,2], 2)
        # tip u = last u where area >= 25% of max area of that finger distal part
        amax = arr[:,3].max()
        good_u = arr[arr[:,3] >= 0.25*amax, 0]
        u_tip_est = good_u.max() + 0.0015  # add ~1.5mm rounded tip cap
        # Finger axis direction at MCP from derivative of polynomial at u_mcp (~0.393)
        hand_res[fname] = {'py': py.tolist(), 'pz': pz.tolist(), 'u_tip_est': float(u_tip_est), 'tracks': [(float(s), float(d['yz'][0]), float(d['yz'][1]), float(d['A']), float(d['zmax']-d['zmin']), float(d['ymax']-d['ymin'])) for s, d in pts]}
        print(f"{fname}: u_tip_est={u_tip_est:.4f}, separated u range [{min(us):.4f}, {max(us):.4f}], dz width at 0.415={anchor[names.index(fname)]['zmax']-anchor[names.index(fname)]['zmin']:.4f}")
        for u_test in [0.390, 0.395, 0.400, 0.405, 0.410, 0.415, 0.420]:
            yv = np.polyval(py, u_test); zv = np.polyval(pz, u_test)
            dy = np.polyval(np.polyder(py), u_test); dz = np.polyval(np.polyder(pz), u_test)
            dir_u = np.array([sgn, dy, dz]); dir_u /= np.linalg.norm(dir_u)
            print(f"   u={u_test:.3f} -> center=[{sgn*u_test:.4f}, {yv:.4f}, {zv:.4f}] dir={np.round(dir_u,3)}")

    # Thumb: trace perpendicular to thumb direction
    # Approx thumb line from earlier: passes through (sgn*0.355, 0.256, -0.005) and (sgn*0.399, 0.2576, 0.029)
    p_a = np.array([sgn*0.352, 0.2565, -0.006])
    p_b = np.array([sgn*0.399, 0.2575, 0.0295])
    dT = p_b - p_a
    L_T = np.linalg.norm(dT)
    uT = dT / L_T
    # lateral basis vectors perpendicular to uT: e1 along +Z-ish (cross with Y), e2 = uT x e1
    e1 = np.cross(uT, np.array([0,1,0])); e1 /= np.linalg.norm(e1)  # e1 ~ (-0.6, 0, 0.8)
    e2 = np.cross(e1, uT); e2 /= np.linalg.norm(e2)  # e2 ~ along Y
    # Make e2 point toward +Y (back of hand) and e1 point toward -Z (ulnar/lateral)
    if e2[1] < 0: e2 = -e2
    thumb_slices = []
    print(f"Thumb axis uT={np.round(uT,4)} L_line={L_T:.4f}")
    for t in np.arange(-0.010, L_T + 0.012, 0.001):
        o = p_a + t * uT
        bb_min = np.array([sgn*0.33 if sgn>0 else -0.42, 0.235, -0.03])
        bb_max = np.array([sgn*0.42 if sgn>0 else -0.33, 0.285, 0.042])
        if sgn > 0:
            bb_min = np.array([0.33, 0.235, -0.03]); bb_max = np.array([0.42, 0.285, 0.042])
        else:
            bb_min = np.array([-0.42, 0.235, -0.03]); bb_max = np.array([-0.33, 0.285, 0.042])
        loops = plane_loops(o, uT, bb_min, bb_max)
        # pick loop closest to line axis within 8mm (avoid palm/index contamination for t beyond web)
        best = None
        for lp in loops:
            rel = lp - o
            h1 = rel @ e1; h2 = rel @ e2
            pts2 = np.stack([h1, h2], axis=1)
            c2, A = poly_centroid_and_area(pts2)
            r_dist = math.hypot(c2[0], c2[1])
            if A < 5e-6: continue
            if r_dist < 0.007:
                # measure extents
                w1 = h1.max() - h1.min(); w2 = h2.max() - h2.min()
                # prefer loop with centroid close to predicted center (small drift)
                if best is None or r_dist < best['rd']:
                    best = {'t': t, 'c_local': c2, 'A': A, 'w1': w1, 'w2': w2, 'rd': r_dist, 'world': o + c2[0]*e1 + c2[1]*e2}
        if best:
            thumb_slices.append(best)
            if round(t*1000) % 3 == 0:
                print(f"   thumb t={t*1000:.1f}mm: center={np.round(best['world'],4)} local_off=({best['c_local'][0]*1000:.2f},{best['c_local'][1]*1000:.2f})mm A={best['A']*1e6:.1f}mm2 w1={best['w1']*1000:.1f} w2={best['w2']*1000:.1f}mm")
    hand_res['Thumb'] = [{'t': b_['t'], 'world': b_['world'].tolist(), 'A': b_['A'], 'w1': b_['w1'], 'w2': b_['w2']} for b_ in thumb_slices]
    out_summary[sname] = hand_res

with open(os.path.join(OUT_DIR, 'finger-tracks.json'), 'w') as f:
    json.dump(out_summary, f)
