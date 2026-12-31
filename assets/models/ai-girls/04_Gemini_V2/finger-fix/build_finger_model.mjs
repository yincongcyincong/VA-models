#!/usr/bin/env node
/**
 * Incrementally add 30 finger human bones (VRM 1.0) to 04_Gemini_V2 model.vrm.
 *
 * Usage:
 *   node build_finger_model.mjs <base-model.vrm> <finger-rig-data.json> <out.vrm> [--skip-base-check]
 *
 * Pure Node.js (no external packages). Deterministic output. Preserves:
 *  - All original node indices (0..23) and TRS; leftHand/rightHand only append children;
 *  - Original 22 skin.joints slots and first 22 IBMs byte-for-byte (new IBMs appended as a new accessor);
 *  - Original JOINTS_0 / WEIGHTS_0 accessors and bufferViews (in-place overwrite ONLY on
 *    the pure finger-region vertices listed in finger-rig-data.json);
 *  - All geometry, morph targets, UVs, colors, materials, textures, expressions, VRM meta, and non-finger weights.
 */
import fs from 'node:fs';
import crypto from 'node:crypto';

const args = process.argv.slice(2).filter(a => a !== '--skip-base-check');
const skipBaseCheck = process.argv.includes('--skip-base-check');
if (args.length !== 3) {
  console.error('Usage: node build_finger_model.mjs <base-model.vrm> <finger-rig-data.json> <out.vrm> [--skip-base-check]');
  process.exit(2);
}
const [basePath, dataPath, outPath] = args;
const baseBuf = fs.readFileSync(basePath);
const data = JSON.parse(fs.readFileSync(dataPath, 'utf8'));

const baseSha = crypto.createHash('sha256').update(baseBuf).digest('hex');
if (!skipBaseCheck && data.baseModelSha256 && baseSha !== data.baseModelSha256) {
  throw new Error(`Base model SHA-256 mismatch: got ${baseSha}, expected ${data.baseModelSha256}`);
}

// Parse GLB chunks
if (baseBuf.readUInt32LE(0) !== 0x46546C67) throw new Error('Not a GLB file');
if (baseBuf.readUInt32LE(4) !== 2) throw new Error('GLB version must be 2');
let off = 12;
let json = null;
let bin = null;
while (off < baseBuf.length) {
  const clen = baseBuf.readUInt32LE(off);
  const ctype = baseBuf.readUInt32LE(off + 4);
  if (ctype === 0x4E4F534A) json = JSON.parse(baseBuf.subarray(off + 8, off + 8 + clen).toString('utf8'));
  else if (ctype === 0x004E4942) bin = Buffer.from(baseBuf.subarray(off + 8, off + 8 + clen));
  off += 8 + clen;
}
if (!json || !bin) throw new Error('Missing JSON or BIN chunk');

const skin = json.skins[0];
if (!skin) throw new Error('No skin[0]');
const origSkinJoints = skin.joints.slice();
const origJointCount = origSkinJoints.length;
const origNodeCount = json.nodes.length;
const newJointCount = data.fingerNodes.length;
const totalJointCount = origJointCount + newJointCount;

// Locate main skinned primitive (by POSITION vertex count on skin 0, fallback any skin)
const candidates = [];
json.nodes.forEach(n => {
  if (n.skin !== undefined && n.mesh !== undefined) {
    for (const pr of json.meshes[n.mesh].primitives) candidates.push(pr);
  }
});
const prim = candidates.find(p =>
  p.attributes.JOINTS_0 !== undefined &&
  p.attributes.WEIGHTS_0 !== undefined &&
  json.accessors[p.attributes.POSITION].count === data.meshVertexCount);
if (!prim) throw new Error('Main skinned primitive not found');
const accJ = json.accessors[prim.attributes.JOINTS_0];
const accW = json.accessors[prim.attributes.WEIGHTS_0];
if (accJ.componentType !== 5121 || accJ.type !== 'VEC4' || accW.componentType !== 5126 || accW.type !== 'VEC4') {
  throw new Error(`Unexpected JOINTS_0/WEIGHTS_0 format: ${accJ.componentType}/${accJ.type}, ${accW.componentType}/${accW.type}`);
}
function accByteLayout(a) {
  const bv = json.bufferViews[a.bufferView];
  const elemSize = a.type === 'VEC4' ? (a.componentType === 5121 ? 4 : 16) : (a.type === 'MAT4' ? 64 : 0);
  return { base: (bv.byteOffset || 0) + (a.byteOffset || 0), stride: bv.byteStride || elemSize, elemSize, count: a.count };
}
const layJ = accByteLayout(accJ);
const layW = accByteLayout(accW);

// 1. Append 30 finger nodes at the end of nodes[] (indices 24..53 for Gemini)
const nameToOrigNodeIdx = new Map();
json.nodes.forEach((n, i) => { if (n.name) nameToOrigNodeIdx.set(n.name, i); });
const nameToNewNodeIdx = new Map();
for (const fn of data.fingerNodes) {
  if (nameToOrigNodeIdx.has(fn.nodeName) || nameToNewNodeIdx.has(fn.nodeName)) {
    throw new Error(`Duplicate node name: ${fn.nodeName}`);
  }
  const nodeObj = {
    name: fn.nodeName,
    translation: fn.translation.slice(),
    rotation: fn.rotation.slice(),
  };
  nameToNewNodeIdx.set(fn.nodeName, json.nodes.length);
  json.nodes.push(nodeObj);
}
function resolveNodeIdx(nm) {
  if (nameToNewNodeIdx.has(nm)) return nameToNewNodeIdx.get(nm);
  if (nameToOrigNodeIdx.has(nm)) return nameToOrigNodeIdx.get(nm);
  throw new Error(`Unknown parent/child node name: ${nm}`);
}
data.fingerNodes.forEach((fn) => {
  const idx = nameToNewNodeIdx.get(fn.nodeName);
  const parentIdx = resolveNodeIdx(fn.parentNodeName);
  const children = fn.childNodeNames.map(nm => resolveNodeIdx(nm));
  if (parentIdx === idx) throw new Error('Self parent');
  if (children.length) json.nodes[idx].children = children;
});

// 2. Append finger roots to leftHand/rightHand children (keep original children first)
const hb = json.extensions.VRMC_vrm.humanoid.humanBones;
for (const side of ['left', 'right']) {
  const hp = data.handParents[side];
  const hIdx = hb[hp.humanBone].node;
  if (json.nodes[hIdx].name !== hp.nodeName) throw new Error(`Hand node name mismatch for ${hp.humanBone}`);
  const existing = json.nodes[hIdx].children ? json.nodes[hIdx].children.slice() : [];
  json.nodes[hIdx].children = [...existing, ...hp.childNodeNames.map(nm => resolveNodeIdx(nm))];
}

// 3. Append 30 finger joints to skin.joints (original 22 slots unchanged)
skin.joints = [...origSkinJoints, ...data.fingerNodes.map(fn => nameToNewNodeIdx.get(fn.nodeName))];
if (skin.joints.length !== totalJointCount) throw new Error(`Expected ${totalJointCount} skin joints, got ${skin.joints.length}`);

// 4. Append new IBM bufferView + accessor (52 matrices), first 22 copied byte-for-byte
const origIbmAcc = json.accessors[skin.inverseBindMatrices];
const origIbmBv = json.bufferViews[origIbmAcc.bufferView];
const origIbmStart = (origIbmBv.byteOffset || 0) + (origIbmAcc.byteOffset || 0);
const origIbmStride = origIbmBv.byteStride || 64;
if (origIbmAcc.componentType !== 5126 || origIbmAcc.type !== 'MAT4' || origIbmAcc.count !== origJointCount) {
  throw new Error('Unexpected original IBM accessor');
}
const ibmBuf = Buffer.alloc(totalJointCount * 64);
for (let s = 0; s < origJointCount; s++) {
  bin.copy(ibmBuf, s * 64, origIbmStart + s * origIbmStride, origIbmStart + s * origIbmStride + 64);
}
data.fingerNodes.forEach((fn, i) => {
  if (fn.ibm.length !== 16) throw new Error('Bad IBM length');
  for (let k = 0; k < 16; k++) ibmBuf.writeFloatLE(fn.ibm[k], (origJointCount + i) * 64 + k * 4);
});
const padIbm = (4 - (bin.length % 4)) % 4;
if (padIbm) bin = Buffer.concat([bin, Buffer.alloc(padIbm, 0)]);
const ibmOffset = bin.length;
bin = Buffer.concat([bin, ibmBuf]);
const newBvIdx = json.bufferViews.length;
json.bufferViews.push({ buffer: 0, byteOffset: ibmOffset, byteLength: ibmBuf.length });
const newAccIdx = json.accessors.length;
json.accessors.push({ bufferView: newBvIdx, componentType: 5126, count: totalJointCount, type: 'MAT4' });
skin.inverseBindMatrices = newAccIdx;

// 5. In-place overwrite JOINTS_0 / WEIGHTS_0 only on listed finger vertices
const jointSlotByNodeName = new Map();
skin.joints.forEach((ni, slot) => jointSlotByNodeName.set(json.nodes[ni].name, slot));
for (const v of data.vertices) {
  if (v.index < 0 || v.index >= data.meshVertexCount) throw new Error(`Bad vertex index ${v.index}`);
  if (v.jointNames.length !== 4 || v.weights.length !== 4) throw new Error('Expected VEC4');
  const sum = v.weights.reduce((a, b) => a + b, 0);
  if (!v.weights.every(w => Number.isFinite(w) && w >= 0) || Math.abs(sum - 1) > 1e-5) {
    throw new Error(`Invalid weights at vertex ${v.index}: sum=${sum}`);
  }
  const jp = layJ.base + v.index * layJ.stride;
  const wp = layW.base + v.index * layW.stride;
  for (let k = 0; k < 4; k++) {
    const slot = jointSlotByNodeName.get(v.jointNames[k]);
    if (slot === undefined || slot < 0 || slot >= totalJointCount) {
      throw new Error(`Joint ${v.jointNames[k]} is not in skin.joints (slot=${slot})`);
    }
    const w = v.weights[k];
    bin.writeUInt8(slot, jp + k);
    bin.writeFloatLE(w, wp + k * 4);
  }
}

// 6. Add 30 humanBones entries (VRM 1.0 keys), keeping original 22 untouched
for (const fn of data.fingerNodes) {
  if (hb[fn.humanBone]) throw new Error(`humanBone already exists: ${fn.humanBone}`);
  const ni = nameToNewNodeIdx.get(fn.nodeName);
  if (!Number.isInteger(ni) || ni < origNodeCount || ni >= json.nodes.length) throw new Error(`Invalid node index for ${fn.nodeName}: ${ni}`);
  hb[fn.humanBone] = { node: ni };
}
for (const [k, v] of Object.entries(hb)) {
  if (!v || !Number.isInteger(v.node) || v.node < 0 || v.node >= json.nodes.length) throw new Error(`Invalid humanBone node for ${k}: ${JSON.stringify(v)}`);
}
for (const ni of skin.joints) {
  if (!Number.isInteger(ni) || ni < 0 || ni >= json.nodes.length) throw new Error(`Invalid skin.joints entry: ${ni}`);
}

// 7. Pack GLB
json.buffers[0].byteLength = bin.length;
let jsonBuf = Buffer.from(JSON.stringify(json), 'utf8');
const jsonPad = (4 - (jsonBuf.length % 4)) % 4;
if (jsonPad) jsonBuf = Buffer.concat([jsonBuf, Buffer.alloc(jsonPad, 0x20)]);
const binPad = (4 - (bin.length % 4)) % 4;
const binOut = binPad ? Buffer.concat([bin, Buffer.alloc(binPad, 0)]) : bin;

const total = 12 + 8 + jsonBuf.length + 8 + binOut.length;
const out = Buffer.alloc(total);
out.writeUInt32LE(0x46546C67, 0);
out.writeUInt32LE(2, 4);
out.writeUInt32LE(total, 8);
out.writeUInt32LE(jsonBuf.length, 12);
out.writeUInt32LE(0x4E4F534A, 16);
jsonBuf.copy(out, 20);
const bh = 20 + jsonBuf.length;
out.writeUInt32LE(binOut.length, bh);
out.writeUInt32LE(0x004E4942, bh + 4);
binOut.copy(out, bh + 8);

fs.writeFileSync(outPath, out);
const outSha = crypto.createHash('sha256').update(out).digest('hex');
console.log(JSON.stringify({ outPath, size: out.length, sha256: outSha, nodes: json.nodes.length, humanBones: Object.keys(hb).length, skinJoints: skin.joints.length, modifiedVertices: data.vertices.length }, null, 2));
