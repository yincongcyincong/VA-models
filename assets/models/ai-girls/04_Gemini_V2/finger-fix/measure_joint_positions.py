import json, struct, io, math
import numpy as np
from PIL import Image, ImageDraw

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
uv = acc_arr(prim["attributes"]["TEXCOORD_0"]).astype(np.float64)
idx_tri = acc_arr(prim["indices"]).astype(np.int64).reshape(-1, 3)

tex_idx = j["materials"][1]["emissiveTexture"]["index"]
src = j["textures"][tex_idx]["source"]
bv = j["bufferViews"][j["images"][src]["bufferView"]]
o = bv.get("byteOffset", 0)
im_tex = Image.open(io.BytesIO(binb[o:o+bv["byteLength"]])).convert("RGB")
TW, TH = im_tex.size
tex_np = np.asarray(im_tex, dtype=np.float32)

# Pre-filter hand triangles once per side for fast slicing
cand_by_side = {}
for sgn, sname in [(1, "Left"), (-1, "Right")]:
    tp = pos[idx_tri]
    x0, x1 = (0.33, 0.45) if sgn > 0 else (-0.45, -0.33)
    m = (tp[:,:,0].min(1) < x1) & (tp[:,:,0].max(1) > x0) & (tp[:,:,1].max(1) > 0.22) & (tp[:,:,1].min(1) < 0.30) & (tp[:,:,2].max(1) > -0.04) & (tp[:,:,2].min(1) < 0.04)
    cand_by_side[sname] = np.where(m)[0]

def plane_skin_segments(sname, origin, normal):
    cand_t = cand_by_side[sname]
    tp = pos[idx_tri[cand_t]]
    dd = (tp - origin) @ normal
    cm = (dd.min(1) < -1e-9) & (dd.max(1) > 1e-9)
    ci = cand_t[cm]
    dci = dd[cm]
    segs = []
    for k in range(len(ci)):
        ti = ci[k]
        pts = []
        cs = []
        for a, b_ in [(0,1),(1,2),(2,0)]:
            if (dci[k,a] < 0 < dci[k,b_]) or (dci[k,b_] < 0 < dci[k,a]):
                t = dci[k,a] / (dci[k,a] - dci[k,b_])
                pts.append(pos[idx_tri[ti,a]] + t*(pos[idx_tri[ti,b_]] - pos[idx_tri[ti,a]]))
                uu = uv[idx_tri[ti,a]] + t*(uv[idx_tri[ti,b_]] - uv[idx_tri[ti,a]])
                px = min(TW-1, max(0, int((uu[0]%1.0)*TW)))
                py = min(TH-1, max(0, int((uu[1]%1.0)*TH)))
                cs.append(tex_np[py, px])
        if len(pts) == 2:
            cmid = 0.5*(cs[0]+cs[1])
            if cmid[0] > 165 and (cmid[0]-cmid[2]) > 12 and (cmid[0]-cmid[1]) > 13:
                segs.append((np.array(pts[0]), np.array(pts[1])))
    return segs

def segs_to_loops_2d(segs, origin, e1, e2, tol=0.0007):
    # project segment endpoints to (h1,h2)
    edges = []
    for a, b_ in segs:
        pa = np.array([(a-origin)@e1, (a-origin)@e2])
        pb = np.array([(b_-origin)@e1, (b_-origin)@e2])
        edges.append((pa, pb))
    unused = list(range(len(edges)))
    loops = []
    while unused:
        i0 = unused.pop(0)
        chain = [edges[i0][0], edges[i0][1]]
        for _ in range(500):
            end = chain[-1]
            best = None; bestd = tol
            for ii, iu in enumerate(unused):
                a, b_ = edges[iu]
                da = np.linalg.norm(a-end); db = np.linalg.norm(b_-end)
                if da < bestd: bestd = da; best = (ii, iu, b_)
                if db < bestd: bestd = db; best = (ii, iu, a)
            if best is None: break
            ii, iu, npt = best
            unused.pop(ii)
            chain.append(npt)
            if np.linalg.norm(chain[-1]-chain[0]) < tol:
                break
        if len(chain) >= 6:
            pts = np.array(chain[:-1])
            loops.append(pts)
    return loops

def point_in_poly(pt, poly):
    # ray casting
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i+1)%n]
        if ((y1 > y) != (y2 > y)) and (x < (x2 - x1)*(y - y1)/(y2 - y1 + 1e-30) + x1):
            inside = not inside
    return inside

def poly_clearance(pt, poly):
    # min distance to polygon edges
    dmin = 1e9
    n = len(poly)
    for i in range(n):
        a = poly[i]; b_ = poly[(i+1)%n]
        ab = b_ - a
        l2 = ab@ab
        t = 0.0 if l2 < 1e-20 else max(0.0, min(1.0, ((pt-a)@ab)/l2))
        q = a + t*ab
        d = np.linalg.norm(pt-q)
        if d < dmin: dmin = d
    return dmin

tracks = json.load(open(os.path.join(OUT_DIR, 'finger-tracks.json')))

design = {}
for sgn, sname in [(1, "Left"), (-1, "Right")]:
    design[sname] = {}
    print(f"\n================ {sname} ================")
    for fname in ['Index', 'Middle', 'Ring', 'Little']:
        tr = tracks[sname][fname]['tracks']
        us = np.array([t[0] for t in tr])
        u_max_loop = us.max()
        sel = [t for t in tr if 0.4105 <= t[0] <= u_max_loop - 0.004]
        uu = np.array([t[0] for t in sel])
        yy = np.array([t[1] for t in sel])
        zz = np.array([t[2] for t in sel])
        ww = np.sqrt(np.array([t[3] for t in sel]))
        py = np.polyfit(uu, yy, 1, w=ww)
        pz = np.polyfit(uu, zz, 1, w=ww)
        D = np.array([sgn, py[0], pz[0]]); D /= np.linalg.norm(D)
        P415 = np.array([sgn*0.415, np.polyval(py, 0.415), np.polyval(pz, 0.415)])
        e_lat = np.cross(D, np.array([0,1.0,0])); e_lat /= np.linalg.norm(e_lat)
        e_dor = np.cross(e_lat, D); e_dor /= np.linalg.norm(e_dor)
        if e_dor[1] < 0: e_dor = -e_dor
        # Measure tip_s by cross-section segments extent along axis: last ds where segments exist within 5mm lateral radius
        valid_ds = []
        for ds in np.arange(-0.005, 0.032, 0.0005):
            o_pt = P415 + ds * D
            segs = plane_skin_segments(sname, o_pt, D)
            ok = False
            for a, b_ in segs:
                mid = 0.5*(a+b_)
                hl = abs((mid - o_pt)@e_lat); hd = abs((mid - o_pt)@e_dor)
                if math.hypot(hl, hd) < 0.0040:
                    ok = True; break
            if ok: valid_ds.append(float(ds))
        tip_s = float(max(valid_ds) + 0.0006)
        # s_mcp choices per finger (gives natural knuckle arch & MCP 7-9mm proximal to web)
        smcp_map = {'Index': -0.0175, 'Middle': -0.0165, 'Ring': -0.0160, 'Little': -0.0135}
        s_mcp = smcp_map[fname]
        P_mcp = P415 + s_mcp * D
        P_tip = P415 + tip_s * D
        L = tip_s - s_mcp
        pip_frac = 0.44 if fname != 'Little' else 0.445
        dip_frac = 0.74 if fname != 'Little' else 0.745
        P_pip = P_mcp + pip_frac * L * D
        P_dip = P_mcp + dip_frac * L * D
        joints = {'Proximal': P_mcp.tolist(), 'Intermediate': P_pip.tolist(), 'Distal': P_dip.tolist()}
        # verify inside skin at each joint head with plane perpendicular to finger segment dir
        clear_info = {}
        for jn_key, Pj, segD in [('Proximal', P_mcp, D), ('Intermediate', P_pip, D), ('Distal', P_dip, (P_tip-P_dip)/np.linalg.norm(P_tip-P_dip))]:
            segs = plane_skin_segments(sname, Pj, segD)
            loops = segs_to_loops_2d(segs, Pj, e_lat, e_dor)
            # find loop containing origin (0,0) or closest
            best_c = -1; best_in = False
            for lp in loops:
                ins = point_in_poly(np.array([0.0, 0.0]), lp)
                cl = poly_clearance(np.array([0.0, 0.0]), lp)
                if ins:
                    best_in = True; best_c = max(best_c, cl)
            clear_info[jn_key] = {'inside': best_in, 'clearance_mm': round(best_c*1000, 2)}
        design[sname][fname] = {
            'joints': joints, 'P_tip': P_tip.tolist(), 'D': D.tolist(), 'e_lat': e_lat.tolist(), 'e_dor': e_dor.tolist(),
            'P415': P415.tolist(), 'tip_s': tip_s, 'L_mcp_tip_mm': round(L*1000, 2), 'segments_mm': [round(pip_frac*L*1000,2), round((dip_frac-pip_frac)*L*1000,2), round((1-dip_frac)*L*1000,2)],
            'clearance': clear_info,
        }
        print(f"{fname}: MCP={np.round(P_mcp,4)} PIP={np.round(P_pip,4)} DIP={np.round(P_dip,4)} TIP={np.round(P_tip,4)}")
        print(f"   L={L*1000:.2f}mm segs={design[sname][fname]['segments_mm']}mm clearance={clear_info}")

    # Thumb
    th_tr = [b_ for b_ in tracks[sname]['Thumb'] if 0.039 <= b_['t'] <= 0.0565]
    P = np.array([b_['world'] for b_ in th_tr])
    w = np.array([b_['A'] for b_ in th_tr])
    meanP = (P * w[:,None]).sum(0) / w.sum()
    cov = ((P - meanP) * w[:,None]).T @ (P - meanP) / w.sum()
    evals, evecs = np.linalg.eigh(cov)
    D_T = evecs[:, -1]
    if D_T[2] < 0: D_T = -D_T
    P_T_ref = P[-1]
    e_latT = np.cross(D_T, np.array([0,1.0,0])); e_latT /= np.linalg.norm(e_latT)
    e_dorT = np.cross(e_latT, D_T); e_dorT /= np.linalg.norm(e_dorT)
    if e_dorT[1] < 0: e_dorT = -e_dorT
    valid_dsT = []
    for ds in np.arange(-0.01, 0.012, 0.0005):
        o_pt = P_T_ref + ds * D_T
        segs = plane_skin_segments(sname, o_pt, D_T)
        ok = False
        for a, b_ in segs:
            mid = 0.5*(a+b_)
            hl = abs((mid - o_pt)@e_latT); hd = abs((mid - o_pt)@e_dorT)
            if math.hypot(hl, hd) < 0.0035:
                ok = True; break
        if ok: valid_dsT.append(float(ds))
    tip_sT = float(max(valid_dsT) + 0.0006)
    # CMC, MCP, IP positions along D_T from P_T_ref
    s_cmc = -0.032
    s_mcp_t = -0.016
    P_cmc = P_T_ref + s_cmc * D_T
    P_mt_mcp = P_T_ref + s_mcp_t * D_T
    P_tipT = P_T_ref + tip_sT * D_T
    L_prox_dist = tip_sT - s_mcp_t  # MCP -> tip
    P_ip = P_mt_mcp + 0.52 * L_prox_dist * D_T
    t_clear = {}
    for key, Pj in [('Metacarpal', P_cmc), ('Proximal', P_mt_mcp), ('Distal', P_ip)]:
        segs = plane_skin_segments(sname, Pj, D_T)
        loops = segs_to_loops_2d(segs, Pj, e_latT, e_dorT)
        best_c = -1; best_in = False
        for lp in loops:
            ins = point_in_poly(np.array([0.0, 0.0]), lp)
            cl = poly_clearance(np.array([0.0, 0.0]), lp)
            if ins:
                best_in = True; best_c = max(best_c, cl)
        t_clear[key] = {'inside': best_in, 'clearance_mm': round(best_c*1000, 2)}
    design[sname]['Thumb'] = {
        'joints': {'Metacarpal': P_cmc.tolist(), 'Proximal': P_mt_mcp.tolist(), 'Distal': P_ip.tolist()},
        'P_tip': P_tipT.tolist(), 'D': D_T.tolist(), 'e_lat': e_latT.tolist(), 'e_dor': e_dorT.tolist(),
        'P_ref': P_T_ref.tolist(), 'tip_s': float(tip_sT),
        'segments_mm': [round((s_mcp_t-s_cmc)*1000,2), round(0.52*L_prox_dist*1000,2), round(0.48*L_prox_dist*1000,2)],
        'clearance': t_clear,
    }
    print(f"Thumb: CMC={np.round(P_cmc,4)} MCP={np.round(P_mt_mcp,4)} IP={np.round(P_ip,4)} TIP={np.round(P_tipT,4)}")
    print(f"   segs={design[sname]['Thumb']['segments_mm']}mm clearance={t_clear}")

json.dump(design, open(os.path.join(OUT_DIR, 'joint-design.json'), 'w'), indent=1)
