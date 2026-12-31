#!/usr/bin/env python3
"""Byte-level and structural regression verifier for 02_Claude_V3 finger-bone model.

Usage:
  python3 verify_glb_bytes.py <orig.vrm> <upstream-base.vrm> <new.vrm> <finger-rig-data.json> <report.json>
"""
import json, struct, hashlib, math, sys
from collections import Counter

orig_path, up_path, new_path, data_path, report_path = sys.argv[1:6]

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
    assert j['buffers'][0]['byteLength'] == blen, 'buffer byteLength mismatch'
    return {'raw': b, 'json': j, 'bin': binb, 'sha256': sha256(b), 'size': len(b), 'binStart': boff + 8}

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

def in_ranges(pos, ranges):
    return any(s <= pos < e for s, e in ranges)

O = load_glb(orig_path)
U = load_glb(up_path)
N = load_glb(new_path)
D = json.load(open(data_path))

# Find main primitive
main_prim_u = U['json']['meshes'][1]['primitives'][0]
assert U['json']['accessors'][main_prim_u['attributes']['POSITION']]['count'] == 51924
main_prim_n = N['json']['meshes'][1]['primitives'][0]
prim_j_idx = main_prim_u['attributes']['JOINTS_0']
prim_w_idx = main_prim_u['attributes']['WEIGHTS_0']
assert main_prim_n['attributes']['JOINTS_0'] == prim_j_idx
assert main_prim_n['attributes']['WEIGHTS_0'] == prim_w_idx

lay_j_u = acc_layout(U['json'], prim_j_idx)
lay_w_u = acc_layout(U['json'], prim_w_idx)

# PR #1 analysis: O vs U
p1_semantic = []
p1_byte_diff = []

u_j_rows = acc_rows(U, prim_j_idx)
u_w_rows = acc_rows(U, prim_w_idx)
o_j_rows = acc_rows(O, prim_j_idx)
o_w_rows = acc_rows(O, prim_w_idx)
for i in range(51924):
    md = max(abs(a - b) for a, b in zip(u_w_rows[i], o_w_rows[i]))
    if u_j_rows[i] != o_j_rows[i] or u_w_rows[i] != o_w_rows[i]:
        p1_byte_diff.append(i)
    if md > 1e-6:
        p1_semantic.append(i)

u_jv_range = (lay_j_u[0], lay_j_u[0] + lay_j_u[2] * lay_j_u[3])
u_wv_range = (lay_w_u[0], lay_w_u[0] + lay_w_u[2] * lay_w_u[3])
def count_diff_bytes(b1, b2, allowed_ranges=()):
    total = 0
    n = len(b1)
    CH = 65536
    for off in range(0, n, CH):
        e = min(n, off + CH)
        if b1[off:e] == b2[off:e]:
            continue
        for p in range(off, e):
            if b1[p] != b2[p]:
                if not any(s <= p < ee for s, ee in allowed_ranges):
                    total += 1
    return total
p1_outside_jw_byte_diffs = count_diff_bytes(U['bin'], O['bin'], [u_jv_range, u_wv_range])
p1_total_byte_diffs = sum(c != d for c, d in zip(U['raw'][::1], O['raw'])) if False else 0
# total changed bytes in whole file = count via zip slices in 64KB chunks
for off in range(0, len(U['raw']), 65536):
    a = U['raw'][off:off+65536]; b = O['raw'][off:off+65536]
    if a != b:
        p1_total_byte_diffs += sum(x != y for x, y in zip(a, b))

# N vs U changed vertices
n_j_rows = acc_rows(N, prim_j_idx)
n_w_rows = acc_rows(N, prim_w_idx)
changed_verts = [i for i in range(51924) if n_j_rows[i] != u_j_rows[i] or n_w_rows[i] != u_w_rows[i]]
changed_set = set(changed_verts)
expected_changed_set = {v['index'] for v in D['vertices']}
p1_sem_set = set(p1_semantic)
p1_byte_set = set(p1_byte_diff)
overlap_p1_sem = sorted(changed_set & p1_sem_set)
overlap_p1_byte = sorted(changed_set & p1_byte_set)
p1_sem_all_equal = all(n_j_rows[i] == u_j_rows[i] and n_w_rows[i] == u_w_rows[i] for i in p1_semantic)
p1_byte_all_equal = all(n_j_rows[i] == u_j_rows[i] and n_w_rows[i] == u_w_rows[i] for i in p1_byte_diff)

# BIN bytes outside J/W ranges unchanged between N and U
prefix_len = len(U['bin'])
bin_diff_outside_jw = count_diff_bytes(N['bin'][:prefix_len], U['bin'][:prefix_len], [u_jv_range, u_wv_range])
bin_appended_extra_bytes = len(N['bin']) - prefix_len

# Per-attribute byte hashes
attr_report = {}
for k, ai in main_prim_u['attributes'].items():
    # check contiguous byte range of accessor in both
    s_u, st_u, es_u, c_u = acc_layout(U['json'], ai)
    s_n, st_n, es_n, c_n = acc_layout(N['json'], main_prim_n['attributes'][k])
    bu_bytes = U['bin'][s_u:s_u + st_u * c_u]
    bn_bytes = N['bin'][s_n:s_n + st_n * c_n]
    attr_report[k] = {
        'accessorIndex': ai,
        'sha256_upstream': sha256(bu_bytes),
        'sha256_new': sha256(bn_bytes),
        'identical': bu_bytes == bn_bytes,
    }
morph_ident = True
morph_sha_mismatch = []
for ti, t in enumerate(main_prim_u.get('targets', [])):
    tn = main_prim_n['targets'][ti]
    for k, ai in t.items():
        s_u, st_u, es_u, c_u = acc_layout(U['json'], ai)
        s_n, st_n, es_n, c_n = acc_layout(N['json'], tn[k])
        if U['bin'][s_u:s_u + st_u * c_u] != N['bin'][s_n:s_n + st_n * c_n]:
            morph_ident = False
            morph_sha_mismatch.append(f'{ti}:{k}')

# Also mesh 0 attributes & indices & all images/textures bufferViews
mesh0_ident = True
non_jw_main_attrs = [ai for k, ai in main_prim_u['attributes'].items() if k not in ('JOINTS_0', 'WEIGHTS_0')]
for ai in non_jw_main_attrs + [main_prim_u['indices']] + [v for t in main_prim_u['targets'] for v in t.values()] + list(U['json']['meshes'][0]['primitives'][0]['attributes'].values()) + [U['json']['meshes'][0]['primitives'][0]['indices']]:
    s_u, st_u, es_u, c_u = acc_layout(U['json'], ai)
    s_n, st_n, es_n, c_n = acc_layout(N['json'], ai)
    if U['bin'][s_u:s_u + st_u * c_u] != N['bin'][s_n:s_n + st_n * c_n]:
        mesh0_ident = False

# IBM byte checks
u_ibm_acc = U['json']['skins'][0]['inverseBindMatrices']
n_ibm_acc = N['json']['skins'][0]['inverseBindMatrices']
u_ib_start = acc_layout(U['json'], u_ibm_acc)[0]
n_ib_start = acc_layout(N['json'], n_ibm_acc)[0]
u_ibm_bytes = U['bin'][u_ib_start:u_ib_start + 22 * 64]
n_ibm_first22 = N['bin'][n_ib_start:n_ib_start + 22 * 64]
n_ibm_last30 = N['bin'][n_ib_start + 22 * 64:n_ib_start + 52 * 64]

# Compare last 30 with office via D['fingerNodes'] float32 pack
office_ibm_expected = b''.join(struct.pack('<16f', *fn['ibm']) for fn in D['fingerNodes'])
finger_ibms_match_source = (n_ibm_last30 == office_ibm_expected)

# Node / hierarchy checks
ju, jn = U['json'], N['json']
left_hand_idx = ju['extensions']['VRMC_vrm']['humanoid']['humanBones']['leftHand']['node']
right_hand_idx = ju['extensions']['VRMC_vrm']['humanoid']['humanBones']['rightHand']['node']
unchanged_orig_nodes = []
for i in range(24):
    if i in (left_hand_idx, right_hand_idx):
        u_clean = {k: v for k, v in ju['nodes'][i].items() if k != 'children'}
        n_clean = {k: v for k, v in jn['nodes'][i].items() if k != 'children'}
        unchanged_orig_nodes.append(u_clean == n_clean)
    else:
        unchanged_orig_nodes.append(jn['nodes'][i] == ju['nodes'][i])

new_finger_node_indices = jn['skins'][0]['joints'][22:]
finger_subtree_ok = all(24 <= ni < 54 for ni in new_finger_node_indices) and len(set(new_finger_node_indices)) == 30
left_child_names = [jn['nodes'][c]['name'] for c in jn['nodes'][left_hand_idx].get('children', [])]
right_child_names = [jn['nodes'][c]['name'] for c in jn['nodes'][right_hand_idx].get('children', [])]

# Skirt check: no SkirtLap/SkirtHem nodes or joints
skirt_node_present = any(n.get('name') in ('SkirtLap', 'SkirtHem') for n in jn['nodes'])
skirt_joint_present = any(jn['nodes'][ni].get('name') in ('SkirtLap', 'SkirtHem') for ni in jn['skins'][0]['joints'])

# Weight validity across all 51924 vertices + region statistics
up_names = [ju['nodes'][ni]['name'] for ni in ju['skins'][0]['joints']]
pos_u = acc_rows(U, main_prim_u['attributes']['POSITION'])
max_sum_err_all = 0.0
nan_count = 0
out_of_range_joint = 0
dup_pos_slot = 0
non_hand_fore_arm_dom = 0
w_hand_vals = []
w_fore_vals = []
w_uarm_max = 0.0
w_other_max = 0.0
lower_body_or_upper_arm_changed = 0
dom_dist = Counter()
xs_l, ys_l, zs_l, xs_r, ys_r, zs_r = [], [], [], [], [], []

finger_set = changed_set
for i in range(51924):
    jj = n_j_rows[i]
    ww = n_w_rows[i]
    if any(math.isnan(w) or math.isinf(w) for w in ww): nan_count += 1
    max_sum_err_all = max(max_sum_err_all, abs(sum(ww) - 1.0))
    if any(j < 0 or j > 51 for j in jj): out_of_range_joint += 1
    pos_j = [jj[k] for k in range(4) if ww[k] > 0]
    if len(set(pos_j)) != len(pos_j): dup_pos_slot += 1
    if i in finger_set:
        d_up = {up_names[u_j_rows[i][k]]: u_w_rows[i][k] for k in range(4) if u_w_rows[i][k] > 0}
        wh = d_up.get('mixamorig:LeftHand', 0.0) + d_up.get('mixamorig:RightHand', 0.0)
        wf = d_up.get('mixamorig:LeftForeArm', 0.0) + d_up.get('mixamorig:RightForeArm', 0.0)
        wu = d_up.get('mixamorig:LeftArm', 0.0) + d_up.get('mixamorig:RightArm', 0.0)
        wo = sum(v for k, v in d_up.items() if k not in ('mixamorig:LeftHand', 'mixamorig:RightHand', 'mixamorig:LeftForeArm', 'mixamorig:RightForeArm'))
        w_hand_vals.append(wh)
        w_fore_vals.append(wf)
        w_uarm_max = max(w_uarm_max, wu)
        w_other_max = max(w_other_max, wo)
        if wu > 0 or wo > 0: lower_body_or_upper_arm_changed += 1
        dom = max(d_up.items(), key=lambda kv: kv[1])[0]
        dom_dist[dom] += 1
        x, y, z = pos_u[i]
        if x > 0: xs_l.append(x); ys_l.append(y); zs_l.append(z)
        else: xs_r.append(x); ys_r.append(y); zs_r.append(z)

# Global JSON fields unchanged
hb_u = ju['extensions']['VRMC_vrm']['humanoid']['humanBones']
hb_n = jn['extensions']['VRMC_vrm']['humanoid']['humanBones']
orig_hb_unchanged = all(hb_n[k] == v for k, v in hb_u.items())
new_hb_keys = sorted(set(hb_n) - set(hb_u))
new_hb_nodes_valid = all(
    isinstance(hb_n[k].get('node'), int) and 24 <= hb_n[k]['node'] < 54 and jn['nodes'][hb_n[k]['node']]['name'] == 'mixamorig:' + k[0].upper() + k[1:]
    for k in new_hb_keys
) and len(new_hb_keys) == 30
vrm_ext_unchanged = all(ju['extensions']['VRMC_vrm'].get(k) == jn['extensions']['VRMC_vrm'].get(k) for k in ju['extensions']['VRMC_vrm'] if k != 'humanoid') and ju['extensions']['VRMC_vrm']['humanoid'].get('humanBones') is not None and {k: v for k, v in ju['extensions']['VRMC_vrm']['humanoid'].items() if k != 'humanBones'} == {k: v for k, v in jn['extensions']['VRMC_vrm']['humanoid'].items() if k != 'humanBones'}

top_keys_unchanged = {}
for k in set(ju) | set(jn):
    if k in ('nodes', 'skins', 'accessors', 'bufferViews', 'extensions', 'buffers'):
        continue
    top_keys_unchanged[k] = (ju.get(k) == jn.get(k))
top_keys_unchanged['materials'] = ju.get('materials') == jn.get('materials')
top_keys_unchanged['textures'] = ju.get('textures') == jn.get('textures')
top_keys_unchanged['images'] = ju.get('images') == jn.get('images')

accessors_unchanged = all(ju['accessors'][i] == jn['accessors'][i] for i in range(len(ju['accessors'])))
bufferViews_unchanged = all(ju['bufferViews'][i] == jn['bufferViews'][i] for i in range(len(ju['bufferViews'])))

# Expression count
expr_count = len(ju['extensions']['VRMC_vrm']['expressions'].get('preset', {})) + len(ju['extensions']['VRMC_vrm']['expressions'].get('custom', {}))

report = {
    'base_upstream': {
        'sha256': U['sha256'],
        'size': U['size'],
        'orig_pre_pr1_sha256': O['sha256'],
        'orig_pre_pr1_size': O['size'],
        'json_identical_to_orig': ju == O['json'],
        'p1_total_changed_file_bytes': p1_total_byte_diffs,
        'p1_bin_bytes_changed_outside_JOINTS0_WEIGHTS0': p1_outside_jw_byte_diffs,
        'p1_semantic_changed_vertices_count': len(p1_semantic),
        'p1_byte_diff_vertices_count': len(p1_byte_diff),
        'p1_semantic_threshold': 'max per-component weight delta > 1e-6',
        'p1_changed_verts_sha256': sha256(json.dumps(p1_semantic).encode()),
        'p1_changed_verts_indices': p1_semantic,
    },
    'new_model': {
        'sha256': N['sha256'],
        'size': N['size'],
        'size_delta_vs_upstream': N['size'] - U['size'],
        'nodes_count': len(jn['nodes']),
        'humanBones_count': len(hb_n),
        'skin_joints_count': len(jn['skins'][0]['joints']),
        'inverseBindMatrices_count': jn['accessors'][n_ibm_acc]['count'],
        'expression_preset_count': len(ju['extensions']['VRMC_vrm']['expressions'].get('preset', {})),
        'expression_custom_count': len(ju['extensions']['VRMC_vrm']['expressions'].get('custom', {})),
        'expression_total_count': expr_count,
    },
    'geometry_material_texture_preservation': {
        'all_non_JW_bin_prefix_bytes_identical': bin_diff_outside_jw == 0,
        'non_JW_bin_prefix_diff_bytes_count': bin_diff_outside_jw,
        'appended_bin_bytes_count': bin_appended_extra_bytes,
        'attributes': attr_report,
        'morph_targets_all_identical': morph_ident,
        'morph_target_mismatches': morph_sha_mismatch,
        'indices_and_mesh0_identical': mesh0_ident,
        'top_level_json_fields_unchanged': top_keys_unchanged,
        'original_55_accessors_unchanged': accessors_unchanged,
        'original_56_bufferViews_unchanged': bufferViews_unchanged,
        'accessors_total_new': len(jn['accessors']),
        'bufferViews_total_new': len(jn['bufferViews']),
        'vrm_extension_non_humanBones_unchanged': vrm_ext_unchanged,
        'original_22_humanBones_unchanged': orig_hb_unchanged,
        'new_30_humanBones_node_indices_valid_and_names_match': new_hb_nodes_valid,
        'new_30_humanBone_keys': new_hb_keys,
    },
    'bone_hierarchy_and_ibm': {
        'orig_nodes_0_to_23_preserved_except_hand_children_append': all(unchanged_orig_nodes),
        'leftHand_node_index': left_hand_idx,
        'leftHand_children_names': left_child_names,
        'rightHand_node_index': right_hand_idx,
        'rightHand_children_names': right_child_names,
        'new_finger_node_indices_in_skin_joints_22_to_51': new_finger_node_indices,
        'first_22_skin_joints_identical': jn['skins'][0]['joints'][:22] == ju['skins'][0]['joints'],
        'skin_joints_are_new_node_indices_appended': sorted(jn['skins'][0]['joints'][22:]) == list(range(24, 54)),
        'skirt_nodes_present': skirt_node_present,
        'skirt_joints_present': skirt_joint_present,
        'first_22_IBM_bytes_identical': u_ibm_bytes == n_ibm_first22,
        'last_30_IBM_match_source_finger_rig': finger_ibms_match_source,
        'new_IBM_accessor_index': n_ibm_acc,
        'new_IBM_bufferView_index': jn['accessors'][n_ibm_acc]['bufferView'],
    },
    'weights_regression': {
        'changed_vertices_total': len(changed_verts),
        'changed_vertices_exactly_expected_set': changed_set == expected_changed_set,
        'expected_changed_vertices_count': len(expected_changed_set),
        'non_changed_vertices_count': 51924 - len(changed_verts),
        'non_changed_vertices_JOINTS0_WEIGHTS0_100pct_byte_identical': all(n_j_rows[i] == u_j_rows[i] and n_w_rows[i] == u_w_rows[i] for i in range(51924) if i not in changed_set),
        'P1_semantic_624_overlap_with_changed': len(overlap_p1_sem),
        'P1_semantic_624_weights_100pct_unchanged': p1_sem_all_equal and len(overlap_p1_sem) == 0,
        'P1_byte_diff_1178_overlap_with_changed': len(overlap_p1_byte),
        'P1_byte_diff_1178_weights_100pct_unchanged': p1_byte_all_equal and len(overlap_p1_byte) == 0,
        'skirt_lower_body_weights_changed_vertices_count': sum(1 for i in range(51924) if (n_j_rows[i] != u_j_rows[i] or n_w_rows[i] != u_w_rows[i]) and (any(up_names[u_j_rows[i][k]] in ('mixamorig:Hips','mixamorig:Spine','mixamorig:Spine1','mixamorig:Spine2','mixamorig:LeftUpLeg','mixamorig:RightUpLeg','mixamorig:LeftLeg','mixamorig:RightLeg','mixamorig:LeftFoot','mixamorig:RightFoot') and u_w_rows[i][k] > 0 for k in range(4)))),
        'changed_verts_with_any_non_forearm_hand_bone_weight_in_upstream': lower_body_or_upper_arm_changed,
        'changed_verts_upstream_weight_stats': {
            'dominant_bone_distribution': dict(dom_dist),
            'Hand_weight_min_max_mean': [min(w_hand_vals), max(w_hand_vals), sum(w_hand_vals) / len(w_hand_vals)],
            'ForeArm_weight_max': max(w_fore_vals),
            'ForeArm_weight_positive_count': sum(1 for w in w_fore_vals if w > 0),
            'UpperArm_weight_max': w_uarm_max,
            'non_arm_hand_forearm_weight_max': w_other_max,
        },
        'changed_verts_bbox_left_hand_positive_x': {
            'x': [min(xs_l), max(xs_l)], 'y': [min(ys_l), max(ys_l)], 'z': [min(zs_l), max(zs_l)], 'count': len(xs_l),
        },
        'changed_verts_bbox_right_hand_negative_x': {
            'x': [min(xs_r), max(xs_r)], 'y': [min(ys_r), max(ys_r)], 'z': [min(zs_r), max(zs_r)], 'count': len(xs_r),
        },
        'all_vertices_weight_sum_max_abs_error_vs_1': max_sum_err_all,
        'all_vertices_NaN_or_Inf_count': nan_count,
        'all_vertices_JOINTS0_out_of_0_51_count': out_of_range_joint,
        'all_vertices_duplicate_positive_joint_slot_count': dup_pos_slot,
    },
}

# Hard assertions
checks_true = [
    report['base_upstream']['json_identical_to_orig'],
    p1_outside_jw_byte_diffs == 0,
    len(p1_semantic) == 624,
    report['geometry_material_texture_preservation']['all_non_JW_bin_prefix_bytes_identical'],
    all(attr_report[k]['identical'] for k in attr_report if k not in ('JOINTS_0', 'WEIGHTS_0')),
    morph_ident, mesh0_ident, accessors_unchanged, bufferViews_unchanged,
    all(top_keys_unchanged.values()), vrm_ext_unchanged, orig_hb_unchanged, new_hb_nodes_valid,
    all(unchanged_orig_nodes), finger_subtree_ok,
    report['bone_hierarchy_and_ibm']['first_22_skin_joints_identical'],
    report['bone_hierarchy_and_ibm']['skin_joints_are_new_node_indices_appended'],
    not skirt_node_present and not skirt_joint_present,
    report['bone_hierarchy_and_ibm']['first_22_IBM_bytes_identical'],
    finger_ibms_match_source,
    changed_set == expected_changed_set and len(changed_verts) == len(expected_changed_set),
    len(overlap_p1_sem) == 0 and p1_sem_all_equal,
    len(overlap_p1_byte) == 0 and p1_byte_all_equal,
    lower_body_or_upper_arm_changed == 0,
    report['weights_regression']['skirt_lower_body_weights_changed_vertices_count'] == 0,
    w_uarm_max == 0.0 and w_other_max == 0.0,
    max_sum_err_all < 1e-5 and nan_count == 0 and out_of_range_joint == 0 and dup_pos_slot == 0,
]
report['all_byte_level_checks_passed'] = all(checks_true)
open(report_path, 'w', encoding='utf-8').write(json.dumps(report, ensure_ascii=False, indent=2))
print('ALL_BYTE_LEVEL_CHECKS_PASSED =', report['all_byte_level_checks_passed'])
if not report['all_byte_level_checks_passed']:
    for k, v in report.items():
        if isinstance(v, dict):
            for kk, vv in v.items():
                if vv is None:
                    print('FAILED(None):', k, kk, vv)
    print('attr identical false:', [k for k in attr_report if not attr_report[k]['identical']])
    sys.exit(1)
