import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin } from '@pixiv/three-vrm';
import { createHandGestures } from './va/hand-gestures.js';

const W = window.innerWidth || 960;
const H = window.innerHeight || 720;

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(1);
renderer.setSize(W, H, false);
renderer.setClearColor(0xeef1f6, 1);
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xeef1f6);
scene.add(new THREE.HemisphereLight(0xfff1db, 0xb5a5ce, 1.15));
const key = new THREE.DirectionalLight(0xfff2da, 1.05);
key.position.set(1.2, 3.2, 4.5);
scene.add(key);
const fill = new THREE.DirectionalLight(0xffffff, 0.4);
fill.position.set(-3, 1, 3);
scene.add(fill);
const rim = new THREE.DirectionalLight(0xffb693, 0.65);
rim.position.set(-2, 2.5, -3);
scene.add(rim);

const camera = new THREE.PerspectiveCamera(28, W / H, 0.005, 50);
camera.up.set(0, 1, 0);

const S = {};
let rigData = null;
let presets = null;
let fingerIndicesLeft = [];
let fingerIndicesRight = [];
let fingerIndicesAll = [];

const ORIG22 = [
  'chest', 'head', 'hips', 'leftFoot', 'leftHand', 'leftLowerArm', 'leftLowerLeg', 'leftShoulder',
  'leftToes', 'leftUpperArm', 'leftUpperLeg', 'neck', 'rightFoot', 'rightHand', 'rightLowerArm',
  'rightLowerLeg', 'rightShoulder', 'rightToes', 'rightUpperArm', 'rightUpperLeg', 'spine', 'upperChest',
];
const FINGER30 = [];
for (const sd of ['left', 'right']) {
  for (const f of ['Thumb', 'Index', 'Middle', 'Ring', 'Little']) {
    const parts = f === 'Thumb' ? ['Metacarpal', 'Proximal', 'Distal'] : ['Proximal', 'Intermediate', 'Distal'];
    for (const p of parts) FINGER30.push(sd + f + p);
  }
}

async function loadOne(url, name) {
  const warns = [], errs = [];
  const ow = console.warn, oe = console.error;
  console.warn = (...a) => { warns.push(a.map(String).join(' ')); ow.apply(console, a); };
  console.error = (...a) => { errs.push(a.map(String).join(' ')); oe.apply(console, a); };
  try {
    const ab = await (await fetch(url)).arrayBuffer();
    const loader = new GLTFLoader();
    loader.register(p => new VRMLoaderPlugin(p));
    const gltf = await loader.parseAsync(ab, '');
    const vrm = gltf.userData.vrm;
    // Capture exact raw local TRS as authored in GLB (before humanoid normalization touches anything)
    const rawSnapshot = [];
    vrm.scene.traverse(n => {
      rawSnapshot.push({ node: n, p: n.position.clone(), q: n.quaternion.clone(), s: n.scale.clone() });
    });
    const root = new THREE.Group();
    root.name = name + '_wrapper';
    root.add(vrm.scene);
    vrm.scene.traverse(n => { if (n.isMesh || n.isSkinnedMesh) n.frustumCulled = false; });
    root.updateMatrixWorld(true);
    let mainMesh = null;
    vrm.scene.traverse(n => { if (n.isSkinnedMesh && n.geometry.attributes.position.count === 51924) mainMesh = n; });
    return { vrm, root, mainMesh, rawSnapshot, loadWarnings: warns, loadErrors: errs, name };
  } finally {
    console.warn = ow;
    console.error = oe;
  }
}

function syncRaw(entry) {
  entry.root.updateMatrixWorld(true);
  entry.vrm.scene.traverse(n => { if (n.isSkinnedMesh && n.skeleton) n.skeleton.update(); });
}

function resetRaw(entry) {
  entry.vrm.expressionManager.resetValues();
  for (const s of entry.rawSnapshot) {
    s.node.position.copy(s.p);
    s.node.quaternion.copy(s.q);
    s.node.scale.copy(s.s);
  }
  entry.vrm.expressionManager.update();
  syncRaw(entry);
}

function cpuSkin(entry) {
  const m = entry.mainMesh;
  m.skeleton.update();
  const pos = m.geometry.attributes.position;
  const out = new Float32Array(pos.count * 3);
  const v = new THREE.Vector3();
  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i);
    m.applyBoneTransform(i, v);
    out[i * 3] = v.x; out[i * 3 + 1] = v.y; out[i * 3 + 2] = v.z;
  }
  return out;
}

function triStretch915(entry, after) {
  const m = entry.mainMesh;
  const idx = m.geometry.index.array;
  const rest = m.geometry.attributes.position.array;
  const fset = new Set(fingerIndicesAll);
  let maxS = 1, sumS = 0, n = 0;
  for (let t = 0; t < idx.length; t += 3) {
    const a = idx[t], b = idx[t + 1], c = idx[t + 2];
    if (!(fset.has(a) && fset.has(b) && fset.has(c))) continue;
    for (const [p, q] of [[a, b], [b, c], [c, a]]) {
      const l0 = Math.hypot(rest[p*3]-rest[q*3], rest[p*3+1]-rest[q*3+1], rest[p*3+2]-rest[q*3+2]);
      if (l0 < 1e-6) continue;
      const l1 = Math.hypot(after[p*3]-after[q*3], after[p*3+1]-after[q*3+1], after[p*3+2]-after[q*3+2]);
      const r = l1 / l0;
      const sr = Math.max(r, 1 / r);
      maxS = Math.max(maxS, sr);
      sumS += sr; n++;
    }
  }
  return { maxEdgeStretchRatio: +maxS.toFixed(3), meanEdgeStretchRatio: +(sumS / Math.max(1, n)).toFixed(4), edgeCount: n };
}

function makeRigAndFindFinger(vrm) {
  const hm = {
    head: 'head', chest: 'chest', torso: 'spine', hips: 'hips', rightArm: 'rightUpperArm', leftArm: 'leftUpperArm',
    rightElbow: 'rightLowerArm', leftElbow: 'leftLowerArm', rightWrist: 'rightHand', leftWrist: 'leftHand',
    rightLeg: 'rightUpperLeg', leftLeg: 'leftUpperLeg', rightKnee: 'rightLowerLeg', leftKnee: 'leftLowerLeg',
    rightFoot: 'rightFoot', leftFoot: 'leftFoot',
  };
  const rig = Object.fromEntries(Object.entries(hm).map(([k, n]) => [k, vrm.humanoid.getNormalizedBoneNode(n)]));
  for (const s of ['right', 'left']) rig[s + 'Shoulder'] = vrm.humanoid.getNormalizedBoneNode(s + 'Shoulder');
  // Exact findFinger from VA desktop/avatar.js lines 210-212 (VRM branch)
  const findFinger = (side, finger, segment = 'Proximal') => vrm?.humanoid?.getNormalizedBoneNode(side + finger[0].toUpperCase() + finger.slice(1) + segment);
  return { rig, findFinger };
}

function applyVA(entry, settings, elapsed, strength, duration) {
  resetRaw(entry);
  // Restore normalized pose to match raw rest, then allow VA (which uses normalized bones) to drive them
  entry.vrm.humanoid.autoUpdateHumanBones = true;
  entry.vrm.humanoid.resetNormalizedPose();
  entry.vrm.update(0);
  syncRaw(entry);
  const { rig, findFinger } = makeRigAndFindFinger(entry.vrm);
  const hg = createHandGestures(rig, entry.root, findFinger);
  entry.root.updateMatrixWorld(true);
  hg.apply(settings, elapsed, strength, duration);
  // Same end-of-frame call as VA desktop/avatar.js: vrm.update(dt)
  entry.vrm.update(0.016);
  syncRaw(entry);
  return hg;
}

// Compute palm normal (pointing toward palm/thumb side) for each hand from current raw bone positions
function computePalmFrameWorld(vrm, side) {
  const rb = n => vrm.humanoid.getRawBoneNode(side + n);
  const pHand = rb('Hand').getWorldPosition(new THREE.Vector3());
  const pMid = rb('MiddleProximal').getWorldPosition(new THREE.Vector3());
  const pIdx = rb('IndexProximal').getWorldPosition(new THREE.Vector3());
  const pLit = rb('LittleProximal').getWorldPosition(new THREE.Vector3());
  const pThumbP = rb('ThumbProximal').getWorldPosition(new THREE.Vector3());
  const fDir = pMid.clone().sub(pHand).normalize();
  const knDir = pIdx.clone().sub(pLit).normalize();
  let palmN = new THREE.Vector3().crossVectors(fDir, knDir).normalize();
  if (palmN.dot(pThumbP.clone().sub(pMid)) < 0) palmN.negate();
  return { fDir, palmN };
}

// Rotate raw hand in world space so palm normal aligns to targetPalmDirWorld
function rotateHandPalmToward(entry, side, targetPalmDirWorld) {
  const vrm = entry.vrm;
  vrm.humanoid.autoUpdateHumanBones = false;
  const hRaw = vrm.humanoid.getRawBoneNode(side + 'Hand');
  const frame = computePalmFrameWorld(vrm, side);
  const q = new THREE.Quaternion().setFromUnitVectors(frame.palmN.clone().normalize(), targetPalmDirWorld.clone().normalize());
  // convert world pre-multiplication into parent-local premultiply
  const qParentInv = hRaw.parent.getWorldQuaternion(new THREE.Quaternion()).invert();
  const qLocalDelta = qParentInv.clone().multiply(q).multiply(qParentInv.clone().invert());
  hRaw.quaternion.premultiply(qLocalDelta);
  syncRaw(entry);
  // Also align finger direction toward targetFingerDirWorld via rotation around new palm normal
  const frame2 = computePalmFrameWorld(vrm, side);
  return frame2;
}

function aimFingerDirection(entry, side, targetFingerDirWorld) {
  const hRaw = entry.vrm.humanoid.getRawBoneNode(side + 'Hand');
  const frame = computePalmFrameWorld(entry.vrm, side);
  // rotate fDir around palmN toward targetFingerDir (project target perpendicular to palmN)
  const tgt = targetFingerDirWorld.clone();
  tgt.addScaledVector(frame.palmN, -tgt.dot(frame.palmN)).normalize();
  const cross = new THREE.Vector3().crossVectors(frame.fDir, tgt);
  const sinA = cross.length();
  const cosA = frame.fDir.dot(tgt);
  let angle = Math.atan2(sinA, cosA);
  if (cross.dot(frame.palmN) < 0) angle = -angle;
  const q = new THREE.Quaternion().setFromAxisAngle(frame.palmN, angle);
  const qParentInv = hRaw.parent.getWorldQuaternion(new THREE.Quaternion()).invert();
  const qLocalDelta = qParentInv.clone().multiply(q).multiply(qParentInv.clone().invert());
  hRaw.quaternion.premultiply(qLocalDelta);
  syncRaw(entry);
}

// Precomputed per-finger rest hinge axis (in world rest) and hand rest world quats
let hingeInfo = null;
function ensureHingeInfo() {
  if (hingeInfo) return hingeInfo;
  resetRaw(S.cand);
  const vrm = S.cand.vrm;
  hingeInfo = { hands: {} };
  for (const side of ['left', 'right']) {
    const hRaw = vrm.humanoid.getRawBoneNode(side + 'Hand');
    const qHandRest = hRaw.getWorldQuaternion(new THREE.Quaternion());
    const frame = computePalmFrameWorld(vrm, side); // palmN points toward palm/thumb side
    const palmN = frame.palmN.clone().normalize();
    const axes = {};
    for (const f of ['Thumb', 'Index', 'Middle', 'Ring', 'Little']) {
      const r0 = vrm.humanoid.getRawBoneNode(`${side}${f}${f === 'Thumb' ? 'Metacarpal' : 'Proximal'}`);
      const r2 = vrm.humanoid.getRawBoneNode(`${side}${f}Distal`);
      const dF = r2.getWorldPosition(new THREE.Vector3()).sub(r0.getWorldPosition(new THREE.Vector3())).normalize();
      let ax = new THREE.Vector3().crossVectors(dF, palmN).normalize();
      // test: rotating dF around ax by +10 deg should move dF toward palmN
      const tv = dF.clone().applyAxisAngle(ax, 0.17);
      if (tv.dot(palmN) < dF.dot(palmN)) ax.negate();
      axes[f] = ax;
    }
    hingeInfo.hands[side] = { qHandRest, axes, palmN: palmN.clone() };
  }
  return hingeInfo;
}

function applyAllFingerFlexion(entry, preset = 'natural') {
  ensureHingeInfo();
  entry.vrm.humanoid.autoUpdateHumanBones = false;
  const ANGLES = preset === 'relaxed'
    ? { Thumb: [14, 22, 16], Index: [22, 32, 20], Middle: [26, 36, 22], Ring: [30, 40, 24], Little: [34, 44, 26] }
    : preset === 'grip'
    ? { Thumb: [26, 38, 30], Index: [42, 58, 38], Middle: [46, 64, 42], Ring: [50, 68, 44], Little: [54, 72, 46] }
    : { Thumb: [16, 24, 18], Index: [30, 42, 26], Middle: [34, 46, 28], Ring: [37, 49, 30], Little: [40, 52, 32] };
  const D2R = Math.PI / 180;
  for (const side of ['left', 'right']) {
    const hi = hingeInfo.hands[side];
    const hRaw = entry.vrm.humanoid.getRawBoneNode(side + 'Hand');
    const qHandCur = hRaw.getWorldQuaternion(new THREE.Quaternion());
    const qHandDelta = qHandCur.clone().multiply(hi.qHandRest.clone().invert());
    for (const f of ['Thumb', 'Index', 'Middle', 'Ring', 'Little']) {
      const segs = f === 'Thumb' ? ['Metacarpal', 'Proximal', 'Distal'] : ['Proximal', 'Intermediate', 'Distal'];
      const axisWNow = hi.axes[f].clone().applyQuaternion(qHandDelta).normalize();
      for (let si = 0; si < 3; si++) {
        const raw = entry.vrm.humanoid.getRawBoneNode(`${side}${f}${segs[si]}`);
        const qParInv = raw.parent.getWorldQuaternion(new THREE.Quaternion()).invert();
        const axisL = axisWNow.clone().applyQuaternion(qParInv).normalize();
        raw.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(axisL, ANGLES[f][si] * D2R));
        syncRaw(entry);
      }
    }
  }
  syncRaw(entry);
}

// Camera fitting for a 3D bounding box along view direction (external world-space -> never inside body)
function fitCameraToBox(box, camDirWorld, upWorld, margin = 1.28) {
  const target = box.getCenter(new THREE.Vector3());
  const dir = camDirWorld.clone().normalize();
  const up0 = upWorld.clone();
  up0.addScaledVector(dir, -up0.dot(dir)).normalize();
  if (up0.lengthSq() < 1e-6) up0.set(0, 1, 0);
  const right = new THREE.Vector3().crossVectors(up0, dir).normalize(); // camera looks along -dir toward target; right = dir × up? compute properly:
  // Camera local axes: forward = -dir (from cam to target). right = normalize(cross(forward, up)) = cross(-dir, up) = cross(up, dir)
  right.crossVectors(up0, dir).normalize();
  // Check handedness: for dir=(0,0,1), up=(0,1,0) -> right = up × dir = (0,1,0)×(0,0,1) = (1,0,0) correct!
  const corners = [];
  for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y]) for (const z of [box.min.z, box.max.z]) {
    corners.push(new THREE.Vector3(x, y, z).sub(target));
  }
  let maxX = 0, maxY = 0, maxTowardCam = 0;
  for (const c of corners) {
    maxX = Math.max(maxX, Math.abs(c.dot(right)));
    maxY = Math.max(maxY, Math.abs(c.dot(up0)));
    maxTowardCam = Math.max(maxTowardCam, c.dot(dir));
  }
  const tanHalfV = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
  const tanHalfH = tanHalfV * camera.aspect;
  const distY = (maxY * margin) / tanHalfV;
  const distX = (maxX * margin) / tanHalfH;
  const D = Math.max(0.25, Math.max(distX, distY) + maxTowardCam);
  const pos = target.clone().addScaledVector(dir, D);
  camera.up.copy(up0);
  camera.position.copy(pos);
  camera.lookAt(target);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld(true);
  return { cameraPosition: pos.toArray(), cameraTarget: target.toArray(), cameraUp: up0.toArray(), fov: camera.fov, distance: D };
}

function applyCameraSpec(spec) {
  camera.fov = spec.fov || 28;
  camera.up.fromArray(spec.cameraUp || [0, 1, 0]);
  camera.position.fromArray(spec.cameraPosition);
  camera.lookAt(new THREE.Vector3().fromArray(spec.cameraTarget));
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld(true);
}

function indicesForFocus(focus) {
  if (focus === 'left') return fingerIndicesLeft;
  if (focus === 'right') return fingerIndicesRight;
  if (focus === 'leftFull') return fingerIndicesLeft;
  return fingerIndicesAll;
}

// Compute union bounding box in current skinned coordinates of given vertex indices across entries
function unionSkinnedBBox(entries, indices) {
  const box = new THREE.Box3();
  const v = new THREE.Vector3();
  for (const e of entries) {
    const m = e.mainMesh;
    m.skeleton.update();
    for (const i of indices) {
      v.fromBufferAttribute(m.geometry.attributes.position, i);
      m.applyBoneTransform(i, v);
      // positions are in mesh local space; apply matrixWorld of mesh relative to scene root (root is identity, mesh matrixWorld may have transforms)
      v.applyMatrix4(m.matrixWorld);
      box.expandByPoint(v);
    }
  }
  // Note: cpuSkin above didn't apply m.matrixWorld. Check mainMesh.matrixWorld: node 23 has identity T/R/S so matrixWorld is identity. Verify once in init.
  return box;
}

let meshWorldIsIdentity = true;
let fingerLocalSegDir = null;

async function init() {
  rigData = await (await fetch('/finger-rig-data.json')).json();
  presets = await (await fetch('/action-presets.json')).json();
  S.base = await loadOne('/upstream-model.vrm', 'base');
  S.cand = await loadOne('/model-finger.vrm', 'cand');
  resetRaw(S.base); resetRaw(S.cand);
  const p0 = cpuSkin(S.cand);
  for (let i = 0; i < p0.length; i += 3) {
    const idx = i / 3;
    const x = p0[i];
    if (x > 0) fingerIndicesLeft.push(idx);
    else fingerIndicesRight.push(idx);
    if (x > 0.30 || x < -0.30) { /* outside hands roughly */ }
  }
  const fset = new Set(rigData.vertices.map(v => v.index));
  fingerIndicesAll = rigData.vertices.map(v => v.index).sort((a, b) => a - b);
  fingerIndicesLeft = fingerIndicesLeft.filter(i => fset.has(i));
  fingerIndicesRight = fingerIndicesRight.filter(i => fset.has(i));
  fingerLocalSegDir = new Map();
  for (const hb of FINGER30) {
    const raw = S.cand.vrm.humanoid.getRawBoneNode(hb);
    const posW = raw.getWorldPosition(new THREE.Vector3());
    const qW = raw.getWorldQuaternion(new THREE.Quaternion());
    let dirW;
    const m = hb.match(/^(left|right)(Thumb|Index|Middle|Ring|Little)(Metacarpal|Proximal|Intermediate|Distal)$/);
    const side = m[1], f = m[2], seg = m[3];
    const nextSeg = seg === 'Metacarpal' ? 'Proximal' : (seg === 'Proximal' ? (f === 'Thumb' ? 'Distal' : 'Intermediate') : (seg === 'Intermediate' ? 'Distal' : null));
    if (nextSeg) {
      dirW = S.cand.vrm.humanoid.getRawBoneNode(side + f + nextSeg).getWorldPosition(new THREE.Vector3()).sub(posW);
    } else {
      const prevSegName = f === 'Thumb' ? 'Proximal' : 'Intermediate';
      const prevPos = S.cand.vrm.humanoid.getRawBoneNode(side + f + prevSegName).getWorldPosition(new THREE.Vector3());
      dirW = posW.clone().sub(prevPos);
    }
    dirW.normalize();
    fingerLocalSegDir.set(hb, dirW.applyQuaternion(qW.clone().invert()).normalize());
  }
  const mw = S.cand.mainMesh.matrixWorld;
  meshWorldIsIdentity = mw.elements.every((v, k) => Math.abs(v - (k % 5 === 0 ? 1 : 0)) < 1e-6);
  return { ok: true, fingerCounts: { left: fingerIndicesLeft.length, right: fingerIndicesRight.length, total: fingerIndicesAll.length }, meshWorldIsIdentity };
}

function cpuSkinWorld(entry) {
  const m = entry.mainMesh;
  m.skeleton.update();
  const pos = m.geometry.attributes.position;
  const out = new Float32Array(pos.count * 3);
  const v = new THREE.Vector3();
  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i);
    m.applyBoneTransform(i, v);
    v.applyMatrix4(m.matrixWorld);
    out[i * 3] = v.x; out[i * 3 + 1] = v.y; out[i * 3 + 2] = v.z;
  }
  return out;
}

function attach(which) {
  for (const k of Object.keys(S)) S[k].root.removeFromParent();
  scene.add(S[which].root);
  syncRaw(S[which]);
}

function vaSettingsForKey(key) {
  const A = presets.actions;
  if (key === 'pose-heart') return { settings: A['pose-heart'].animation.hand, elapsed: 0.6, strength: 1.0, duration: A['pose-heart'].seconds || 3.6 };
  if (key === 'wave') return { settings: A['wave'].animation.hand, elapsed: 0.22, strength: 1.0, duration: A['wave'].seconds || 2.7 };
  if (key === 'kiss') return { settings: A['kiss'].animation.hand, elapsed: 0.3, strength: 1.0, duration: A['kiss'].seconds || 2.6 };
  if (key === 'dance') return { settings: A['dance'].animation.hand, elapsed: 0.45, strength: 1.0, duration: A['dance'].seconds || 4.0 };
  if (key === 'aim-curl-palmup') {
    return {
      settings: {
        mode: 'aim',
        mirror: {
          from: { anchor: 'center', offset: [0, -0.12, 0.78], gap: 0.95 },
          bend: [1, -0.6, 0],
          fingers: [0.92, 0.28, 0],
          palm: [0, 1, 0],
          curl: [0.85, 0.1],
        },
      },
      elapsed: 0.5, strength: 1.0, duration: 3.0,
    };
  }
  if (key === 'aim-curl-palmup-left') {
    return {
      settings: {
        mode: 'aim',
        left: {
          from: { anchor: 'center', offset: [0.12, -0.12, 0.78] },
          bend: [1, -0.6, 0],
          fingers: [0.92, 0.28, 0],
          palm: [0, 1, 0],
          curl: [0.85, 0.1],
        },
      },
      elapsed: 0.5, strength: 1.0, duration: 3.0,
    };
  }
  throw new Error('Unknown VA gesture key: ' + key);
}

// Pose both models identically via chosen mode and compute shared camera for A/B pair
function preparePairShot(shotDef) {
  // shotDef: { id, mode: 'va'|'rawcurl', gestureKey?, curlPreset?, palmForward?, focus, camDir, upMode, margin }
  if (shotDef.mode === 'va') {
    const vs = vaSettingsForKey(shotDef.gestureKey);
    applyVA(S.base, vs.settings, vs.elapsed, vs.strength, vs.duration);
    applyVA(S.cand, vs.settings, vs.elapsed, vs.strength, vs.duration);
  } else if (shotDef.mode === 'rawcurl') {
    resetRaw(S.base); resetRaw(S.cand);
    const sharedHandQDelta = {};
    for (const side of ['left', 'right']) {
      const e = S.cand;
      e.vrm.humanoid.autoUpdateHumanBones = false;
      const hRaw = e.vrm.humanoid.getRawBoneNode(side + 'Hand');
      const qBefore = hRaw.getWorldQuaternion(new THREE.Quaternion());
      if (shotDef.palmForward) {
        rotateHandPalmToward(e, side, new THREE.Vector3(0, 0, 1));
        const fa = shotDef.fingerAim || [0.3, 1, 0];
        aimFingerDirection(e, side, new THREE.Vector3(fa[0] * (side === 'left' ? 1 : -1), fa[1], fa[2]));
      }
      const qAfter = hRaw.getWorldQuaternion(new THREE.Quaternion());
      sharedHandQDelta[side] = qAfter.clone().multiply(qBefore.clone().invert());
    }
    for (const which of ['base', 'cand']) {
      const e = S[which];
      e.vrm.humanoid.autoUpdateHumanBones = false;
      for (const side of ['left', 'right']) {
        const hRaw = e.vrm.humanoid.getRawBoneNode(side + 'Hand');
        const qP = hRaw.parent.getWorldQuaternion(new THREE.Quaternion());
        const dqL = qP.clone().invert().multiply(sharedHandQDelta[side]).multiply(qP);
        hRaw.quaternion.premultiply(dqL);
        syncRaw(e);
      }
      if (which === 'cand') {
        applyAllFingerFlexion(e, shotDef.curlPreset || 'relaxed');
      }
      syncRaw(e);
    }
  }
  const idx = indicesForFocus(shotDef.focus);
  const box = unionSkinnedBBox([S.base, S.cand], idx);
  // Compute up direction: for hand closeups align fingers upward (wrist->midDistal direction averaged over models)
  let up = new THREE.Vector3(0, 1, 0);
  if (shotDef.upMode === 'fingersUp' && shotDef.focus !== 'both') {
    const side = shotDef.focus === 'right' ? 'right' : 'left';
    const dAvg = new THREE.Vector3();
    for (const w of ['base', 'cand']) {
      const e = S[w];
      const h = e.vrm.humanoid.getRawBoneNode(side + 'Hand').getWorldPosition(new THREE.Vector3());
      const md = e.vrm.humanoid.getRawBoneNode(side + 'MiddleDistal');
      if (md) {
        const m = md.getWorldPosition(new THREE.Vector3());
        dAvg.add(m.sub(h).normalize());
      } else {
        const eb = e.vrm.humanoid.getRawBoneNode(side + 'LowerArm');
        if (eb) dAvg.add(h.clone().sub(eb.getWorldPosition(new THREE.Vector3())).normalize());
      }
    }
    if (dAvg.lengthSq() > 1e-6) up.copy(dAvg.normalize());
  }
  const spec = fitCameraToBox(box, new THREE.Vector3().fromArray(shotDef.camDir), up, shotDef.margin || 1.3);
  window.__pairSpec = spec;
  return { boxMin: box.min.toArray(), boxMax: box.max.toArray(), spec };
}

function renderPrepared(which) {
  attach(which);
  applyCameraSpec(window.__pairSpec);
  renderer.render(scene, camera);
  return true;
}

function prepareFullBody(shotDef) {
  resetRaw(S.base); resetRaw(S.cand);
  const box = new THREE.Box3().setFromObject(S.base.root);
  box.expandByObject(S.cand.root);
  // tight box from skinned positions
  const b = new THREE.Box3();
  for (const w of ['base', 'cand']) {
    const arr = cpuSkinWorld(S[w]);
    for (let i = 0; i < arr.length; i += 3) b.expandByPoint(new THREE.Vector3(arr[i], arr[i + 1], arr[i + 2]));
  }
  const spec = fitCameraToBox(b, new THREE.Vector3().fromArray(shotDef.camDir), new THREE.Vector3(0, 1, 0), 1.08);
  window.__pairSpec = spec;
  return spec;
}

function prepareExpr(shotDef) {
  for (const w of ['base', 'cand']) {
    const e = S[w];
    resetRaw(e);
    e.vrm.humanoid.autoUpdateHumanBones = true;
    e.vrm.expressionManager.setValue(shotDef.expr, 1.0);
    e.vrm.update(0.016);
    e.vrm.expressionManager.update();
    syncRaw(e);
  }
  const hpB = S.base.vrm.humanoid.getRawBoneNode('head').getWorldPosition(new THREE.Vector3());
  const hpC = S.cand.vrm.humanoid.getRawBoneNode('head').getWorldPosition(new THREE.Vector3());
  const hp = hpB.clone().add(hpC).multiplyScalar(0.5);
  const target = new THREE.Vector3(hp.x, hp.y + 0.015, hp.z);
  const dir = new THREE.Vector3().fromArray(shotDef.camDir || [0, 0.05, 1]).normalize();
  const D = 0.42;
  const spec = {
    cameraPosition: target.clone().addScaledVector(dir, D).toArray(),
    cameraTarget: target.toArray(),
    cameraUp: [0, 1, 0],
    fov: 28,
  };
  window.__pairSpec = spec;
  return spec;
}

function runAllNumericChecks() {
  const out = {};
  // 1. humanoid counts and getNormalizedBoneNode resolution
  const nonNullHB = vrm => Object.keys(vrm.humanoid.humanBones).filter(k => { const v = vrm.humanoid.humanBones[k]; return v && (v.node || v.isObject3D); });
  out.humanBones = {
    baseCount: nonNullHB(S.base.vrm).length,
    candCount: nonNullHB(S.cand.vrm).length,
    candAll52NormalizedFound: ORIG22.concat(FINGER30).every(n => !!S.cand.vrm.humanoid.getNormalizedBoneNode(n)),
    candAll52RawFound: ORIG22.concat(FINGER30).every(n => !!S.cand.vrm.humanoid.getRawBoneNode(n)),
    baseFingerNormalizedFound: FINGER30.filter(n => !!S.base.vrm.humanoid.getNormalizedBoneNode(n)).length,
    candFingerNormalizedFound: FINGER30.filter(n => !!S.cand.vrm.humanoid.getNormalizedBoneNode(n)).length,
  };

  // 2. VA findFinger exact implementation (avatar.js)
  const sweep = (entry) => {
    const { findFinger } = makeRigAndFindFinger(entry.vrm);
    let found = 0, total = 0;
    for (const side of ['right', 'left']) for (const finger of ['thumb', 'index', 'middle', 'ring', 'little']) {
      const segs = finger === 'thumb' ? ['Metacarpal', 'Proximal', 'Distal'] : ['Proximal', 'Intermediate', 'Distal'];
      for (const seg of segs) { total++; if (findFinger(side, finger, seg)) found++; }
    }
    let rigCalls = 0, rigFound = 0;
    for (const side of ['right', 'left']) {
      for (const f of ['middle', 'index', 'little']) { rigCalls++; if (findFinger(side, f)) rigFound++; }
      for (const f of ['index', 'middle', 'ring', 'little']) { rigCalls++; if (findFinger(side, f, 'Intermediate')) rigFound++; }
    }
    return { validVRM1FingerCallsTotal: total, foundCount: found, handRigInitCallsTotal: rigCalls, handRigInitCallsFound: rigFound };
  };
  out.vaFindFinger = { base: sweep(S.base), cand: sweep(S.cand) };

  // 3. Original 22 bones GLB-authored local TRS, parent name, boneInverses byte equality on loaded meshes
  let maxPosDiff = 0, maxQuatDiff = 0, maxScaleDiff = 0, parentNameMismatch = 0;
  for (const k of ORIG22) {
    const rb = S.base.vrm.humanoid.getRawBoneNode(k), rc = S.cand.vrm.humanoid.getRawBoneNode(k);
    const bNodeSnap = S.base.rawSnapshot.find(s => s.node === rb);
    const cNodeSnap = S.cand.rawSnapshot.find(s => s.node === rc);
    maxPosDiff = Math.max(maxPosDiff, cNodeSnap.p.distanceTo(bNodeSnap.p), rc.position.distanceTo(rb.position));
    maxQuatDiff = Math.max(maxQuatDiff,
      Math.abs(cNodeSnap.q.x - bNodeSnap.q.x), Math.abs(cNodeSnap.q.y - bNodeSnap.q.y), Math.abs(cNodeSnap.q.z - bNodeSnap.q.z), Math.abs(cNodeSnap.q.w - bNodeSnap.q.w),
      Math.abs(rc.quaternion.x - rb.quaternion.x), Math.abs(rc.quaternion.y - rb.quaternion.y), Math.abs(rc.quaternion.z - rb.quaternion.z), Math.abs(rc.quaternion.w - rb.quaternion.w));
    maxScaleDiff = Math.max(maxScaleDiff, cNodeSnap.s.distanceTo(bNodeSnap.s));
    if ((rb.parent?.name || '') !== (rc.parent?.name || '')) parentNameMismatch++;
  }
  const skB = S.base.mainMesh.skeleton, skC = S.cand.mainMesh.skeleton;
  let ibmDiff = 0, first22BonesSame = true;
  for (let i = 0; i < 22; i++) {
    if (skB.bones[i].name !== skC.bones[i].name) first22BonesSame = false;
    for (let k = 0; k < 16; k++) ibmDiff = Math.max(ibmDiff, Math.abs(skB.boneInverses[i].elements[k] - skC.boneInverses[i].elements[k]));
  }
  out.original22Bones = {
    maxLocalPositionDiffGLBAuthored: maxPosDiff,
    maxLocalQuaternionComponentDiffGLBAuthored: maxQuatDiff,
    maxLocalScaleDiffGLBAuthored: maxScaleDiff,
    parentNameMismatchCount: parentNameMismatch,
    skeletonBonesCountBase: skB.bones.length,
    skeletonBonesCountCand: skC.bones.length,
    first22SkeletonBoneNamesAndOrderSame: first22BonesSame,
    first22BoneInversesMaxDiff: ibmDiff,
  };

  // 4. Loaded geometry attributes & morph & materials
  const mB = S.base.mainMesh, mC = S.cand.mainMesh;
  const attrDiff = n => maxAbs(mB.geometry.attributes[n].array, mC.geometry.attributes[n].array);
  const mtB = mB.geometry.morphAttributes.position || [], mtC = mC.geometry.morphAttributes.position || [];
  let mtDiff = 0;
  for (let i = 0; i < mtB.length; i++) mtDiff = Math.max(mtDiff, maxAbs(mtB[i].array, mtC[i].array));
  out.geometryAndMaterialsLoaded = {
    POSITIONMaxAbsDiff: attrDiff('position'),
    NORMALMaxAbsDiff: attrDiff('normal'),
    TEXCOORD0MaxAbsDiff: attrDiff('uv'),
    COLOR0MaxAbsDiff: attrDiff('color'),
    INDEXMaxAbsDiff: maxAbs(mB.geometry.index.array, mC.geometry.index.array),
    morphTargetCountBase: mtB.length, morphTargetCountCand: mtC.length,
    morphTargetPositionMaxAbsDiff: mtDiff,
    mainMaterialTypeSame: (Array.isArray(mB.material) ? mB.material[0].type : mB.material.type) === (Array.isArray(mC.material) ? mC.material[0].type : mC.material.type),
  };

  // 5. Rest skinning equality
  resetRaw(S.base); resetRaw(S.cand);
  const pB0 = cpuSkinWorld(S.base), pC0 = cpuSkinWorld(S.cand);
  let restAll = 0, restNonFinger = 0;
  const fset = new Set(fingerIndicesAll);
  for (let i = 0; i < 51924; i++) {
    const d = Math.hypot(pB0[i*3]-pC0[i*3], pB0[i*3+1]-pC0[i*3+1], pB0[i*3+2]-pC0[i*3+2]);
    restAll = Math.max(restAll, d);
    if (!fset.has(i)) restNonFinger = Math.max(restNonFinger, d);
  }
  out.restSkinning = { maxDeltaAllVertices: restAll, maxDeltaNonFingerVertices: restNonFinger };

  // 6. 30 single-bone normalized rotation isolation tests (via humanoid update path)
  const isoDetails = [];
  for (const hb of FINGER30) {
    resetRaw(S.cand);
    S.cand.vrm.humanoid.autoUpdateHumanBones = true;
    S.cand.vrm.humanoid.resetNormalizedPose();
    S.cand.vrm.update(0);
    syncRaw(S.cand);
    const before = cpuSkinWorld(S.cand);
    const joint = S.cand.vrm.humanoid.getNormalizedBoneNode(hb);
    joint.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), 0.6));
    S.cand.vrm.update(0.016);
    syncRaw(S.cand);
    const after = cpuSkinWorld(S.cand);
    let maxNonF = 0, maxF = 0, movedF = 0, movedOpposite = 0;
    const isLeftBone = hb.startsWith('left');
    for (let i = 0; i < 51924; i++) {
      const d = Math.hypot(before[i*3]-after[i*3], before[i*3+1]-after[i*3+1], before[i*3+2]-after[i*3+2]);
      if (fset.has(i)) {
        maxF = Math.max(maxF, d);
        if (d > 1e-5) movedF++;
        const pX = mC.geometry.attributes.position.getX(i);
        if (d > 1e-5 && ((pX > 0) !== isLeftBone)) movedOpposite++;
      } else {
        maxNonF = Math.max(maxNonF, d);
      }
    }
    isoDetails.push({ humanBone: hb, movedFingerVertices: movedF, maxFingerDisplacement: maxF, maxNonFingerDisplacement: maxNonF, movedOppositeHandFingerVertices: movedOpposite });
  }
  out.fingerBoneIsolation = {
    bonesTested: isoDetails.length,
    allBonesAffectFingerVertices: isoDetails.every(x => x.movedFingerVertices > 0),
    maxNonFingerDisplacementAcross30: Math.max(...isoDetails.map(x => x.maxNonFingerDisplacement)),
    maxOppositeHandDisplacementAcross30: Math.max(...isoDetails.map(x => x.movedOppositeHandFingerVertices)),
    maxDisplacementObserved: Math.max(...isoDetails.map(x => x.maxFingerDisplacement)),
    details: isoDetails,
  };

  // 7. Hand-region edge stretch under pure finger-chain flexion (all hand triangles, no 3-of-3 filter blind spot)
  function handRegionStretch(afterArr) {
    const m = S.cand.mainMesh;
    const idx = m.geometry.index.array;
    const restArr = cpuSkinWorldRest(S.cand);
    const handSlots = new Set();
    m.skeleton.bones.forEach((b, si) => { if (b.name.endsWith('Hand')) handSlots.add(si); });
    const fingerSlots = new Set();
    m.skeleton.bones.forEach((b, si) => { if (/Thumb|Index|Middle|Ring|Little/.test(b.name)) fingerSlots.add(si); });
    const candVerts = new Set();
    for (let i = 0; i < 51924; i++) {
      let hw = 0, fw = 0;
      const siA = m.geometry.attributes.skinIndex, swA = m.geometry.attributes.skinWeight;
      for (let k = 0; k < 4; k++) {
        const sl = siA.getComponent(i, k), w = swA.getComponent(i, k);
        if (handSlots.has(sl)) hw += w;
        if (fingerSlots.has(sl)) fw += w;
      }
      if (hw > 0.2 || fw > 1e-5) candVerts.add(i);
    }
    const seen = new Set();
    let maxS = 1, sumS = 0, n = 0, gt2 = 0, gt3 = 0;
    for (let t = 0; t < idx.length; t += 3) {
      const tri = [idx[t], idx[t+1], idx[t+2]];
      if (!candVerts.has(tri[0]) && !candVerts.has(tri[1]) && !candVerts.has(tri[2])) continue;
      for (const [p, q] of [[tri[0],tri[1]],[tri[1],tri[2]],[tri[2],tri[0]]]) {
        const key = Math.min(p,q)*100000+Math.max(p,q);
        if (seen.has(key)) continue;
        seen.add(key);
        const l0 = Math.hypot(restArr[p*3]-restArr[q*3], restArr[p*3+1]-restArr[q*3+1], restArr[p*3+2]-restArr[q*3+2]);
        if (l0 < 5e-4) continue;
        const l1 = Math.hypot(afterArr[p*3]-afterArr[q*3], afterArr[p*3+1]-afterArr[q*3+1], afterArr[p*3+2]-afterArr[q*3+2]);
        const sr = Math.max(l1/l0, l0/l1);
        maxS = Math.max(maxS, sr); sumS += sr; n++;
        if (sr > 2) gt2++;
        if (sr > 3) gt3++;
      }
    }
    return { uniqueEdgesChecked: n, maxEdgeStretchRatio: +maxS.toFixed(3), meanEdgeStretchRatio: +(sumS/n).toFixed(4), edgesOver2x: gt2, edgesOver3x: gt3 };
  }
  window.__handStretchFn = handRegionStretch;
  resetRaw(S.cand);
  const pRestForStretch = cpuSkinWorld(S.cand);
  window.__restSkinForStretch = pRestForStretch;
  const fullCurlStretchTests = [];
  for (const preset of ['natural', 'grip']) {
    resetRaw(S.cand);
    S.cand.vrm.humanoid.autoUpdateHumanBones = false;
    applyAllFingerFlexion(S.cand, preset);
    const st = handRegionStretch(cpuSkinWorld(S.cand));
    fullCurlStretchTests.push({ preset, ...st });
  }
  out.fullFingerCurlStretch = fullCurlStretchTests;

  // 8. Expressions: 18 presets, manager.setValue and expr.weight
  const emB = S.base.vrm.expressionManager, emC = S.cand.vrm.expressionManager;
  const namesB = emB.expressions.map(e => e.expressionName).sort();
  const namesC = emC.expressions.map(e => e.expressionName).sort();
  const exprDetails = [];
  for (const name of namesC) {
    const runMode = (entry, mode) => {
      resetRaw(entry);
      entry.vrm.humanoid.autoUpdateHumanBones = true;
      const em = entry.vrm.expressionManager;
      const m0 = em.getValue(name) ?? 0;
      if (mode === 'manager.setValue') em.setValue(name, 1.0);
      else { const ex = em.getExpression(name); if (ex) ex.weight = 1.0; }
      entry.vrm.update(0.016);
      em.update();
      const vals = [];
      entry.vrm.scene.traverse(n => { if (n.isSkinnedMesh && n.morphTargetInfluences) vals.push(...n.morphTargetInfluences); });
      return vals;
    };
    const b0 = runMode(S.base, 'none'), b1 = runMode(S.base, 'manager.setValue');
    const c1 = runMode(S.cand, 'manager.setValue'), cW = runMode(S.cand, 'expr.weight');
    let maxDb = 0, maxDc = 0, maxDcW = 0, diffBC = 0, diffWeight = 0;
    for (let i = 0; i < b1.length; i++) {
      maxDb = Math.max(maxDb, Math.abs(b1[i] - b0[i]));
      maxDc = Math.max(maxDc, Math.abs(c1[i] - b0[i]));
      maxDcW = Math.max(maxDcW, Math.abs(cW[i] - b0[i]));
      diffBC = Math.max(diffBC, Math.abs(c1[i] - b1[i]));
      diffWeight = Math.max(diffWeight, Math.abs(cW[i] - c1[i]));
    }
    const exObj = emC.getExpression(name);
    exprDetails.push({
      name, bindsCount: exObj ? exObj.binds.length : 0,
      managerSetValueWeight: emC.getValue(name) ?? 1,
      maxMorphInfluenceDeltaBase: maxDb, maxMorphInfluenceDeltaCand: maxDc,
      diffVsBaseManagerSetValue: diffBC, diffWeightPropertyVsManagerSetValue: diffWeight,
    });
  }
  out.expressions = {
    baseCount: emB.expressions.length, candCount: emC.expressions.length,
    namesIdentical: JSON.stringify(namesB) === JSON.stringify(namesC),
    allManagerSetValueApplied: exprDetails.every(e => e.diffVsBaseManagerSetValue === 0),
    allWeightPropertyMatchesSetValue: exprDetails.every(e => e.diffWeightPropertyVsManagerSetValue < 1e-6),
    threeVrmApiNote: 'three-vrm 3.7: VRMExpressionManager.setValue(name, w) is the API for setting expression values; VRMExpression instances expose .weight (no per-instance .setValue method in 3.7). Both verified.',
    maxDiffVsBaseAcrossAll18: Math.max(...exprDetails.map(e => e.diffVsBaseManagerSetValue)),
    details: exprDetails,
  };

  // 9. VA hand-gestures live numeric results across 5 gesture configs
  const vaKeys = ['pose-heart', 'wave', 'kiss', 'dance', 'aim-curl-palmup'];
  const vaResults = [];
  for (const k of vaKeys) {
    const vs = vaSettingsForKey(k);
    const gr = { key: k, settings: vs.settings, elapsed: vs.elapsed, strength: vs.strength, duration: vs.duration };
    for (const [which, entry] of [['base', S.base], ['cand', S.cand]]) {
      resetRaw(entry);
      const hrRest = {
        left: entry.vrm.humanoid.getRawBoneNode('leftHand').matrixWorld.clone(),
        right: entry.vrm.humanoid.getRawBoneNode('rightHand').matrixWorld.clone(),
      };
      applyVA(entry, vs.settings, vs.elapsed, vs.strength, vs.duration);
      const after = cpuSkinWorld(entry);
      const { findFinger } = makeRigAndFindFinger(entry.vrm);
      let knNonNull = 0;
      const knAngleDeg = [];
      for (const side of ['left', 'right']) for (const f of ['index', 'middle', 'ring', 'little']) {
        const kn = findFinger(side, f, 'Intermediate');
        if (kn) {
          knNonNull++;
          if (which === 'cand') {
            const rawK = entry.vrm.humanoid.getRawBoneNode(side + f[0].toUpperCase() + f.slice(1) + 'Intermediate');
            const restQ = S.cand.rawSnapshot.find(s => s.node === rawK).q;
            knAngleDeg.push(+THREE.MathUtils.radToDeg(rawK.quaternion.angleTo(restQ)).toFixed(2));
          }
        }
      }
      // Residual vs rigid wrist motion (rest finger positions predicted by current wrist matrix)
      let maxResid = 0;
      for (const side of ['left', 'right']) {
        const hCur = entry.vrm.humanoid.getRawBoneNode(side + 'Hand');
        const rigid = new THREE.Matrix4().multiplyMatrices(hCur.matrixWorld, hrRest[side].clone().invert());
        // rest positions are cpuSkinWorld at raw rest (node 23 matrixWorld identity)
        const restArr = which === 'base' ? pB0 : pC0;
        for (const idx of fingerIndicesAll) {
          const rx = restArr[idx * 3];
          if ((rx > 0) !== (side === 'left')) continue;
          const vp = new THREE.Vector3(restArr[idx*3], restArr[idx*3+1], restArr[idx*3+2]).applyMatrix4(rigid);
          const va = new THREE.Vector3(after[idx*3], after[idx*3+1], after[idx*3+2]);
          maxResid = Math.max(maxResid, vp.distanceTo(va));
        }
      }
      let nanCnt = 0;
      for (let i = 0; i < after.length; i++) if (!Number.isFinite(after[i])) nanCnt++;
      gr[which] = {
        knucklesNonNull: knNonNull,
        knuckleLocalDeltaDeg: knAngleDeg,
        maxFingerResidualVsRigidWristMeters: +maxResid.toFixed(6),
        nanSkinnedComponents: nanCnt,
        edgeStretchHandRegion: handRegionStretchPublic(after),
      };
    }
    vaResults.push(gr);
  }
  out.vaHandGesturesLive = vaResults;

  resetRaw(S.base); resetRaw(S.cand);
  return out;
}

function cpuSkinWorldRest(entry) {
  if (entry === S.cand && window.__restSkinForStretch) return window.__restSkinForStretch;
  return cpuSkinWorld(entry);
}


function maxAbs(a, b) {
  let m = 0;
  for (let i = 0; i < a.length; i++) m = Math.max(m, Math.abs(a[i] - b[i]));
  return m;
}

function measureVaCurlAxisAlignment(settings, elapsed, strength, duration) {
  ensureHingeInfo();
  const entry = S.cand;
  applyVA(entry, settings, elapsed, strength, duration);
  const out = {};
  for (const side of ['left', 'right']) {
    const hi = hingeInfo.hands[side];
    const hRaw = entry.vrm.humanoid.getRawBoneNode(side + 'Hand');
    const qDelta = hRaw.getWorldQuaternion(new THREE.Quaternion()).multiply(hi.qHandRest.clone().invert());
    const expectedAxW = hi.axes.Middle.clone().applyQuaternion(qDelta).normalize();
    out[side] = {};
    for (const f of ['Index', 'Middle', 'Ring', 'Little']) {
      const raw = entry.vrm.humanoid.getRawBoneNode(`${side}${f}Intermediate`);
      const snapQ = entry.rawSnapshot.find(s => s.node === raw).q;
      const qd = snapQ.clone().invert().multiply(raw.quaternion).normalize();
      const ang = 2 * Math.acos(Math.min(1, Math.abs(qd.w))) * 180 / Math.PI;
      const axisLocal = new THREE.Vector3(qd.x, qd.y, qd.z).normalize();
      const axisW = axisLocal.applyQuaternion(raw.parent.getWorldQuaternion(new THREE.Quaternion())).normalize();
      const align = expectedAxW.angleTo(axisW) * 180 / Math.PI;
      out[side][f] = { angleDeg: +ang.toFixed(2), axisAlignmentToHingeDeg: +Math.min(align, 180 - align).toFixed(2) };
    }
  }
  resetRaw(entry);
  return out;
}

async function fileSha256(url) {
  const ab = await (await fetch(url)).arrayBuffer();
  const h = await crypto.subtle.digest('SHA-256', ab);
  return Array.from(new Uint8Array(h)).map(b => b.toString(16).padStart(2, '0')).join('');
}

function prepareRawPalmCamShot(whichPreset, view, margin = 1.05) {
  preparePairShot({ id: 'tmp', mode: 'rawcurl', curlPreset: whichPreset, palmForward: true, fingerAim: [0.85, 0.55, 0], focus: 'left', camDir: [0, 0, 1], upMode: 'up', margin });
  ensureHingeInfo();
  const hi = hingeInfo.hands.left;
  const hRaw = S.cand.vrm.humanoid.getRawBoneNode('leftHand');
  const qH = hRaw.getWorldQuaternion(new THREE.Quaternion());
  const qDelta = qH.clone().multiply(hi.qHandRest.clone().invert());
  const palmNow = hi.palmN.clone().applyQuaternion(qDelta).normalize();
  const axisNow = hi.axes.Middle.clone().applyQuaternion(qDelta).normalize();
  const fNow = new THREE.Vector3().crossVectors(palmNow, axisNow).normalize();
  const camDir = new THREE.Vector3();
  if (view === 'profile') camDir.copy(axisNow);
  else if (view === 'profileNeg') camDir.copy(axisNow).negate();
  else if (view === 'palm') camDir.copy(palmNow);
  else if (view === 'q34Neg') camDir.copy(palmNow).multiplyScalar(0.78).addScaledVector(axisNow, -0.62).normalize();
  else camDir.copy(palmNow).multiplyScalar(0.78).addScaledVector(axisNow, 0.62).normalize();
  const box = unionSkinnedBBox([S.base, S.cand], indicesForFocus('left'));
  const up = fNow.clone().addScaledVector(camDir, -fNow.dot(camDir)).normalize();
  const spec = fitCameraToBox(box, camDir, up, margin);
  window.__pairSpec = spec;
  return spec;
}

function handRegionStretchPublic(afterArr) {
  return window.__handStretchFn ? window.__handStretchFn(afterArr) : null;
}

window.__suite = {
  async init() {
    const baseSha = await fileSha256('/upstream-model.vrm');
    const candSha = await fileSha256('/model-finger.vrm');
    const r = await init();
    return { ...r, baseSha256: baseSha, candSha256: candSha };
  },
  runAll() {
    const r = runAllNumericChecks();
    r.vaCurlAxisAlignment = {
      'pose-heart': measureVaCurlAxisAlignment(vaSettingsForKey('pose-heart').settings, 0.6, 1.0, 3.6),
      'aim-curl-palmup': measureVaCurlAxisAlignment(vaSettingsForKey('aim-curl-palmup').settings, 0.5, 1.0, 3.0),
    };
    return r;
  },
  prepVA: (gestureKey, focus, camDir, upMode, margin) => preparePairShot({ id: 'g', mode: 'va', gestureKey, focus, camDir, upMode, margin }),
  prepCustomVA: (settings, elapsed, strength, duration, focus, camDir, upMode, margin) => {
    applyVA(S.base, settings, elapsed, strength, duration);
    applyVA(S.cand, settings, elapsed, strength, duration);
    const idx = indicesForFocus(focus);
    const box = unionSkinnedBBox([S.base, S.cand], idx);
    let up = new THREE.Vector3(0, 1, 0);
    if (upMode === 'fingersUp' && focus !== 'both') {
      const side = focus === 'right' ? 'right' : 'left';
      const dAvg = new THREE.Vector3();
      for (const w of ['base', 'cand']) {
        const e = S[w];
        const h = e.vrm.humanoid.getRawBoneNode(side + 'Hand').getWorldPosition(new THREE.Vector3());
        const md = e.vrm.humanoid.getRawBoneNode(side + 'MiddleDistal');
        if (md) dAvg.add(md.getWorldPosition(new THREE.Vector3()).sub(h).normalize());
        else dAvg.add(new THREE.Vector3(0, 1, 0));
      }
      if (dAvg.lengthSq() > 1e-6) up.copy(dAvg.normalize());
    }
    const spec = fitCameraToBox(box, new THREE.Vector3().fromArray(camDir), up, margin);
    window.__pairSpec = spec;
    return spec;
  },
  measureCustom: (settings, elapsed, strength, duration) => {
    const anglesB = measureVaCurlAxisAlignment(settings, elapsed, strength, duration);
    // compute on base via applyVA too for knuckles count:
    return anglesB;
  },
  prepRaw: (preset, view, margin) => prepareRawPalmCamShot(preset, view, margin),
  prepRest: (camDir) => prepareFullBody({ camDir }),
  prepExpr: (expr) => prepareExpr({ expr }),
  render: (which) => renderPrepared(which),
};
window.__suiteReady = true;
