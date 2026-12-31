#!/usr/bin/env python3
"""Byte-level and structural regression verifier for Gemini 04_Gemini_V2 finger-bone model.

Pure Python standard library only.
Usage:
  python3 verify_glb_bytes.py <base-upstream.vrm> <new-model.vrm> <finger-rig-data.json> <report.json>
"""
import json, struct, hashlib, math, sys
from collections import Counter

base_path, new_path, data_path, report_path = sys.argv[1:5]

def sha256(b):
    return hashlib.sha256(b).hexdigest()

def load_glb(fn):
    b = open(fn, 'rb').read()
    magic, ver, total = struct.unpack_from('<III', b, 0)
    assert magic == 0x46546C67 and ver == 2 and total == len(b), 'Invalid GLB header'
    clen, ctype = struct.unpack_from('<II', b, 12)
    assert ctype == 0x4E4F534A and clen % 4 == 0
    j = json.loads(b[20:20 + clen].decode('utf-8'))
    boff = 20 + clen
    blen, btype = struct.unpack_from('<II', b, boff)
    assert btype == 0x004E4942 and blen % 4 == 0
    assert boff + 8 + blen == len(b), 'Unexpected trailing chunks'
    binb = b[boff + 8:boff + 8 + blen]
    assert j['buffers'][0]['byteLength'] == blen
    return {'raw': b, 'json': j, 'bin': binb, 'sha256': sha256(b), 'size': len(b), 'binLen': blen}

def acc_layout(j, ai):
    a = j['accessors'][ai]
    bv = j['bufferViews'][a['bufferView']]
    comp = {5120:1,5121:1,5122:2,5123:2,5125:4,5126:4}[a['componentType']]
    nc = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
    esz = comp * nc
    return (bv.get('byteOffset', 0) + a.get('byteOffset', 0), bv.get('byteStride') or esz, esz, a['count'])

def acc_rows(g, ai):
    a = g['json']['accessors'][ai]
    start, stride, esz, cnt = acc_layout(g['json'], ai)
    b = g['bin']
    out = []
    for i in range(cnt):
        p = start + i * stride
        if a['componentType'] == 5126: out.append(struct.unpack_from('<' + 'f' * (esz // 4), b, p))
        elif a['componentType'] == 5121: out.append(tuple(b[p:p + esz]))
        elif a['componentType'] == 5123: out.append(struct.unpack_from('<' + 'H' * (esz // 2), b, p))
        elif a['componentType'] == 5125: out.append(struct.unpack_from('<' + 'I' * (esz // 4), b, p))
    return out

def acc_raw_bytes(g, ai):
    start, stride, esz, cnt = acc_layout(g['json'], ai)
    if stride == esz:
        return g['bin'][start:start + cnt * esz]
    out = bytearray()
    for i in range(cnt):
        p = start + i * stride
        out.extend(g['bin'][p:p + esz])
    return bytes(out)

def count_diff_bytes(b1, b2, allowed_ranges=()):
    total = 0
    n = min(len(b1), len(b2))
    CH = 65536
    for off in range(0, n, CH):
        e = min(n, off + CH)
        if b1[off:e] == b2[off:e]:
            continue
        for p in range(off, e):
            if b1[p] != b2[p]:
                ok = False
                for s, ee in allowed_ranges:
                    if s <= p < ee:
                        ok = True
                        break
                if not ok:
                    total += 1
    return total

U = load_glb(base_path)
N = load_glb(new_path)
D = json.load(open(data_path, encoding='utf-8'))

ju, jn = U['json'], N['json']
assert U['sha256'] == D['baseModelSha256'], f"Base SHA mismatch: {U['sha256']} vs {D['baseModelSha256']}"
assert U['size'] == D['baseModelSize']

# Main primitive = 141258 verts (mesh 1); Mouth interior = 72 verts (mesh 0)
main_prim_u = jn['meshes'][1]['primitives'][0]
main_prim_n = jn['meshes'][1]['primitives'][0]
assert main_prim_u['attributes']['JOINTS_0'] == main_prim_n['attributes']['JOINTS_0']
assert main_prim_u['attributes']['WEIGHTS_0'] == main_prim_n['attributes']['WEIGHTS_0']
prim_j_idx = main_prim_u['attributes']['JOINTS_0']
prim_w_idx = main_prim_u['attributes']['WEIGHTS_0']
lay_j_u = acc_layout(ju, prim_j_idx)
lay_w_u = acc_layout(ju, prim_w_idx)
u_j_range = (lay_j_u[0], lay_j_u[0] + lay_j_u[1] * lay_j_u[3])
u_w_range = (lay_w_u[0], lay_w_u[0] + lay_w_u[1] * lay_w_u[3])

# 1. Original 24 nodes check
orig_node_count = len(ju['nodes'])
assert orig_node_count == 24
assert len(jn['nodes']) == 54
hb_u = ju['extensions']['VRMC_vrm']['humanoid']['humanBones']
hb_n = jn['extensions']['VRMC_vrm']['humanoid']['humanBones']
left_hand_idx = hb_u['leftHand']['node']
right_hand_idx = hb_u['rightHand']['node']
assert (left_hand_idx, right_hand_idx) == (8, 14)
unchanged_orig_nodes = []
orig_children_preserved = True
for i in range(orig_node_count):
    if i in (left_hand_idx, right_hand_idx):
        u_clean = {k: v for k, v in ju['nodes'][i].items() if k != 'children'}
        n_clean = {k: v for k, v in jn['nodes'][i].items() if k != 'children'}
        unchanged_orig_nodes.append(u_clean == n_clean)
        oc = ju['nodes'][i].get('children', [])
        nc_ = jn['nodes'][i].get('children', [])
        if nc_[:len(oc)] != oc or len(nc_) != len(oc) + 5:
            orig_children_preserved = False
    else:
        unchanged_orig_nodes.append(jn['nodes'][i] == ju['nodes'][i])

# New finger node indices are appended at 24..53 contiguous and match skin.joints[22:]
new_finger_node_indices = jn['skins'][0]['joints'][22:]
expected_new_indices = [D['fingerNodes'][k]['nodeName'] for k in range(30)]
name_to_node = {n.get('name'): i for i, n in enumerate(jn['nodes'])}
expected_node_idx_set = sorted(name_to_node[nm] for nm in expected_new_indices)
new_nodes_appended_at_end = (expected_node_idx_set == list(range(24, 54))) and (sorted(new_finger_node_indices) == list(range(24, 54)))

# Single parent per node & reachable tree, VRM 1.0 parent mapping checks
parent_of = {}
dup_parent_count = 0
for i, n in enumerate(jn['nodes']):
    for c in n.get('children', []):
        if c in parent_of: dup_parent_count += 1
        parent_of[c] = i
# Check cycles via walk from roots
roots = jn['scenes'][jn.get('scene', 0)]['nodes']
visited = set()
stack = list(roots)
while stack:
    cur = stack.pop()
    assert cur not in visited, f'Cycle at node {cur}'
    visited.add(cur)
    for c in jn['nodes'][cur].get('children', []):
        stack.append(c)
new_all_reachable = all(i in visited for i in range(24, 54))

# Parent mapping matches VRM 1.0 standard parent map
VRM_PARENT = {
    'ThumbMetacarpal': None,  # Hand
    'ThumbProximal': 'ThumbMetacarpal', 'ThumbDistal': 'ThumbProximal',
}
parent_map_ok = True
for fn in D['fingerNodes']:
    ni = name_to_node[fn['nodeName']]
    pn = jn['nodes'][parent_of[ni]]['name']
    hb = fn['humanBone']
    # expected parent from parentNodeName in D
    if pn != fn['parentNodeName']:
        parent_map_ok = False

# 2. skin.joints & IBMs
orig_ibm_acc = ju['skins'][0]['inverseBindMatrices']
new_ibm_acc = jn['skins'][0]['inverseBindMatrices']
u_ibm_bytes = acc_raw_bytes(U, orig_ibm_acc)
n_ibm_first22 = acc_raw_bytes(N, new_ibm_acc)[:22*64]
n_ibm_last30 = acc_raw_bytes(N, new_ibm_acc)[22*64:22*64+30*64]
expected_last30_ibm = b''.join(struct.pack('<16f', *fn['ibm']) for fn in D['fingerNodes'])

# Check G_rest * IBM_new == Identity for 30 new joints from GLB node TRS
def quat_to_mat(q):
    x,y,z,w = q
    n = math.sqrt(x*x+y*y+z*z+w*w); x,y,z,w = x/n,y/n,z/n,w/n
    return [
        [1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w), 0.0],
        [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w), 0.0],
        [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y), 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]
def local_m_row(n):
    # row-major matrix representing column-vector transform M * v
    R = quat_to_mat(n.get('rotation', [0,0,0,1]))
    s = n.get('scale', [1,1,1])
    t = n.get('translation', [0,0,0])
    for r in range(3):
        for c in range(3): R[r][c] *= s[c]
        R[r][3] = t[r]
    return R
def mmul(A, B):
    return [[sum(A[r][k]*B[k][c] for k in range(4)) for c in range(4)] for r in range(4)]
def global_m(ni):
    M = local_m_row(jn['nodes'][ni])
    while ni in parent_of:
        ni = parent_of[ni]
        M = mmul(local_m_row(jn['nodes'][ni]), M)
    return M
# glTF IBM column-major flat list -> row-major M[row][col] = flat[col*4+row]
max_new_ibm_bind_err = 0.0
ibm_rows = acc_rows(N, new_ibm_acc)
for s in range(22, 52):
    ni = jn['skins'][0]['joints'][s]
    G = global_m(ni)
    flat = ibm_rows[s]
    IBM = [[flat[c*4+r] for c in range(4)] for r in range(4)]
    P = mmul(G, IBM)
    for r in range(4):
        for c in range(4):
            ref = 1.0 if r == c else 0.0
            max_new_ibm_bind_err = max(max_new_ibm_bind_err, abs(P[r][c] - ref))

# 3. Geometry / morph / texture / JSON byte preservation
bin_prefix_diff_outside_jw = count_diff_bytes(N['bin'][:U['binLen']], U['bin'], [u_j_range, u_w_range])
attr_report = {}
all_attr_ident = True
for mi, mu in enumerate(ju['meshes']):
    for pi, pu in enumerate(mu['primitives']):
        pn = jn['meshes'][mi]['primitives'][pi]
        for k, ai_u in pu['attributes'].items():
            ai_n = pn['attributes'][k]
            assert ai_u == ai_n, f'attribute accessor index changed {k}'
            same = acc_raw_bytes(U, ai_u) == acc_raw_bytes(N, ai_n)
            if k in ('JOINTS_0', 'WEIGHTS_0') and mi == 1:
                # checked per-vertex below
                pass
            else:
                if not same: all_attr_ident = False
            attr_report[f'm{mi}p{pi}:{k}'] = same
        # indices
        if 'indices' in pu:
            if pu['indices'] != pn['indices'] or acc_raw_bytes(U, pu['indices']) != acc_raw_bytes(N, pn['indices']):
                all_attr_ident = False
        # morph targets
        tu = pu.get('targets', []); tn = pn.get('targets', [])
        assert len(tu) == len(tn)
        for t_u, t_n in zip(tu, tn):
            if t_u != t_n: all_attr_ident = False
            for k in t_u:
                if t_u[k] != t_n[k] or acc_raw_bytes(U, t_u[k]) != acc_raw_bytes(N, t_n[k]):
                    all_attr_ident = False

accessors_orig_unchanged = all(ju['accessors'][i] == jn['accessors'][i] for i in range(len(ju['accessors'])))
bufferViews_all_unchanged = all(ju['bufferViews'][i] == jn['bufferViews'][i] for i in range(len(ju['bufferViews'])))
orig_accessor_count = len(ju['accessors'])
orig_bufferView_count = len(ju['bufferViews'])
only_1_new_accessor = (len(jn['accessors']) == orig_accessor_count + 1)
only_1_new_bufferView = (len(jn['bufferViews']) == orig_bufferView_count + 1)

top_fields = {}
for k in set(ju) | set(jn):
    if k in ('nodes', 'skins', 'accessors', 'bufferViews', 'extensions', 'buffers'):
        continue
    top_fields[k] = (ju.get(k) == jn.get(k))
top_fields['materials'] = ju.get('materials') == jn.get('materials')
top_fields['textures'] = ju.get('textures') == jn.get('textures')
top_fields['images'] = ju.get('images') == jn.get('images')
meshes_json_unchanged = (ju['meshes'] == jn['meshes'])
skins_except_ibm_joints_unchanged = all(
    {kk: vv for kk, vv in ju['skins'][s].items() if kk not in ('joints', 'inverseBindMatrices')} ==
    {kk: vv for kk, vv in jn['skins'][s].items() if kk not in ('joints', 'inverseBindMatrices')}
    for s in range(len(ju['skins']))
)
vrm_non_hb_unchanged = ({k: v for k, v in ju['extensions']['VRMC_vrm'].items() if k != 'humanoid'} ==
                        {k: v for k, v in jn['extensions']['VRMC_vrm'].items() if k != 'humanoid'})
humanoid_non_hb_unchanged = ({k: v for k, v in ju['extensions']['VRMC_vrm']['humanoid'].items() if k != 'humanBones'} ==
                             {k: v for k, v in jn['extensions']['VRMC_vrm']['humanoid'].items() if k != 'humanBones'})
orig_22_hb_unchanged = all(hb_n[k] == v for k, v in hb_u.items())

expected_hb_keys = []
for sd in ('left', 'right'):
    for f in ('Thumb', 'Index', 'Middle', 'Ring', 'Little'):
        segs = ('Metacarpal', 'Proximal', 'Distal') if f == 'Thumb' else ('Proximal', 'Intermediate', 'Distal')
        for sg in segs:
            expected_hb_keys.append(sd + f + sg)
new_hb_keys = sorted(set(hb_n) - set(hb_u))
new_hb_30_exact_keys = (new_hb_keys == sorted(expected_hb_keys)) and len(new_hb_keys) == 30
new_hb_nodes_valid = all(
    isinstance(hb_n[k].get('node'), int) and 24 <= hb_n[k]['node'] < 54 and jn['nodes'][hb_n[k]['node']]['name'] == 'mixamorig:' + k[0].upper() + k[1:]
    for k in new_hb_keys
)
meta_authors = ju['extensions']['VRMC_vrm']['meta'].get('authors')

# 4. Weights regression on all 141258 vertices + 72 mouth vertices
u_j_rows = acc_rows(U, prim_j_idx)
u_w_rows = acc_rows(U, prim_w_idx)
n_j_rows = acc_rows(N, prim_j_idx)
n_w_rows = acc_rows(N, prim_w_idx)
mouth_j_u = ju['meshes'][0]['primitives'][0]['attributes']['JOINTS_0']
mouth_w_u = ju['meshes'][0]['primitives'][0]['attributes']['WEIGHTS_0']
mouth_ident = acc_raw_bytes(U, mouth_j_u) == acc_raw_bytes(N, mouth_j_u) and acc_raw_bytes(U, mouth_w_u) == acc_raw_bytes(N, mouth_w_u)

expected_changed = set(v['index'] for v in D['vertices'])
changed = []
max_sum_err_all = 0.0
nan_cnt = 0
out_of_range = 0
dup_pos_slot = 0
non_hand_forearm_upstream_on_changed_max = 0.0
changed_min_y = 1e9
changed_max_y = -1e9
for i in range(len(u_j_rows)):
    jj, ww = n_j_rows[i], n_w_rows[i]
    if any(math.isnan(w) or math.isinf(w) for w in ww): nan_cnt += 1
    max_sum_err_all = max(max_sum_err_all, abs(sum(ww) - 1.0))
    if any(j < 0 or j >= 52 for j in jj): out_of_range += 1
    pos_slots = [jj[k] for k in range(4) if ww[k] > 0]
    if len(set(pos_slots)) != len(pos_slots): dup_pos_slot += 1
    if any(ww[k] < 0 for k in range(4)): out_of_range += 1
    is_chg = (jj != u_j_rows[i]) or (ww != u_w_rows[i])
    if is_chg: changed.append(i)

changed_set = set(changed)
non_changed = [i for i in range(len(u_j_rows)) if i not in changed_set]
non_changed_ident = all(n_j_rows[i] == u_j_rows[i] and n_w_rows[i] == u_w_rows[i] for i in non_changed)

up_names = [ju['nodes'][ni]['name'] for ni in ju['skins'][0]['joints']]
non_arm_changed_cnt = 0
for i in changed:
    d = {up_names[u_j_rows[i][k]]: u_w_rows[i][k] for k in range(4) if u_w_rows[i][k] > 0}
    for nm, w in d.items():
        if nm not in ('mixamorig:LeftHand', 'mixamorig:RightHand', 'mixamorig:LeftForeArm', 'mixamorig:RightForeArm'):
            non_hand_forearm_upstream_on_changed_max = max(non_hand_forearm_upstream_on_changed_max, w)

pos_acc = acc_rows(U, main_prim_u['attributes']['POSITION'])
ys_changed = [pos_acc[i][1] for i in changed]
min_y_ch = min(ys_changed); max_y_ch = max(ys_changed)

# Protected non-skin/sleeve/ineligible vertex set overlap must be 0
protected_set = set(D['protectedNonSkinOrIneligibleIndices'])
overlap_protected = sorted(changed_set & protected_set)

report = {
    'base_upstream': {'sha256': U['sha256'], 'size': U['size']},
    'new_model': {
        'sha256': N['sha256'], 'size': N['size'], 'sizeDeltaBytes': N['size'] - U['size'],
        'nodesCount': len(jn['nodes']), 'humanBonesCount': len(hb_n), 'skinJointsCount': len(jn['skins'][0]['joints']),
        'ibmAccessorCount': jn['accessors'][new_ibm_acc]['count'],
    },
    'nodes_hierarchy_ibm': {
        'original24NodesUnchangedExceptHandChildrenAppend': all(unchanged_orig_nodes) and orig_children_preserved,
        'newNodesAppendedAtIndices24To53': new_nodes_appended_at_end,
        'duplicateParentLinks': dup_parent_count,
        'all30NewNodesReachableFromSceneRootsAndAcyclic': new_all_reachable and len(visited) == 54,
        'newFingerParentLinksMatchFingerRigData': parent_map_ok,
        'skinJointsFirst22Identical': jn['skins'][0]['joints'][:22] == ju['skins'][0]['joints'],
        'skinJointsTotal52': len(jn['skins'][0]['joints']) == 52,
        'first22IBMBytesIdentical': u_ibm_bytes == n_ibm_first22,
        'last30IBMMatchFingerRigDataFloat32': n_ibm_last30 == expected_last30_ibm,
        'new30JointsRestWorldMatrixTimesIBMMaxAbsErrorFromIdentity': max_new_ibm_bind_err,
        'original22HumanBonesUnchanged': orig_22_hb_unchanged,
        'new30HumanBoneKeysExactVRM1Standard': new_hb_30_exact_keys,
        'new30HumanBoneNodeIndicesAndNamesValid': new_hb_nodes_valid,
    },
    'geometry_material_texture_json': {
        'originalBinPrefixBytesOutsideMainJWIdentical': bin_prefix_diff_outside_jw == 0,
        'diffBytesOutsideMainJW': bin_prefix_diff_outside_jw,
        'allNonMainJWAttributesIndicesMorphTargetsIdentical': all_attr_ident,
        'mouthInteriorJOINTS0WEIGHTS0Identical': mouth_ident,
        'allAttributesReport': attr_report,
        'meshesJsonUnchanged': meshes_json_unchanged,
        'originalAccessorsUnchanged': accessors_orig_unchanged,
        'originalBufferViewsUnchanged': bufferViews_all_unchanged,
        'onlyOneNewAccessorAndBufferViewAppended': only_1_new_accessor and only_1_new_bufferView,
        'topLevelJsonFieldsUnchanged': all(top_fields.values()),
        'topLevelJsonFieldsDetail': top_fields,
        'skinsNonJointIbmFieldsUnchanged': skins_except_ibm_joints_unchanged,
        'vrmExtensionNonHumanBonesUnchanged': vrm_non_hb_unchanged,
        'humanoidNonHumanBonesUnchanged': humanoid_non_hb_unchanged,
        'metaAuthors': meta_authors,
        'expressionPresetCount': len(ju['extensions']['VRMC_vrm']['expressions']['preset']),
    },
    'weights_regression': {
        'changedVerticesTotal': len(changed),
        'expectedModifiedVerticesFromData': len(expected_changed),
        'changedSetMatchesDataExactly': changed_set == expected_changed and len(changed) == len(expected_changed),
        'unchangedVerticesCount': len(non_changed),
        'unchangedVerticesJOINTS0WEIGHTS0_100pctByteIdentical': non_changed_ident,
        'protectedSleeveAndNonSkinVertexCount': len(protected_set),
        'protectedSleeveAndNonSkinOverlapCount': len(overlap_protected),
        'modifiedVerticesNonHandForeArmUpstreamWeightMax': non_hand_forearm_upstream_on_changed_max,
        'modifiedVerticesYRangeMeters': [min_y_ch, max_y_ch],
        'all141258VerticesWeightSumMaxAbsErrorVs1': max_sum_err_all,
        'allVerticesNaNOrInfCount': nan_cnt,
        'allVerticesOutOfRangeOrNegativeJointCount': out_of_range,
        'allVerticesDuplicatePositiveJointSlotCount': dup_pos_slot,
    },
}

checks = [
    report['nodes_hierarchy_ibm']['original24NodesUnchangedExceptHandChildrenAppend'],
    report['nodes_hierarchy_ibm']['newNodesAppendedAtIndices24To53'],
    report['nodes_hierarchy_ibm']['duplicateParentLinks'] == 0,
    report['nodes_hierarchy_ibm']['all30NewNodesReachableFromSceneRootsAndAcyclic'],
    report['nodes_hierarchy_ibm']['newFingerParentLinksMatchFingerRigData'],
    report['nodes_hierarchy_ibm']['skinJointsFirst22Identical'],
    report['nodes_hierarchy_ibm']['first22IBMBytesIdentical'],
    report['nodes_hierarchy_ibm']['last30IBMMatchFingerRigDataFloat32'],
    report['nodes_hierarchy_ibm']['new30JointsRestWorldMatrixTimesIBMMaxAbsErrorFromIdentity'] < 1e-5,
    orig_22_hb_unchanged, new_hb_30_exact_keys, new_hb_nodes_valid,
    report['geometry_material_texture_json']['originalBinPrefixBytesOutsideMainJWIdentical'],
    all_attr_ident, mouth_ident, meshes_json_unchanged, accessors_orig_unchanged, bufferViews_all_unchanged,
    only_1_new_accessor and only_1_new_bufferView, all(top_fields.values()),
    skins_except_ibm_joints_unchanged, vrm_non_hb_unchanged, humanoid_non_hb_unchanged,
    report['weights_regression']['changedSetMatchesDataExactly'],
    non_changed_ident, len(overlap_protected) == 0,
    non_hand_forearm_upstream_on_changed_max < 0.02,
    min_y_ch > 0.245,  # sleeve hangs below 0.24
    max_sum_err_all < 1e-5, nan_cnt == 0, out_of_range == 0, dup_pos_slot == 0,
]
report['all_byte_level_checks_passed'] = all(checks)
report['failed_check_indices'] = [i for i, c in enumerate(checks) if not c]
open(report_path, 'w', encoding='utf-8').write(json.dumps(report, ensure_ascii=False, indent=2))
print('ALL_BYTE_LEVEL_CHECKS_PASSED =', report['all_byte_level_checks_passed'])
print(json.dumps({
    'sizeOld': U['size'], 'sizeNew': N['size'], 'shaNew': N['sha256'],
    'changedVerts': len(changed), 'unchangedVerts': len(non_changed),
    'maxSumErr': max_sum_err_all, 'newIBMmaxErr': max_new_ibm_bind_err,
    'minYchanged': min_y_ch, 'protectedOverlap': len(overlap_protected),
    'failedChecks': report['failed_check_indices'],
}, indent=2))
if not report['all_byte_level_checks_passed']:
    sys.exit(1)
