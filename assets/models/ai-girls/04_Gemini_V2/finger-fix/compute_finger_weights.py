#!/usr/bin/env python3
"""Compute 30 VRM 1.0 finger bone transforms, IBMs, and smooth surface-geodesic skin weights for Gemini 04_Gemini_V2.

Usage:
  python3 compute_finger_weights.py <base-model.vrm> <out finger-rig-data.json> [joint-design.json]

Dependencies: numpy, Pillow (only for sampling baked albedo texture to separate skin from white/purple cuff cloth).
Reproducing the final model.vrm from upstream requires ONLY:
  node build_finger_model.mjs <base-model.vrm> <finger-rig-data.json> <out.vrm>
"""
import heapq, io, json, math, struct, sys, hashlib
from collections import defaultdict
import numpy as np
from PIL import Image

BASE_PATH = sys.argv[1] if len(sys.argv) > 1 else 'base.vrm'
OUT_JSON = sys.argv[2] if len(sys.argv) > 2 else 'finger-rig-data.json'
# Measured joint positions embedded for standalone reproducibility (see design_joints.py for automatic measurement)
JOINT_DESIGN = json.loads(r'''{"Left":{"Index":{"joints":{"Proximal":[0.3985343477440397,0.274756528233232,0.0019014925209473992],"Intermediate":[0.41410050493961725,0.27816221048150697,0.006351213252224083],"Distal":[0.4247137939366019,0.2804842665598763,0.009385113750821822]},"P_tip":[0.43391197773398865,0.2824967151611297,0.012014494182939862],"D":[0.9408944146263033,0.20585603531642832,0.2689628101593742],"e_lat":[-0.2748494569043186,0.0,0.961487272947178],"e_dor":[-0.19792795801611063,0.978582287150039,-0.056579419507196554],"P415":[0.415,0.27835900885126946,0.006608341698736447],"tip_s":0.02009999999999998,"L_mcp_tip_mm":37.6,"segments_mm":[16.54,11.28,9.78],"clearance":{"Proximal":{"inside":true,"clearance_mm":4.43},"Intermediate":{"inside":true,"clearance_mm":3.41},"Distal":{"inside":true,"clearance_mm":2.57}}},"Middle":{"joints":{"Proximal":[0.39873227886398266,0.27186542441647854,-0.009779453524328494],"Intermediate":[0.4169955071260181,0.2736486596220053,-0.007247035381414468],"Distal":[0.4294477082137695,0.2748645018075917,-0.0055203866476094526]},"P_tip":[0.4402396158231541,0.27591823170176655,-0.004023957744978436],"D":[0.9859224930919583,0.09626620630137885,0.13671011352375442],"e_lat":[-0.1373480093707017,0.0,0.9905228540129226],"e_dor":[-0.09535387741063858,0.9953556236463129,-0.013221971805163688],"P415":[0.415,0.2734538168204513,-0.007523736651186545],"tip_s":0.025599999999999973,"L_mcp_tip_mm":42.1,"segments_mm":[18.52,12.63,10.95],"clearance":{"Proximal":{"inside":true,"clearance_mm":5.1},"Intermediate":{"inside":true,"clearance_mm":3.64},"Distal":{"inside":true,"clearance_mm":3.21}}},"Ring":{"joints":{"Proximal":[0.39900052857936663,0.2644748202421228,-0.019230339948044115],"Intermediate":[0.4164239529564363,0.26433344361193506,-0.019221876794345293],"Distal":[0.42830356048625656,0.2642370504549888,-0.01921610646227791]},"P_tip":[0.4385992203454341,0.2641535097189688,-0.019211105507819515],"D":[0.9999669637895826,-0.008113902099849796,0.0004857181874898408],"e_lat":[-0.0004857341770067022,0.0,0.9999998820311476],"e_dor":[0.00811390114266208,0.9999670817545516,3.941199558783494e-06],"P415":[0.415,0.2643449978085252,-0.019222568457044276],"tip_s":0.023599999999999975,"L_mcp_tip_mm":39.6,"segments_mm":[17.42,11.88,10.3],"clearance":{"Proximal":{"inside":true,"clearance_mm":5.24},"Intermediate":{"inside":true,"clearance_mm":4.0},"Distal":{"inside":true,"clearance_mm":3.1}}},"Little":{"joints":{"Proximal":[0.40193950016371555,0.2563519512619428,-0.02705950229102786],"Intermediate":[0.4116690888195313,0.2544212488388217,-0.028718038314747524],"Distal":[0.418228362070643,0.253119651699639,-0.02983615248804168]},"P_tip":[0.423803744334088,0.25201329413133366,-0.030786549535341712],"D":[0.9674444323173661,-0.19197597923049436,-0.16491359488114404],"e_lat":[0.16803918681787933,-0.0,0.9857803161422862],"e_dor":[0.18924614149756175,0.9813996247189485,-0.03225948743845837],"P415":[0.415,0.25376027554233116,-0.029285835821923303],"tip_s":0.009099999999999987,"L_mcp_tip_mm":22.6,"segments_mm":[10.06,6.78,5.76],"clearance":{"Proximal":{"inside":true,"clearance_mm":3.71},"Intermediate":{"inside":true,"clearance_mm":2.66},"Distal":{"inside":true,"clearance_mm":1.8}}},"Thumb":{"joints":{"Metacarpal":[0.37220746321516435,0.25890191595343526,0.007179713658178689],"Proximal":[0.38435690198358247,0.25831091299970776,0.017574031967771922],"Distal":[0.39229352285905156,0.2579248403201853,0.024364120403513705]},"P_tip":[0.3996196344364077,0.2575684655390877,0.030631894344198423],"D":[0.7593399230261301,-0.036937684607966204,0.649644894349577],"e_lat":[-0.6500885337000086,0.0,0.7598584725801067],"e_dor":[0.02806741260685492,0.9993175708731447,0.02401276522506613],"P_ref":[0.39650634075200053,0.2577199100459803,0.02796835027736515],"tip_s":0.004100000000000012,"segments_mm":[16.0,10.45,9.65],"clearance":{"Metacarpal":{"inside":true,"clearance_mm":4.94},"Proximal":{"inside":true,"clearance_mm":3.43},"Distal":{"inside":true,"clearance_mm":2.4}}}},"Right":{"Index":{"joints":{"Proximal":[-0.398851786251717,0.2747357595882015,-8.41235950339251e-05],"Intermediate":[-0.41371183392042266,0.2782275064436598,0.005046714853133489],"Distal":[-0.42384368460363103,0.28060824293601777,0.008545013795065818]},"P_tip":[-0.43262462186241163,0.2826715478960613,0.011576872878073834],"D":[-0.9227550713304548,0.216824817154639,0.3186064610138734],"e_lat":[-0.3263706457357631,0.0,-0.9452418746553821],"e_dor":[0.20495189663906144,0.976210529888844,-0.07076525558629829],"P415":[-0.415,0.2785301938884077,0.00549148947270886],"tip_s":0.019099999999999978,"L_mcp_tip_mm":36.6,"segments_mm":[16.1,10.98,9.52],"clearance":{"Proximal":{"inside":true,"clearance_mm":4.94},"Intermediate":{"inside":true,"clearance_mm":3.59},"Distal":{"inside":true,"clearance_mm":2.8}}},"Middle":{"joints":{"Proximal":[-0.39878544277625455,0.2718092211967831,-0.01050496052789476],"Intermediate":[-0.41634040339716294,0.27386657620910043,-0.007913986975029316],"Distal":[-0.42830969472960045,0.27526931826295314,-0.006147414098075605]},"P_tip":[-0.4386830805510463,0.2764850280429589,-0.004616384271382388],"D":[-0.9827004378027541,0.11516765630974876,0.14503882405202895],"e_lat":[-0.14601036709649898,0.0,-0.9892830599481353],"e_dor":[0.1139334114411634,0.9933460680649617,-0.01681567177542984],"P415":[-0.415,0.2737094875258939,-0.008111819931036282],"tip_s":0.024099999999999976,"L_mcp_tip_mm":40.6,"segments_mm":[17.86,12.18,10.56],"clearance":{"Proximal":{"inside":true,"clearance_mm":3.67},"Intermediate":{"inside":true,"clearance_mm":4.13},"Distal":{"inside":true,"clearance_mm":3.07}}},"Ring":{"joints":{"Proximal":[-0.39900318807434887,0.2643253629747362,-0.020048967918960877],"Intermediate":[-0.4159838039334275,0.2645197557922185,-0.019771204568393184],"Distal":[-0.42756149656461745,0.26465229634959275,-0.01958182046573339]},"P_tip":[-0.4375954968449821,0.2647671648326504,-0.01941768757676157],"D":[-0.9998007453531931,0.011445643987415524,0.01635441301034473],"e_lat":[-0.016355484352280122,0.0,-0.9998662401199484],"e_dor":[0.011444113019448657,0.9999344964715006,-0.0001871990511379437],"P415":[-0.415,0.2645084932785348,-0.01978729731079536],"tip_s":0.022599999999999974,"L_mcp_tip_mm":38.6,"segments_mm":[16.98,11.58,10.04],"clearance":{"Proximal":{"inside":true,"clearance_mm":5.67},"Intermediate":{"inside":true,"clearance_mm":4.03},"Distal":{"inside":true,"clearance_mm":2.84}}},"Little":{"joints":{"Proximal":[-0.40191201103183755,0.256589144676086,-0.027914780893826478],"Intermediate":[-0.412956334759638,0.25438678934374565,-0.029632397959896487],"Distal":[-0.420401946261526,0.25290205541183075,-0.030790342049381882]},"P_tip":[-0.42673071603813073,0.2516400315697031,-0.03177459452544447],"D":[-0.9694806643083295,-0.19332473071808245,-0.15077396998507792],"e_lat":[0.15367303846141364,0.0,-0.9881217522400956],"e_dor":[-0.19102837166849626,0.9811348268677353,-0.02970879877918232],"P415":[-0.415,0.2539792608113919,-0.02995022948862503],"tip_s":0.012099999999999986,"L_mcp_tip_mm":25.6,"segments_mm":[11.39,7.68,6.53],"clearance":{"Proximal":{"inside":true,"clearance_mm":3.78},"Intermediate":{"inside":true,"clearance_mm":2.9},"Distal":{"inside":true,"clearance_mm":2.12}}},"Thumb":{"joints":{"Metacarpal":[-0.37309393780195266,0.25959985685861303,0.006197511806307631],"Proximal":[-0.384835564363006,0.25875282220957685,0.01703341223055019],"Distal":[-0.3926965833456312,0.25818573251204713,0.02428804756458059]},"P_tip":[-0.3999529085603621,0.25766226509894274,0.030984634026762495],"D":[-0.7338516600658305,-0.05293966556476226,0.67724377651516],"e_lat":[-0.6781948004707116,0.0,-0.7348821760081623],"e_dor":[-0.03890441662737688,0.9985977127001099,0.03590340592468015],"P_ref":[-0.39657719092405924,0.25790578756054067,0.02786931265479275],"tip_s":0.004600000000000012,"segments_mm":[16.0,10.71,9.89],"clearance":{"Metacarpal":{"inside":true,"clearance_mm":5.05},"Proximal":{"inside":true,"clearance_mm":3.96},"Distal":{"inside":true,"clearance_mm":2.97}}}}}''')

# Weight field hyperparameters (meters)
R_IN_POLY = 0.0054        # per-finger radial envelope plateau radius (5.2 mm)
R_OUT_POLY = 0.0092       # per-finger radial envelope outer zero radius (9.0 mm, smooth 3.8 mm taper)
JOINT_W_FRAC = 0.21       # half-width of phalanx joint blend band as fraction of adjacent segment length
B0_FOUR, B1_FOUR = -0.0035, 0.0095  # finger share axial ramp around MCP along s_al
B0_THUMB, B1_THUMB = -0.0050, 0.0120 # ThumbMetacarpal axial ramp around CMC
SMOOTH_ITERS = 14         # Jacobi Laplacian smoothing iterations on welded hand skin graph
SMOOTH_LAMBDA = 0.5      # relaxation factor
BOUNDARY_D_MIN = 0.016    # vertices >14mm from all finger polylines held fixed at upstream weights (Dirichlet boundary)
WRITE_L1_MIN = 0.004      # write a vertex only if L1 weight change from upstream exceeds 0.004 (smooth write boundary)

def ss(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)

def load_glb(fn):
    b = open(fn, 'rb').read()
    clen = struct.unpack_from('<I', b, 12)[0]
    j = json.loads(b[20:20+clen])
    bo = 20 + clen
    bl = struct.unpack_from('<I', b, bo)[0]
    return b, j, b[bo+8:bo+8+bl]

raw, j, binb = load_glb(BASE_PATH)
base_sha = hashlib.sha256(raw).hexdigest()

def acc_arr(ai):
    a = j['accessors'][ai]
    bv = j['bufferViews'][a['bufferView']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = bv.get('byteStride')
    ct = a['componentType']
    n = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
    dt = {5126:np.float32, 5121:np.uint8, 5123:np.uint16, 5125:np.uint32}[ct]
    isz = np.dtype(dt).itemsize * n
    s = stride or isz
    out = np.zeros((a['count'], n), dtype=dt)
    for i in range(a['count']):
        out[i] = np.frombuffer(binb, dtype=dt, count=n, offset=off + i*s)
    return out

prim = j['meshes'][1]['primitives'][0]
pos = acc_arr(prim['attributes']['POSITION']).astype(np.float64)
uv = acc_arr(prim['attributes']['TEXCOORD_0']).astype(np.float64)
idx_tri = acc_arr(prim['indices']).astype(np.int64).reshape(-1, 3)
J_up = acc_arr(prim['attributes']['JOINTS_0']).astype(np.int64)
W_up = acc_arr(prim['attributes']['WEIGHTS_0']).astype(np.float64)
N_VERT = len(pos)

tex_idx = j['materials'][1]['emissiveTexture']['index']
src = j['textures'][tex_idx]['source']
bv = j['bufferViews'][j['images'][src]['bufferView']]
o0 = bv.get('byteOffset', 0)
im_tex = Image.open(io.BytesIO(binb[o0:o0+bv['byteLength']])).convert('RGB')
TW, TH = im_tex.size
tex_np = np.asarray(im_tex, dtype=np.float32)
uu = np.mod(uv[:,0], 1.0) * (TW - 1)
vv = np.mod(uv[:,1], 1.0) * (TH - 1)
def bil(u_arr, v_arr):
    x0 = np.floor(u_arr).astype(int) % TW
    y0 = np.floor(v_arr).astype(int) % TH
    x1 = (x0 + 1) % TW
    y1 = (y0 + 1) % TH
    fx = (u_arr - np.floor(u_arr))[:,None]
    fy = (v_arr - np.floor(v_arr))[:,None]
    return (tex_np[y0, x0]*(1-fx)*(1-fy) + tex_np[y0, x1]*fx*(1-fy) + tex_np[y1, x0]*(1-fx)*fy + tex_np[y1, x1]*fx*fy)
col_v = sum(bil(uu+du, vv+dv) for du in (-1.0,0.0,1.0) for dv in (-1.0,0.0,1.0)) / 9.0
R_c, G_c, B_c = col_v[:,0], col_v[:,1], col_v[:,2]
# Pink skin: R dominates G and B (even dark shaded palm creases keep R > B and R > G; white frill has B>=R, dark sleeve R low)
is_skin_base = (R_c > 135) & ((R_c - B_c) > 12) & ((R_c - G_c) > 8)

joints_names = [j['nodes'][ni]['name'] for ni in j['skins'][0]['joints']]
joint_slot_up = {nm: i for i, nm in enumerate(joints_names)}

# Upstream weight dicts (sparse) for all vertices
up_dicts = []
for i in range(N_VERT):
    d = {}
    for k in range(4):
        w = float(W_up[i, k])
        if w > 0:
            nm = joints_names[J_up[i, k]]
            d[nm] = d.get(nm, 0.0) + w
    up_dicts.append(d)

# ---- Linear algebra helpers for bone transforms ----
def quat_to_mat(q):
    x, y, z, w = q
    return np.array([
        [1-2*(y*y+z*z), 2*(x*y-z*w),   2*(x*z+y*w)],
        [2*(x*y+z*w),   1-2*(x*x+z*z), 2*(y*z-x*w)],
        [2*(x*z-y*w),   2*(y*z+x*w),   1-2*(x*x+y*y)],
    ], dtype=np.float64)

def mat_to_quat(M):
    tr = M[0,0] + M[1,1] + M[2,2]
    if tr > 0:
        S = math.sqrt(tr + 1.0) * 2.0
        w = 0.25 * S; x = (M[2,1] - M[1,2]) / S; y = (M[0,2] - M[2,0]) / S; z = (M[1,0] - M[0,1]) / S
    elif (M[0,0] > M[1,1]) and (M[0,0] > M[2,2]):
        S = math.sqrt(1.0 + M[0,0] - M[1,1] - M[2,2]) * 2.0
        w = (M[2,1] - M[1,2]) / S; x = 0.25 * S; y = (M[0,1] + M[1,0]) / S; z = (M[0,2] + M[2,0]) / S
    elif M[1,1] > M[2,2]:
        S = math.sqrt(1.0 + M[1,1] - M[0,0] - M[2,2]) * 2.0
        w = (M[0,2] - M[2,0]) / S; x = (M[0,1] + M[1,0]) / S; y = 0.25 * S; z = (M[1,2] + M[2,1]) / S
    else:
        S = math.sqrt(1.0 + M[2,2] - M[0,0] - M[1,1]) * 2.0
        w = (M[1,0] - M[0,1]) / S; x = (M[0,2] + M[2,0]) / S; y = (M[1,2] + M[2,1]) / S; z = 0.25 * S
    q = np.array([x, y, z, w], dtype=np.float64)
    q /= np.linalg.norm(q)
    if q[3] < 0: q = -q
    return q

def local_mat_node(n):
    M = np.eye(4, dtype=np.float64)
    M[:3,:3] = quat_to_mat(n.get('rotation', [0,0,0,1])) @ np.diag(n.get('scale', [1,1,1]))
    M[:3,3] = n.get('translation', [0,0,0])
    return M

parent_orig = {}
for i, n in enumerate(j['nodes']):
    for c in n.get('children', []):
        parent_orig[c] = i
orig_world_m = {}
def get_orig_world_m(i):
    if i not in orig_world_m:
        M = local_mat_node(j['nodes'][i])
        if i in parent_orig:
            M = get_orig_world_m(parent_orig[i]) @ M
        orig_world_m[i] = M
    return orig_world_m[i]

FINGER_ORDER = [
    ('Thumb', ['Metacarpal', 'Proximal', 'Distal']),
    ('Index', ['Proximal', 'Intermediate', 'Distal']),
    ('Middle', ['Proximal', 'Intermediate', 'Distal']),
    ('Ring', ['Proximal', 'Intermediate', 'Distal']),
    ('Little', ['Proximal', 'Intermediate', 'Distal']),
]

def build_side_bones(sd):
    S = sd.capitalize()
    hand_node_name = f'mixamorig:{S}Hand'
    info = JOINT_DESIGN[S]
    hand_world_m = get_orig_world_m(j['extensions']['VRMC_vrm']['humanoid']['humanBones']['leftHand' if sd=='left' else 'rightHand']['node'])
    bones_out = []
    world_m_by_hb = {}
    for fname, segs in FINGER_ORDER:
        finfo = info[fname]
        jpos = dict(finfo['joints'])
        jpos['Tip'] = finfo['P_tip']
        pts = [np.array(jpos[sg], dtype=np.float64) for sg in segs] + [np.array(jpos['Tip'], dtype=np.float64)]
        for bi, sg in enumerate(segs):
            hb_name = sd + fname + sg
            node_name = f'mixamorig:{S}{fname}{sg}'
            P_head = pts[bi]
            P_tail = pts[bi+1]
            d = P_tail - P_head
            L = float(np.linalg.norm(d))
            y_axis = d / L
            p_raw = np.array([0.10, -0.85, -0.45], dtype=np.float64) if fname == 'Thumb' else np.array([0.0, -1.0, 0.0], dtype=np.float64)
            z_axis = p_raw - np.dot(p_raw, y_axis) * y_axis
            z_axis /= np.linalg.norm(z_axis)
            x_axis = np.cross(y_axis, z_axis)
            x_axis /= np.linalg.norm(x_axis)
            R_w = np.column_stack([x_axis, y_axis, z_axis])
            if bi == 0:
                parent_node_name = hand_node_name
                M_parent = hand_world_m
            else:
                parent_node_name = f'mixamorig:{S}{fname}{segs[bi-1]}'
                M_parent = world_m_by_hb[sd + fname + segs[bi-1]]
            M_local = np.linalg.inv(M_parent) @ np.block([[R_w, P_head.reshape(3,1)], [np.zeros((1,3)), np.ones((1,1))]])
            q_l = [round(float(np.float32(v)), 12) for v in mat_to_quat(M_local[:3,:3])]
            t_l = [round(float(np.float32(v)), 12) for v in M_local[:3,3]]
            child_hb = (sd + fname + segs[bi+1]) if bi < 2 else None
            bones_out.append({
                'nodeName': node_name, 'humanBone': hb_name, 'parentNodeName': parent_node_name,
                '_parent_hb': sd + 'Hand' if bi == 0 else sd + fname + segs[bi-1],
                '_child_hb': child_hb,
                'translation': t_l, 'rotation': q_l, 'childNodeNames': [],
                '_seg_a': P_head.tolist(), '_seg_b': P_tail.tolist(),
            })
            Mw = np.eye(4)
            Mw[:3,:3] = quat_to_mat(q_l)
            Mw[:3,3] = t_l
            world_m_by_hb[hb_name] = M_parent @ Mw
    by_hb = {b_['humanBone']: b_ for b_ in bones_out}
    for b_ in bones_out:
        b_['childNodeNames'] = [by_hb[b_['_child_hb']]['nodeName']] if b_['_child_hb'] else []
    return bones_out

left_bones = build_side_bones('left')
right_bones = build_side_bones('right')
all_new_bones = left_bones + right_bones

# Compute exact IBMs from the exact float64-rounded TRS chain stored in JSON
orig_nodes_m = {i: get_orig_world_m(i) for i in range(len(j['nodes']))}
node_name_to_orig_idx = {n['name']: i for i, n in enumerate(j['nodes'])}
chain_m = {}
for b_ in all_new_bones:
    pn = b_['parentNodeName']
    M_p = orig_nodes_m[node_name_to_orig_idx[pn]] if pn in node_name_to_orig_idx else chain_m[pn]
    Ml = np.eye(4, dtype=np.float64)
    Ml[:3,:3] = quat_to_mat(b_['rotation'])
    Ml[:3,3] = b_['translation']
    Mw = M_p @ Ml
    chain_m[b_['nodeName']] = Mw
    b_['ibm'] = [float(np.float32(v)) for v in np.linalg.inv(Mw).T.reshape(-1)]

# ---- Build clean hand-skin surface graph and compute geodesic + Laplacian weights ----
def seg_dist_np_scalar(p, A, B):
    AB = B - A
    ab2 = float(AB @ AB)
    if ab2 < 1e-16:
        return float(np.linalg.norm(p - A)), 0.0, 0.0
    t = max(0.0, min(1.0, float(((p - A) @ AB) / ab2)))
    q = A + t * AB
    L = math.sqrt(ab2)
    return float(np.linalg.norm(p - q)), t * L, t

# ---- Weld coincident vertices (UV/normal seam splits) for topology & smoothing graph ----
# Tripo mesh splits vertices along UV islands (multiple indices at identical 3D position); weld at 0.02 mm tolerance.
rep_of = [-1] * N_VERT
reps_pos = []  # representative positions (average)
rep_members = []
grid = {}
CELL = 0.00006  # 0.06 mm grid cell
for i in range(N_VERT):
    px, py, pz = float(pos[i,0]), float(pos[i,1]), float(pos[i,2])
    cx, cy, cz = int(math.floor(px/CELL)), int(math.floor(py/CELL)), int(math.floor(pz/CELL))
    found = -1
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            for dz in (-1,0,1):
                lst = grid.get((cx+dx, cy+dy, cz+dz))
                if not lst: continue
                for rid in lst:
                    rp = reps_pos[rid]
                    if abs(px-rp[0]) < 0.00002 and abs(py-rp[1]) < 0.00002 and abs(pz-rp[2]) < 0.00002:
                        found = rid; break
                if found >= 0: break
            if found >= 0: break
        if found >= 0: break
    if found < 0:
        found = len(reps_pos)
        reps_pos.append((px, py, pz))
        rep_members.append([])
        grid.setdefault((cx,cy,cz), []).append(found)
    rep_of[i] = found
    rep_members[found].append(i)

reps_arr = np.array(reps_pos, dtype=np.float64)
NR = len(reps_arr)
rep_edge_set = set()
for a, b_, c in idx_tri:
    ra, rb, rc = rep_of[int(a)], rep_of[int(b_)], rep_of[int(c)]
    if ra != rb: rep_edge_set.add((min(ra,rb), max(ra,rb)))
    if rb != rc: rep_edge_set.add((min(rb,rc), max(rb,rc)))
    if rc != ra: rep_edge_set.add((min(rc,ra), max(rc,ra)))
adj_full = defaultdict(list)
for a, b_ in rep_edge_set:
    w = float(np.linalg.norm(reps_arr[a] - reps_arr[b_]))
    adj_full[a].append((b_, w))
    adj_full[b_].append((a, w))
print("welded nodes:", NR, "welded edges:", len(rep_edge_set))

# Representative-level upstream weights and skin color: average over coincident member vertices
rep_up_d = []
rep_col = np.zeros((NR, 3), dtype=np.float64)
for rid in range(NR):
    mem = rep_members[rid]
    d = {}
    for m in mem:
        for k, v in up_dicts[m].items():
            d[k] = d.get(k, 0.0) + v / len(mem)
    rep_up_d.append(d)
    rep_col[rid] = np.mean(col_v[mem], axis=0)
rep_R, rep_G, rep_B = rep_col[:,0], rep_col[:,1], rep_col[:,2]
rep_is_skin = (rep_R > 135) & ((rep_R - rep_B) > 12) & ((rep_R - rep_G) > 8)

def seg_dist_np_scalar(p, A, B):
    AB = B - A
    ab2 = float(AB @ AB)
    if ab2 < 1e-16:
        return float(np.linalg.norm(p - A)), 0.0, 0.0
    t = max(0.0, min(1.0, float(((p - A) @ AB) / ab2)))
    q = A + t * AB
    L = math.sqrt(ab2)
    return float(np.linalg.norm(p - q)), t * L, t

def dijkstra(adj, sources, allowed_set):
    dist = {}
    pq = []
    for s, d0 in sources:
        dist[s] = d0
        heapq.heappush(pq, (d0, s))
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist.get(u, 1e18) + 1e-12:
            continue
        for v, w in adj[u]:
            if v not in allowed_set:
                continue
            nd = d + w
            if nd < dist.get(v, 1e18) - 1e-12:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))
    return dist

out_vertices = []
side_summaries = {}
protected_non_skin_indices = set()

for sd, sgn in [('left', 1), ('right', -1)]:
    S = 'Left' if sd == 'left' else 'Right'
    sd_bones = left_bones if sd == 'left' else right_bones
    hand_joint_name = f'mixamorig:{S}Hand'

    cand = set()
    up_eligible = {}
    for rid in range(NR):
        x, y, z = reps_arr[rid]
        if x*sgn < 0.330 or x*sgn > 0.448 or y < 0.235 or y > 0.302 or abs(z) > 0.060:
            continue
        ud = rep_up_d[rid]
        w_h = ud.get(hand_joint_name, 0.0)
        w_fa = ud.get(f'mixamorig:{S}ForeArm', 0.0)
        w_other = sum(v for k, v in ud.items() if k not in (hand_joint_name, f'mixamorig:{S}ForeArm'))
        in_cand = (w_other < 0.02 and w_h + w_fa > 0.98 and w_h > 0.05)
        if in_cand:
            cand.add(rid)
            up_eligible[rid] = (w_h, w_fa)
        if (not in_cand) or (not rep_is_skin[rid]):
            for m in rep_members[rid]:
                protected_non_skin_indices.add(int(m))

    skin_set = {r for r in cand if rep_is_skin[r]}
    cand_adj = {u: [(v, w) for (v, w) in adj_full[u] if v in cand] for u in cand}

    def largest_cc(nodes, adj):
        nodes = set(nodes)
        best = set()
        while nodes:
            seed = next(iter(nodes))
            comp = {seed}
            stack = [seed]
            nodes.remove(seed)
            while stack:
                cur = stack.pop()
                for nb, _ in adj.get(cur, []):
                    if nb in nodes:
                        nodes.remove(nb)
                        comp.add(nb)
                        stack.append(nb)
            if len(comp) > len(best):
                best = comp
        return best

    skin_main = largest_cc(skin_set, cand_adj)
    for _ in range(3):
        to_add = []
        for u in cand - skin_main:
            nbs = [v for v, _ in cand_adj[u]]
            if len(nbs) >= 4:
                nsk = sum(1 for v in nbs if v in skin_main)
                if nsk / len(nbs) > 0.72:
                    to_add.append(u)
        skin_main |= set(to_add)
    H_set = largest_cc(skin_main, cand_adj)
    adjH = {u: [(v, w) for (v, w) in cand_adj[u] if v in H_set] for u in H_set}

    # Finger polylines & tip seeds on welded graph
    polylines = {}
    seed_tip = {}
    for fname, segs in FINGER_ORDER:
        b3 = [b_ for b_ in sd_bones if b_['humanBone'].startswith(sd + fname)]
        pts = [np.array(b_['_seg_a']) for b_ in b3] + [np.array(b3[2]['_seg_b'])]
        lens = [float(np.linalg.norm(pts[k+1] - pts[k])) for k in range(3)]
        s0, s1, s2, s3 = 0.0, lens[0], lens[0]+lens[1], sum(lens)
        polylines[fname] = (pts, (s0, s1, s2, s3), b3)
        tipP = np.array(JOINT_DESIGN[S][fname]['P_tip'])
        seed_tip[fname] = sorted(H_set, key=lambda r: float(np.linalg.norm(reps_arr[r] - tipP)))[:8]

    # Per-finger smooth envelope A_f (no geodesic equalization at knuckles, no argmin switching)
    W_init = {}
    d_min_map = {}
    f_names = [f for f, _ in FINGER_ORDER]
    for r in H_set:
        p = reps_arr[r]
        A_list = []
        U_list = []
        fnode_list = []
        d_min = 1e9
        for fi, fname in enumerate(f_names):
            b3 = [b_ for b_ in sd_bones if b_['humanBone'].startswith(sd + fname)]
            pts = [np.array(b_['_seg_a']) for b_ in b3] + [np.array(b3[2]['_seg_b'])]
            lens = [float(np.linalg.norm(pts[k+1] - pts[k])) for k in range(3)]
            base_s = [0.0, lens[0], lens[0]+lens[1]]
            s_tot = sum(lens)
            s0, s1, s2, s3 = 0.0, lens[0], lens[0]+lens[1], s_tot
            best_d = 1e9; best_s = 0.0
            for k in range(3):
                dseg, sal, _ = seg_dist_np_scalar(p, pts[k], pts[k+1])
                if dseg < best_d:
                    best_d = dseg
                    best_s = base_s[k] + sal
            d_poly = best_d
            s_al = best_s
            if d_poly < d_min: d_min = d_poly
            env_r = 1.0 - ss(R_IN_POLY, R_OUT_POLY, d_poly)
            B0, B1 = (B0_THUMB, B1_THUMB) if fname == 'Thumb' else (B0_FOUR, B1_FOUR)
            env_ax = ss(B0, B1, s_al)
            Af = env_r * env_ax
            w1 = JOINT_W_FRAC * (s1 - s0)
            w2 = JOINT_W_FRAC * (s2 - s1)
            f01 = ss(s1 - w1, s1 + w1, s_al)
            f12 = ss(s2 - w2, s2 + w2, s_al)
            U_list.append((1.0 - f01, f01*(1.0 - f12), f01*f12))
            fnode_list.append([b3[k]['nodeName'] for k in range(3)])
            A_list.append(Af)
        T = sum(A_list)
        w_vec = defaultdict(float)
        if T > 1e-9:
            finger_share_total = min(1.0, T)
            hand_share = 1.0 - finger_share_total
            for fi in range(len(f_names)):
                share_f = finger_share_total * (A_list[fi] / T)
                if share_f <= 0: continue
                u0, u1, u2 = U_list[fi]
                w_vec[fnode_list[fi][0]] += share_f * u0
                w_vec[fnode_list[fi][1]] += share_f * u1
                w_vec[fnode_list[fi][2]] += share_f * u2
        else:
            hand_share = 1.0
        if hand_share > 0:
            w_vec[hand_joint_name] += hand_share
        d_min_map[r] = d_min
        W_init[r] = w_vec

    fixed = set()
    W_cur = {}
    for r in H_set:
        if d_min_map[r] >= BOUNDARY_D_MIN or up_eligible.get(r, (0,0))[0] + up_eligible.get(r, (0,0))[1] < 0.999:
            fixed.add(r)
            W_cur[r] = dict(rep_up_d[r])
        else:
            W_cur[r] = dict(W_init[r])

    # Laplacian smoothing on welded graph with Dirichlet boundary (neighbors outside H contribute fixed upstream vectors)
    lap_adj = {}
    for r in H_set:
        nbs = []
        for nb, _ in adj_full[r]:
            if nb in H_set:
                nbs.append((nb, True))
            elif nb in cand:
                # outside H in cand: fixed at upstream vector
                nbs.append((nb, False))
        lap_adj[r] = nbs
    external_vec = {r: dict(rep_up_d[r]) for r in cand}

    for it in range(SMOOTH_ITERS):
        W_next = {}
        for r in H_set:
            if r in fixed:
                W_next[r] = W_cur[r]
                continue
            acc = {k: (1.0 - SMOOTH_LAMBDA) * v for k, v in W_cur[r].items()}
            nbs = lap_adj[r]
            if not nbs:
                W_next[r] = W_cur[r]
                continue
            lam_over_n = SMOOTH_LAMBDA / len(nbs)
            for nb, inH in nbs:
                nb_vec = W_cur[nb] if inH else external_vec.get(nb, rep_up_d[nb])
                for k, v in nb_vec.items():
                    acc[k] = acc.get(k, 0.0) + lam_over_n * v
            W_next[r] = acc
        W_cur = W_next

    new_node_names = [b_['nodeName'] for b_ in all_new_bones]
    allowed_jnames = set(joints_names) | set(new_node_names)
    modified_rep_ids = []
    for r in sorted(H_set):
        if r in fixed:
            continue
        wf = W_cur[r]
        wu = rep_up_d[r]
        keys = set(wf) | set(wu)
        l1 = sum(abs(wf.get(k, 0.0) - wu.get(k, 0.0)) for k in keys)
        if l1 <= WRITE_L1_MIN:
            continue
        trimmed = {k: max(0.0, v - 0.0008) for k, v in wf.items() if v > 0.0008}
        tot = sum(trimmed.values())
        if tot <= 1e-9:
            continue
        items = sorted(trimmed.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
        sm = sum(v for _, v in items)
        jn = [k for k, _ in items]
        ws = [v / sm for _, v in items]
        ws_r = [float(f'{w:.9f}') for w in ws]
        diff = 1.0 - sum(ws_r)
        imax = max(range(len(ws_r)), key=lambda k: ws_r[k])
        ws_r[imax] = float(f'{ws_r[imax] + diff:.9f}')
        while len(jn) < 4:
            jn.append('mixamorig:Hips')
            ws_r.append(0.0)
        assert all(k in allowed_jnames for k in jn)
        # write to ALL original member indices of this welded node so coincident UV-split duplicates get identical weights!
        for m in rep_members[r]:
            out_vertices.append({'index': int(m), 'jointNames': jn[:], 'weights': ws_r[:]})
        modified_rep_ids.append(r)

    orig_mod_indices = [m for r in modified_rep_ids for m in rep_members[r]]
    side_summaries[sd] = {
        'weldedHandSkinGraphNodes': len(H_set),
        'fixedBoundaryNodes': len(fixed),
        'modifiedWeldedNodes': len(modified_rep_ids),
        'modifiedOriginalVerticesIncludingSeamDuplicates': len(orig_mod_indices),
        'minYModified': float(min(reps_arr[r,1] for r in modified_rep_ids)),
        'maxYModified': float(max(reps_arr[r,1] for r in modified_rep_ids)),
        'minAbsXModified': float(min(abs(reps_arr[r,0]) for r in modified_rep_ids)),
        'nonSkinColorModifiedWeldedNodes': int(sum(1 for r in modified_rep_ids if not rep_is_skin[r])),
    }

# Sort out_vertices by index for deterministic ordering
out_vertices.sort(key=lambda v: v['index'])

left_hand_parent = {
    'humanBone': 'leftHand', 'nodeName': 'mixamorig:LeftHand',
    'childNodeNames': [f'mixamorig:Left{f}{s}' for f, s in [('Thumb','Metacarpal'),('Little','Proximal'),('Ring','Proximal'),('Middle','Proximal'),('Index','Proximal')]],
}
right_hand_parent = {
    'humanBone': 'rightHand', 'nodeName': 'mixamorig:RightHand',
    'childNodeNames': [f'mixamorig:Right{f}{s}' for f, s in [('Thumb','Metacarpal'),('Little','Proximal'),('Ring','Proximal'),('Middle','Proximal'),('Index','Proximal')]],
}

data = {
    'schemaVersion': 1,
    'description': '30 finger human bones (VRM 1.0) rest transforms, IBMs, hierarchy and per-vertex smooth surface-geodesic finger skin weights for 04_Gemini_V2 (Gemini); CC BY-NC-SA 4.0 (derived from ApprenTice / ZipZipPipe / VA contributors model; finger rig & weights added by wobenshiwomu, 2027-01-01).',
    'baseModelSha256': base_sha,
    'baseModelSize': len(raw),
    'handParents': {'left': left_hand_parent, 'right': right_hand_parent},
    'fingerNodes': [{k: b_[k] for k in ('nodeName', 'humanBone', 'parentNodeName', 'translation', 'rotation', 'childNodeNames', 'ibm')} for b_ in all_new_bones],
    'meshVertexCount': int(len(pos)),
    'vertices': out_vertices,
    'modifiedVertexCount': len(out_vertices),
    'weightingMethod': (
        f'Welded-surface smooth envelope field + graph Laplacian smoothing: coincident UV-split vertices welded at 0.02 mm; hand-skin graph H per hand from pink-albedo Hand-weighted skin with interior hole fill. '
        f'For each finger f envelope A_f(p) = (1 - smoothstep({R_IN_POLY},{R_OUT_POLY}, d_poly_f)) * smoothstep(B0_f, B1_f, s_al_f) (radial taper [{R_IN_POLY},{R_OUT_POLY}] m around finger centerline polyline; axial band [{B0_FOUR},{B1_FOUR}] m around MCP, thumb [{B0_THUMB},{B1_THUMB}] m around CMC). '
        f'Finger shares A_f/T sum with Hand share (1-min(1,T)) to partition unity smoothly with zero argmin/Voronoi seams; phalanx split u0/u1/u2 via smoothstep joint bands ({JOINT_W_FRAC} half-width fraction) driven only by axial arc length s_al_f so finger cross-sections share phalanx weights uniformly. '
        f'Then {SMOOTH_ITERS} Jacobi Laplacian smoothing iterations (lambda={SMOOTH_LAMBDA}) on welded surface graph with fixed upstream Dirichlet boundary at d_poly >= {BOUNDARY_D_MIN} m. '
        f'Only non-fixed vertices with L1 change > {WRITE_L1_MIN} written (top-4, soft eps=0.0008, normalized; coincident UV-seam duplicates written identically).'
    ),
    'fingerSegmentsWorld': {b_['humanBone']: [b_['_seg_a'], b_['_seg_b']] for b_ in all_new_bones},
    'sideSummaries': side_summaries,
    'protectedNonSkinOrIneligibleVertexCount': len(protected_non_skin_indices),
    'protectedNonSkinOrIneligibleIndices': sorted(protected_non_skin_indices),
}
json.dump(data, open(OUT_JSON, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

print(json.dumps({
    'modifiedVerticesTotal': len(out_vertices),
    'sideSummaries': side_summaries,
    'out_json': OUT_JSON,
}, indent=2))
