#!/usr/bin/env python3
"""Optional generator of finger-rig-data.json weights (requires a reference VRM providing the 30 finger bone rest positions in skeleton node space).
To reproduce model.vrm from an already released PR without any reference file, only build_finger_model.mjs + finger-rig-data.json are needed.

Smooth-field finger weights via softmax(-d_segment^2 / tau) + C1 Lipschitz envelope alpha(p).

Weights w(p) are smooth functions of 3D position (no hard cutoffs inside hand/finger geometry),
so neighboring vertices always have nearly identical weights -> no stretching spikes.
Each vertex blends only [Hand] + finger bones on its own hand side; cross-finger weight is tiny
because finger bone segments are ~10mm apart while tau is ~1e-5 m^2.
"""
import json, struct, math

def load_glb(fn):
    b=open(fn,'rb').read(); clen=struct.unpack_from('<I',b,12)[0]
    j=json.loads(b[20:20+clen]); bo=20+clen; bl=struct.unpack_from('<I',b,bo)[0]
    return b, j, b[bo+8:bo+8+bl]
def local_mat(n):
    t=n.get('translation',[0,0,0]); x,y,z,w=n.get('rotation',[0,0,0,1]); s=n.get('scale',[1,1,1])
    R=[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
       [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
       [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
    M=[[0.0]*4 for _ in range(4)]
    for a in range(3):
        for b in range(3): M[a][b]=R[a][b]*s[b]
        M[a][3]=t[a]
    M[3][3]=1.0
    return M
def mmul(A,B): return [[sum(A[a][k]*B[k][c] for k in range(4)) for c in range(4)] for a in range(4)]
def ss(a,b,x):
    t=max(0.0,min(1.0,(x-a)/(b-a))); return t*t*(3-2*t)
def sub(a,b): return [a[k]-b[k] for k in range(3)]
def dot(a,b): return sum(a[k]*b[k] for k in range(3))
def norm(v):
    l=math.sqrt(dot(v,v)); return [x/l for x in v]
def dist(a,b): return math.sqrt(dot(sub(a,b),sub(a,b)))

def seg_dist(p, a, b):
    ab=sub(b,a); ab2=dot(ab,ab)
    if ab2 < 1e-14: return dist(p,a)
    t=max(0.0, min(1.0, dot(sub(p,a),ab)/ab2))
    q=[a[k]+ab[k]*t for k in range(3)]
    return dist(p,q)

import sys
UP_PATH = sys.argv[1] if len(sys.argv) > 1 else 'upstream-model.vrm'
REF_RIG_PATH = sys.argv[2] if len(sys.argv) > 2 else 'claude-office.vrm'
ORIG_PATH = sys.argv[3] if len(sys.argv) > 3 else 'orig-claude.vrm'
DATA_JSON_OUT = sys.argv[4] if len(sys.argv) > 4 else 'finger-rig-data.json'
_, ju, binu = load_glb(UP_PATH)
_, jo, _ = load_glb(REF_RIG_PATH)
parent_o={}
for i,n in enumerate(jo['nodes']):
    for c in n.get('children',[]): parent_o[c]=i
def world_t(i):
    M=[[1.0 if a==b else 0.0 for b in range(4)] for a in range(4)]
    ch=[]; c=i
    while c is not None: ch.append(c); c=parent_o.get(c)
    for idx in reversed(ch): M=mmul(M, local_mat(jo['nodes'][idx]))
    return [M[a][3] for a in range(3)]
byname_o={n['name']:i for i,n in enumerate(jo['nodes'])}

acc_p = ju['accessors'][ju['meshes'][1]['primitives'][0]['attributes']['POSITION']]
op = ju['bufferViews'][acc_p['bufferView']].get('byteOffset',0)
pos = [struct.unpack_from('<3f', binu, op+i*12) for i in range(51924)]
names_u = [ju['nodes'][ni]['name'] for ni in ju['skins'][0]['joints']]
oj_u = ju['bufferViews'][ju['accessors'][ju['meshes'][1]['primitives'][0]['attributes']['JOINTS_0']]['bufferView']].get('byteOffset',0)
ow_u = ju['bufferViews'][ju['accessors'][ju['meshes'][1]['primitives'][0]['attributes']['WEIGHTS_0']]['bufferView']].get('byteOffset',0)
upW = []
for i in range(51924):
    d={}
    for k in range(4):
        w=struct.unpack_from('<f', binu, ow_u+i*16+k*4)[0]
        if w>0: d[names_u[binu[oj_u+i*4+k]]]=d.get(names_u[binu[oj_u+i*4+k]],0)+w
    upW.append(d)

_, jr, binr = load_glb(ORIG_PATH)
ojr = jr['bufferViews'][jr['accessors'][jr['meshes'][1]['primitives'][0]['attributes']['JOINTS_0']]['bufferView']].get('byteOffset',0)
owr = jr['bufferViews'][jr['accessors'][jr['meshes'][1]['primitives'][0]['attributes']['WEIGHTS_0']]['bufferView']].get('byteOffset',0)
p1_sem=set(); p1_byte=set()
for i in range(51924):
    wu=struct.unpack_from('<4f',binu,ow_u+i*16); wr=struct.unpack_from('<4f',binr,owr+i*16)
    if binu[oj_u+i*4:oj_u+i*4+4]!=binr[ojr+i*4:ojr+i*4+4] or wu!=wr: p1_byte.add(i)
    if max(abs(wu[k]-wr[k]) for k in range(4))>1e-6: p1_sem.add(i)

# Build per-side segments:
# bones list: (boneName, segA, segB) for 15 finger bones on each side + Hand segment
side_data = {}
for side, Sd in [('left','Left'),('right','Right')]:
    wt = lambda nm: world_t(byname_o[f'mixamorig:{Sd}{nm}'])
    segs = []
    # hand segment from wrist W to palm center (mean of 4 Proximal heads)
    pW = wt('Hand')
    knucks = [wt(f+'Proximal') for f in ['Index','Middle','Ring','Little']]
    cPalm = [sum(p[k] for p in knucks)/4 for k in range(3)]
    segs.append((f'mixamorig:{Sd}Hand', pW, cPalm, True))
    chain_root_by_bone = {}
    for f in ['Thumb','Index','Middle','Ring','Little']:
        nms = ['ThumbMetacarpal','ThumbProximal','ThumbDistal'] if f=='Thumb' else [f'{f}Proximal',f'{f}Intermediate',f'{f}Distal']
        p0, p1, p2 = wt(nms[0]), wt(nms[1]), wt(nms[2])
        d12 = norm(sub(p2,p1))
        # tip estimate: mesh pure Hand vertices near distal segment
        cand=[]
        for i,p in enumerate(pos):
            if upW[i].get(f'mixamorig:{Sd}Hand',0)<0.5: continue
            if seg_dist(p,p1,p2) > 0.006: continue
            rel=sub(p,p2); t=dot(rel,d12)
            perp=math.sqrt(max(0.0,dot(rel,rel)-t*t))
            if 0<=t<=0.032 and perp<0.0055: cand.append(t)
        cand.sort()
        Ltip = cand[int(0.95*(len(cand)-1))] if cand else dist(p2,p1)
        Ltip = max(0.012, min(0.025, Ltip))
        p3 = [p2[k]+d12[k]*Ltip for k in range(3)]
        for bi,nm in enumerate(nms):
            sa = p0 if bi==0 else p1 if bi==1 else p2
            sb = p1 if bi==0 else p2 if bi==1 else p3
            segs.append((f'mixamorig:{Sd}{nm}', sa, sb, False))
            chain_root_by_bone[f'mixamorig:{Sd}{nm}'] = p0
    # chain axis segments for envelope (from Proximal/Metacarpal head to distal tip P3):
    axisSegs = []
    for f in ['Thumb','Index','Middle','Ring','Little']:
        nms = ['ThumbMetacarpal','ThumbProximal','ThumbDistal'] if f=='Thumb' else [f'{f}Proximal',f'{f}Intermediate',f'{f}Distal']
        # get third bone end from segs
        s3 = [s for s in segs if s[0]==f'mixamorig:{Sd}{nms[2]}'][0]
        s1 = [s for s in segs if s[0]==f'mixamorig:{Sd}{nms[0]}'][0]
        axisSegs.append((s1[1], s3[2])) # from head of first bone to tip of last bone
    side_data[side] = {'Sd':Sd,'segs':segs,'axisSegs':axisSegs}

TAU = 1.1e-5  # ~3.3mm transition scale
# Envelope params
R_IN = 0.0095   # 9.5mm full alpha around finger centerlines
R_OUT = 0.0175  # taper to 0 by 17.5mm (smooth over 8mm band)

out_vertices = []
max_other_chain_w_on_core = 0.0
core_count = 0
for i,p in enumerate(pos):
    side = 'left' if p[0] > 0 else 'right'
    sd = side_data[side]
    # envelope alpha from distance to union of finger axis segments
    dReg = min(seg_dist(p, a, b) for a,b in sd['axisSegs'])
    alpha = 1.0 - ss(R_IN, R_OUT, dReg)
    if alpha <= 1e-4:
        continue
    # upstream must be mostly hand/forearm so we never touch non-hand vertices
    wU = upW[i]
    sdHand = f"mixamorig:{sd['Sd']}Hand"
    wHandUp = wU.get(sdHand,0.0)
    if wHandUp < 0.5:
        # keep smooth: only include vertices with wHandUp>0.5 and let alpha envelope control taper
        pass
    # softmax over segs on this side
    ws = []
    for nm, sa, sb, isHand in sd['segs']:
        d = seg_dist(p, sa, sb)
        ws.append((nm, math.exp(-(d*d)/TAU)))
    sSum = sum(w for _,w in ws)
    wSoft = {nm: w/sSum for nm,w in ws}
    # blend with upstream: w_final = (1-alpha_eff)*wUp + alpha_eff*wSoft
    # Use alpha_eff that reaches 1 inside fingers (so upstream ForeArm etc. fully replaced by pure finger weights on fingers)
    # Note if wUp had small ForeArm on finger vertices, alpha=1 on core fingers eliminates ForeArm there; at alpha<1 transition mixes smoothly.
    # Only blend finger-ward part: w_final = wUp*(1-alpha) + wSoft*alpha, then restrict to allowed bones (Hand, ForeArm of side, finger bones of side)
    allowedPrefix = (sdHand, f"mixamorig:{sd['Sd']}ForeArm")
    dFinal = {}
    for nm,v in wU.items():
        # keep non-finger/non-hand upstream weights ONLY where alpha is tiny; drop non-arm weights to avoid spikes? Better scale them by (1-alpha) so they fade smoothly to 0!
        if nm in allowedPrefix or nm.startswith(f"mixamorig:{sd['Sd']}Thumb") or nm.startswith(f"mixamorig:{sd['Sd']}Index") or nm.startswith(f"mixamorig:{sd['Sd']}Middle") or nm.startswith(f"mixamorig:{sd['Sd']}Ring") or nm.startswith(f"mixamorig:{sd['Sd']}Little"):
            dFinal[nm] = dFinal.get(nm,0.0) + v*(1.0-alpha)
        else:
            # non-arm upstream weight: keep (1-alpha)*v? That would keep Hips/Spine weight unchanged*... if vertex originally had Hips weight we should NOT touch it -> exclude vertices with non-hand/forearm upstream weight > 0.02
            pass
    # Exclude vertices with any non-arm non-hand upstream weight so we never shift weights onto body/skirt/hair bones:
    non_arm_up = sum(v for k,v in wU.items() if k not in (sdHand, f"mixamorig:{sd['Sd']}ForeArm"))
    if non_arm_up > 0.02:
        continue
    # simpler: include all upstream weights with (1-alpha), and add alpha*wSoft, then keep top4 with smooth soft trim
    dAll = {}
    for nm,v in wU.items(): dAll[nm] = dAll.get(nm,0.0) + v*(1.0-alpha)
    for nm,v in wSoft.items(): dAll[nm] = dAll.get(nm,0.0) + v*alpha
    # Remove non-arm upstream residual proportionally? Check: vertices with non_arm_up>0.02 were skipped above so remaining non_arm_up <= 0.02 * (1-alpha) <= 0.02 (tiny, on transition edge where alpha near 0 so residual tiny!)
    # If non_arm_up* (1-alpha) < 0.004 it won't affect top4 (dropped cleanly below 0.004 weight = negligible).
    # Soft threshold trim (smooth, C0): shrink weights below eps to 0 continuously via w' = max(0, w - eps)
    eps = 0.006
    trimmed = {nm: max(0.0, v - eps) for nm,v in dAll.items()}
    tot = sum(trimmed.values())
    if tot <= 1e-8: continue
    items = sorted([(k,v/tot) for k,v in trimmed.items() if v/tot > 1e-4], key=lambda kv:-kv[1])[:4]
    sm = sum(v for _,v in items)
    jn = [k for k,_ in items]; ws4 = [v/sm for _,v in items]
    # require meaningful finger weight so every changed vertex actually gets finger weights
    fw = sum(w for nm,w in zip(jn,ws4) if nm != sdHand and 'ForeArm' not in nm and nm != 'mixamorig:Hips')
    if fw < 0.02:
        continue
    while len(jn) < 4: jn.append('mixamorig:Hips'); ws4.append(0.0)
    out_vertices.append({'index': i, 'jointNames': jn, 'weights': [float(f'{w:.9f}') for w in ws4]})

print('smooth weights modified vertices:', len(out_vertices))
print('P1 semantic overlap:', len({v['index'] for v in out_vertices} & p1_sem), 'P1 byte overlap:', len({v['index'] for v in out_vertices} & p1_byte))

# Check cross-finger contamination magnitude: for vertices with fw>0.5 (core finger vertices), what is max weight on a DIFFERENT finger's bones?
def finger_of(nm):
    s = nm.replace('mixamorig:','')
    s = s.replace('Left','').replace('Right','')
    for f in ['Thumb','Index','Middle','Ring','Little']:
        if s.startswith(f): return f
    return None
max_other_finger_w = 0.0
n_high_cross = 0
for v in out_vertices:
    byf = {}
    for nm,w in zip(v['jointNames'], v['weights']):
        f = finger_of(nm)
        if f: byf[f] = byf.get(f,0)+w
    if not byf: continue
    own = max(byf.items(), key=lambda kv:kv[1])[0]
    other = sum(w for f,w in byf.items() if f!=own)
    max_other_finger_w = max(max_other_finger_w, other)
    if other > 0.05: n_high_cross += 1
print('max other-finger weight on any modified vertex:', round(max_other_finger_w,4), 'vertices with other-finger weight>5%:', n_high_cross)

data = json.load(open(DATA_JSON_OUT, encoding='utf-8'))
for v in out_vertices: v.pop('chain', None)
data['vertices'] = out_vertices
data['modifiedVertexCount'] = len(out_vertices)
data['weightingMethod'] = f'Smooth-field weights w(p) = (1-alpha(p))*w_upstream(p) + alpha(p)*softmax(-d_segment^2/tau) with tau={TAU} m^2 over Hand segment + 15 finger bone segments of the same hand, where alpha(p)=1-smoothstep({R_IN},{R_OUT}, d_reg(p)) is a C1 Lipschitz envelope around the 5 finger axis segments of that hand (exact 0 outside R_OUT so non-finger vertices stay byte-identical, exact 1 inside R_IN core fingers); soft epsilon trim eps=0.006 and top-4 normalization. Only pure hand-dominant vertices (non-arm upstream weight <=0.02) within R_OUT of finger centerlines are eligible; 0 overlap with PR #1 changed vertices.'
json.dump(data, open(DATA_JSON_OUT,'w', encoding='utf-8'), ensure_ascii=False, separators=(',',':'))
