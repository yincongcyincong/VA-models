import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin } from '@pixiv/three-vrm';
import { createHandGestures } from './va/hand-gestures.js';
import { createHandRig } from './va/hand-rig.js';

const W = window.innerWidth || 1200;
const H = window.innerHeight || 1000;

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(W, H, false);
renderer.setClearColor(0xf2f4f8, 1);
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xf2f4f8);
scene.add(new THREE.HemisphereLight(0xffffff, 0xb8c2d8, 1.5));
const key = new THREE.DirectionalLight(0xffffff, 1.0);
key.position.set(2, 4, 5);
scene.add(key);
const fill = new THREE.DirectionalLight(0xffffff, 0.5);
fill.position.set(-3, -2, 3);
scene.add(fill);

let camera = new THREE.PerspectiveCamera(26, W / H, 0.002, 50);

const S = {};
let rigData = null;
let presets = null;

const FINGER30 = [];
for (const sd of ['left', 'right']) {
  for (const f of ['Thumb', 'Index', 'Middle', 'Ring', 'Little']) {
    const parts = f === 'Thumb' ? ['Metacarpal', 'Proximal', 'Distal'] : ['Proximal', 'Intermediate', 'Distal'];
    for (const p of parts) FINGER30.push(sd + f + p);
  }
}
const ORIG22 = [
  'chest', 'head', 'hips', 'leftFoot', 'leftHand', 'leftLowerArm', 'leftLowerLeg', 'leftShoulder',
  'leftToes', 'leftUpperArm', 'leftUpperLeg', 'neck', 'rightFoot', 'rightHand', 'rightLowerArm',
  'rightLowerLeg', 'rightShoulder', 'rightToes', 'rightUpperArm', 'rightUpperLeg', 'spine', 'upperChest',
];

async function loadOne(url, name) {
  const warns = [], errs = [];
  const ow = console.warn, oe = console.error;
  console.warn = (...a) => { warns.push(a.map(String).join(' ')); ow.apply(console, a); };
  console.error = (...a) => { errs.push(a.map(String).join(' ')); oe.apply(console, a); };
  try {
    const ab = await (await fetch(url)).arrayBuffer();
    const shaBuf = await crypto.subtle.digest('SHA-256', ab);
    const sha256 = Array.from(new Uint8Array(shaBuf)).map(b => b.toString(16).padStart(2, '0')).join('');
    const loader = new GLTFLoader();
    loader.register(p => new VRMLoaderPlugin(p));
    const gltf = await loader.parseAsync(ab.slice(0), '');
    const vrm = gltf.userData.vrm;
    const rawSnapshot = [];
    vrm.scene.traverse(n => {
      rawSnapshot.push({ node: n, p: n.position.clone(), q: n.quaternion.clone(), s: n.scale.clone() });
    });
    const root = new THREE.Group();
    root.name = name + '_wrapper';
    root.add(vrm.scene);
    vrm.scene.traverse(n => { if (n.isMesh || n.isSkinnedMesh) n.frustumCulled = false; });
    root.updateMatrixWorld(true);
    let mainMesh = null, mouthMesh = null;
    vrm.scene.traverse(n => {
      if (n.isSkinnedMesh) {
        if (n.geometry.attributes.position.count > 1000) mainMesh = n;
        else mouthMesh = n;
      }
    });
    return { vrm, root, mainMesh, mouthMesh, rawSnapshot, loadWarnings: warns, loadErrors: errs, name, sha256, byteSize: ab.byteLength };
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
  entry.vrm.humanoid.autoUpdateHumanBones = false;
  entry.vrm.expressionManager.resetValues();
  entry.vrm.expressionManager.update();
  for (const s of entry.rawSnapshot) {
    s.node.position.copy(s.p);
    s.node.quaternion.copy(s.q);
    s.node.scale.copy(s.s);
  }
  entry.vrm.humanoid.resetNormalizedPose();
  entry.vrm.humanoid.autoUpdateHumanBones = false;
  syncRaw(entry);
}

function cpuSkin(entry, meshKey = 'mainMesh') {
  const m = entry[meshKey];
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

function orthoView(target, rightVec, upVec, halfW, dist = 1.5) {
  const aspect = W / H;
  camera = new THREE.OrthographicCamera(-halfW, halfW, halfW / aspect, -halfW / aspect, 0.001, 20);
  const t = new THREE.Vector3().fromArray(target);
  const r = new THREE.Vector3().fromArray(rightVec).normalize();
  const u = new THREE.Vector3().fromArray(upVec).normalize();
  const back = new THREE.Vector3().crossVectors(r, u).normalize();
  camera.position.copy(t).addScaledVector(back, dist);
  camera.up.copy(u);
  camera.lookAt(t);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld(true);
}

function projectPoint(pArr) {
  const p = new THREE.Vector3().fromArray(pArr).project(camera);
  return [(p.x * 0.5 + 0.5) * W, (-p.y * 0.5 + 0.5) * H];
}

function makeRigAndFindFinger(vrm) {
  const humanoid = {
    head: 'head', chest: 'chest', torso: 'spine', hips: 'hips', rightArm: 'rightUpperArm', leftArm: 'leftUpperArm',
    rightElbow: 'rightLowerArm', leftElbow: 'leftLowerArm', rightWrist: 'rightHand', leftWrist: 'leftHand',
    rightLeg: 'rightUpperLeg', leftLeg: 'leftUpperLeg', rightKnee: 'rightLowerLeg', leftKnee: 'leftLowerLeg',
    rightFoot: 'rightFoot', leftFoot: 'leftFoot',
  };
  const rig = Object.fromEntries(Object.entries(humanoid).map(([key, name]) => [key, vrm?.humanoid?.getNormalizedBoneNode(name)]));
  for (const side of ['right', 'left']) rig[side + 'Shoulder'] = vrm?.humanoid?.getNormalizedBoneNode(side + 'Shoulder');
  // Exact findFinger from VA desktop/avatar.js lines 210-212 (VRM branch)
  const findFinger = (side, finger, segment = 'Proximal') => vrm?.humanoid?.getNormalizedBoneNode(side + finger[0].toUpperCase() + finger.slice(1) + segment);
  return { rig, findFinger };
}

function basisVA(direction, normal) {
  const x = direction.clone().normalize();
  const y = new THREE.Vector3().crossVectors(normal, x).normalize();
  return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, new THREE.Vector3().crossVectors(x, y)));
}

function applyVA(entry, settings, elapsed, strength, duration) {
  resetRaw(entry);
  entry.vrm.humanoid.autoUpdateHumanBones = true;
  entry.vrm.humanoid.resetNormalizedPose();
  entry.vrm.update(0);
  syncRaw(entry);
  const { rig, findFinger } = makeRigAndFindFinger(entry.vrm);
  const hg = createHandGestures(rig, entry.root, findFinger);
  entry.root.updateMatrixWorld(true);
  hg.apply(settings, elapsed, strength, duration);
  entry.vrm.update(0.016);
  syncRaw(entry);
  return hg;
}

// Rest palm normal and finger directions in world space (computed once on cand at raw rest)
let handFrameRest = null;
function computeHandFrame(entry, side) {
  const rb = n => entry.vrm.humanoid.getRawBoneNode(side + n);
  const pHand = rb('Hand').getWorldPosition(new THREE.Vector3());
  const pMid = rb('MiddleProximal') ? rb('MiddleProximal').getWorldPosition(new THREE.Vector3()) : null;
  return { pHand, pMid };
}

function ensureHandFrameRest() {
  if (handFrameRest) return;
  resetRaw(S.cand);
  handFrameRest = {};
  for (const side of ['left', 'right']) {
    const sgn = side === 'left' ? 1 : -1;
    // Palm faces -Y in rest for both hands. Measure knuckle axis from geometry/segments in fingerSegmentsWorld.
    const fs = rigData.fingerSegmentsWorld;
    const idxA = new THREE.Vector3().fromArray(fs[side + 'IndexProximal'][0]);
    const litA = new THREE.Vector3().fromArray(fs[side + 'LittleProximal'][0]);
    const knDir = litA.clone().sub(idxA).normalize(); // index -> little (roughly -Z on both sides)
    const fDir = new THREE.Vector3().fromArray(fs[side + 'MiddleProximal'][1]).sub(new THREE.Vector3().fromArray(fs[side + 'MiddleProximal'][0])).normalize();
    let palmN = new THREE.Vector3().crossVectors(knDir, fDir).normalize();
    // choose sign so palmN points to -Y (downward palm) in rest
    if (palmN.y > 0) palmN.negate();
    handFrameRest[side] = { palmN, fDir, knDir, qHandRest: S.cand.vrm.humanoid.getRawBoneNode(side + 'Hand').getWorldQuaternion(new THREE.Quaternion()) };
  }
}

// Rotate raw bone around world axis passing through its own origin by angleRad (premultiply in parent space)
function rotateRawWorld(bone, axisWorld, angleRad) {
  const qParentInv = bone.parent.getWorldQuaternion(new THREE.Quaternion()).invert();
  const axisL = axisWorld.clone().applyQuaternion(qParentInv).normalize();
  bone.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(axisL, angleRad));
  bone.updateMatrixWorld(true);
}

let thumbPoseParams = null;
function applyLocalDelta(entry, side, fname, segSuffix, eulerDeg) {
  const hb = side + fname + segSuffix;
  const raw = entry.vrm.humanoid.getRawBoneNode(hb);
  if (!raw) return;
  const snap = entry.rawSnapshot.find(s => s.node === raw);
  const qDelta = new THREE.Quaternion().setFromEuler(new THREE.Euler(
    THREE.MathUtils.degToRad(eulerDeg[0] || 0),
    THREE.MathUtils.degToRad(eulerDeg[1] || 0),
    THREE.MathUtils.degToRad(eulerDeg[2] || 0),
    'XYZ'));
  raw.quaternion.copy(snap.q).multiply(qDelta);
  syncRaw(entry);
}

function applyNamedPose(entry, name, sides = ['left', 'right']) {
  resetRaw(entry);
  entry.vrm.humanoid.autoUpdateHumanBones = false;
  syncRaw(entry);
  for (const side of sides) {
    const sg = side === 'left' ? 1 : -1;
    const apply4 = (f, angs) => {
      const segs = ['Proximal', 'Intermediate', 'Distal'];
      for (let i = 0; i < 3; i++) applyLocalDelta(entry, side, f, segs[i], [angs[i], 0, 0]);
    };
    const applyThumbTP = (tp) => {
      applyLocalDelta(entry, side, 'Thumb', 'Metacarpal', tp.cmc);
      applyLocalDelta(entry, side, 'Thumb', 'Proximal', [tp.mcpX, 0, 0]);
      applyLocalDelta(entry, side, 'Thumb', 'Distal', [tp.ipX, 0, 0]);
    };
    if (name === 'rest') continue;
    if (name === 'spread') {
      // splay around local Z (sign computed from rest world local X axis so finger moves laterally away from middle)
      const splayDeg = { Thumb: 30, Index: 20, Middle: 0, Ring: -18, Little: -30 };
      const extDeg = { Thumb: -6, Index: -6, Middle: -8, Ring: -6, Little: -4 };
      for (const f of ['Thumb', 'Index', 'Middle', 'Ring', 'Little']) {
        const seg0 = f === 'Thumb' ? 'Metacarpal' : 'Proximal';
        const raw = entry.vrm.humanoid.getRawBoneNode(side + f + seg0);
        if (!raw) continue;
        syncRaw(entry);
        const Rw = raw.getWorldQuaternion(new THREE.Quaternion());
        const col0 = new THREE.Vector3(1, 0, 0).applyQuaternion(Rw); // local X in world
        // rotating around local Z by +deg moves local Y toward -localX => world move dir ~ -col0
        const moveDir = col0.clone().negate();
        // desired lateral direction: away from middle finger (for thumb +Z, index +Z, ring -Z, little -Z)
        const want = new THREE.Vector3(0, 0, (f === 'Thumb' || f === 'Index') ? 1 : -1);
        const signZ = moveDir.dot(want) >= 0 ? 1 : -1;
        applyLocalDelta(entry, side, f, seg0, [extDeg[f], 0, splayDeg[f] === 0 ? 0 : signZ * Math.abs(splayDeg[f])]);
      }
      continue;
    }
    if (name === 'half') {
      apply4('Index', [30, 42, 28]); apply4('Middle', [34, 46, 30]); apply4('Ring', [38, 50, 32]); apply4('Little', [40, 52, 34]);
      const tpF = thumbPoseParams.halfThumb[side];
      applyThumbTP({ cmc: tpF.cmc.map(v => v * 0.55), mcpX: tpF.mcpX * 0.5, ipX: tpF.ipX * 0.5 });
      continue;
    }
    if (name === 'fist') {
      apply4('Index', [55, 70, 45]); apply4('Middle', [55, 70, 45]); apply4('Ring', [55, 70, 45]); apply4('Little', [55, 70, 45]);
      applyThumbTP(thumbPoseParams.fistThumb[side]);
      continue;
    }
    if (name === 'fistSoft') {
      apply4('Index', [46, 60, 38]); apply4('Middle', [50, 64, 40]); apply4('Ring', [52, 66, 42]); apply4('Little', [54, 68, 44]);
      applyThumbTP(thumbPoseParams.fistThumb[side]);
      continue;
    }
    if (name === 'opposition') {
      apply4('Index', thumbPoseParams.indexForOppDeg || [20, 28, 18]);
      applyThumbTP(thumbPoseParams.opposition[side]);
      continue;
    }
    if (name === 'single_index') { apply4('Index', [45, 60, 40]); continue; }
    if (name === 'single_middle') { apply4('Middle', [45, 60, 40]); continue; }
    if (name === 'single_ring') { apply4('Ring', [45, 60, 40]); continue; }
    if (name === 'single_little') { apply4('Little', [48, 62, 42]); continue; }
    if (name === 'single_thumb') { applyThumbTP(thumbPoseParams.singleThumb[side]); continue; }
  }
  syncRaw(entry);
}

// Camera fitting in ortho given world points and desired screen basis (rightVec, upVec) and view dir
function fitOrthoToPoints(points, rightVec, upVec, margin = 1.15, fixedHalfW = null) {
  const r = new THREE.Vector3().fromArray(rightVec).normalize();
  const u = new THREE.Vector3().fromArray(upVec).normalize();
  // orthonormalize u perpendicular to view back = r x u
  const back = new THREE.Vector3().crossVectors(r, u).normalize();
  u.crossVectors(back, r).normalize();
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  for (const p of points) {
    const v = new THREE.Vector3().fromArray(p);
    const x = v.dot(r), y = v.dot(u);
    minX = Math.min(minX, x); maxX = Math.max(maxX, x);
    minY = Math.min(minY, y); maxY = Math.max(maxY, y);
  }
  const cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
  const center = r.clone().multiplyScalar(cx).addScaledVector(u, cy);
  let halfW;
  if (fixedHalfW) halfW = fixedHalfW;
  else {
    const spanX = (maxX - minX) * 0.5 * margin;
    const spanY = (maxY - minY) * 0.5 * margin;
    halfW = Math.max(spanX, spanY * (W / H), 0.012);
  }
  return { target: center.toArray(), right: r.toArray(), up: u.toArray(), halfW };
}

// Hand closeup focus points: skinned positions of vertices in hand region of a side
let handVertsBySide = null;
function ensureHandVerts() {
  if (handVertsBySide) return;
  handVertsBySide = { left: [], right: [] };
  const p = S.cand.mainMesh.geometry.attributes.position.array;
  for (let i = 0; i < p.length / 3; i++) {
    const x = p[i*3], y = p[i*3+1];
    if (x > 0.335 && y > 0.235 && y < 0.30) handVertsBySide.left.push(i);
    if (x < -0.335 && y > 0.235 && y < 0.30) handVertsBySide.right.push(i);
  }
}

// Orient hand (both base and cand identically) so palm normal points along desired world dir and finger dir along desired world dir
function orientHand(entry, side, targetPalmDirWorld, targetFingerDirWorld) {
  entry.vrm.humanoid.autoUpdateHumanBones = false;
  syncRaw(entry);
  const hRaw = entry.vrm.humanoid.getRawBoneNode(side + 'Hand');
  // Measure current finger direction from proximal head to fingertip vertex on skinned mesh (robust on base too where finger bones don't exist!)
  // Use a fixed set of distal skin vertices on middle finger for base/cand alignment so base and cand receive IDENTICAL wrist rotation:
  // Use FingerSegmentsWorld middle segment rest positions transformed by current Hand matrix relative to rest Hand matrix!
  ensureHandFrameRest();
  const mRest = handFrameRest[side];
  const qCur = hRaw.getWorldQuaternion(new THREE.Quaternion());
  const dqHand = qCur.clone().multiply(mRest.qHandRest.clone().invert());
  const fCur = mRest.fDir.clone().applyQuaternion(dqHand).normalize();
  const pCur = mRest.palmN.clone().applyQuaternion(dqHand).normalize();

  // Step 1: align palmN to targetPalmDirWorld (rotate around world axis cross(pCur, targetPalm))
  const tp = new THREE.Vector3().fromArray(targetPalmDirWorld).normalize();
  const tf = new THREE.Vector3().fromArray(targetFingerDirWorld);
  const ax1 = new THREE.Vector3().crossVectors(pCur, tp);
  if (ax1.lengthSq() > 1e-12) {
    const ang1 = Math.acos(Math.max(-1, Math.min(1, pCur.dot(tp))));
    rotateRawWorld(hRaw, ax1.normalize(), ang1);
  }
  // Step 2: rotate around new palmN so fCur aligns to projected targetFinger
  syncRaw(entry);
  const qCur2 = hRaw.getWorldQuaternion(new THREE.Quaternion());
  const dqHand2 = qCur2.clone().multiply(mRest.qHandRest.clone().invert());
  const fCur2 = mRest.fDir.clone().applyQuaternion(dqHand2).normalize();
  const pNow = mRest.palmN.clone().applyQuaternion(dqHand2).normalize();
  const tfP = tf.clone().addScaledVector(pNow, -tf.dot(pNow)).normalize();
  const cr = new THREE.Vector3().crossVectors(fCur2, tfP);
  const sinA = cr.length();
  const cosA = fCur2.dot(tfP);
  let ang2 = Math.atan2(sinA, cosA);
  if (cr.dot(pNow) < 0) ang2 = -ang2;
  rotateRawWorld(hRaw, pNow, ang2);
  syncRaw(entry);
}

// Canonical hand close-up view: for a given side, place hand palm facing cameraDir and fingers pointing up-screen (or right-screen)
function prepHandCloseup(poseName, side = 'left', viewKind = 'palm', margin = 1.18) {
  ensureHandVerts();
  const sgn = side === 'left' ? 1 : -1;
  for (const which of ['base', 'cand']) {
    const e = S[which];
    applyNamedPose(e, poseName, [side]);
    // Orient hand in world so fingers point +X_world and palm faces:
    //   palm view -> palm (-Y local world) rotated so palm faces +Z_world (toward camera at +Z) OR use explicit view basis!
    // Simpler: keep hand in world rest orientation except for poses where palm faces -Y, and choose camera basis per viewKind!
    // Rest world: fingers along +sgn*X, palm normal -Y, thumb at +Z.
    //   viewKind 'palm': camera at -Y looking +Y; choose right = [sgn,0,0] (fingers to the right), up = [0,0,1] (thumb up on screen for left; for right thumb also +Z so thumb up on screen!)
    //   viewKind 'back': camera at +Y looking -Y; choose right = [sgn,0,0] (fingers right), up = [0,0,-1] (anatomical flip around X axis)
    //   viewKind 'obliquePalm': camera from [sgn*0.35, -0.78, 0.52] looking at hand, up chosen so fingers point up-right nicely
    //   viewKind 'sideThumb': camera from thumb side +Z, right = [sgn,0,0], up = [0,1,0]
    //   viewKind 'sidePinky': camera from -Z, right = [sgn,0,0], up = [0,-1,0]
  }
  // Collect union skinned bbox of side hand vertices across base and cand
  const pts = [];
  for (const which of ['base', 'cand']) {
    const arr = cpuSkin(S[which]);
    for (const i of handVertsBySide[side]) pts.push([arr[i*3], arr[i*3+1], arr[i*3+2]]);
  }
  // Also include forearm wrist segment slightly (x from wrist-0.015) for context
  let target, right, up, halfW;
  if (viewKind === 'palm') {
    right = [sgn, 0, 0]; up = [0, 0, 1];
    const f = fitOrthoToPoints(pts, right, up, margin);
    target = f.target; halfW = f.halfW;
    // view direction toward camera is cross(right, up) = [sgn,0,0] x [0,0,1] = [0, -sgn, 0]? compute: (sgn,0,0)x(0,0,1) = (0*1-0*0, 0*0-sgn*1, 0) = (0, -sgn, 0). For left (sgn=1) that's -Y (palm side)! For right (sgn=-1) that's +Y (back side)!
    // So for right palm we want back = -Y -> cross(right, up) must be -Y -> right = [sgn,0,0] gives (0,-sgn,0); for sgn=-1 that's +Y -> set up = [0,0,-1] for right palm OR flip right/up:
    // Keep thumb up on screen for BOTH hands in palm view: camera back must be -Y (palm normal).
    // back = cross(right, up) = -Y. If up = [0,0,1] (thumb +Z up), cross(right, [0,0,1]) = [0,-1,0] requires right = [1,0,0] ALWAYS!
    // Then for left hand (+X fingers) fingers point right; for right hand (-X fingers) fingers point left (anatomically natural: palms facing you, thumbs up!).
    right = [1, 0, 0]; up = [0, 0, 1];
    const f2 = fitOrthoToPoints(pts, right, up, margin);
    target = f2.target; halfW = f2.halfW;
  } else if (viewKind === 'back') {
    // back = +Y, up = [0,0,-1] -> cross([1,0,0],[0,0,-1]) = [0,1,0] = +Y! So right=[1,0,0], up=[0,0,-1] gives camera at +Y (back of hand), fingers right for left / left for right.
    right = [1, 0, 0]; up = [0, 0, -1];
    const f2 = fitOrthoToPoints(pts, right, up, margin);
    target = f2.target; halfW = f2.halfW;
  } else if (viewKind === 'obliquePalm') {
    // Camera direction from palm-front-thumb side: back vector b = normalize([sgn*0.25, -0.85, 0.45]); choose screen up so fingers point mostly up
    const b = new THREE.Vector3(sgn * 0.22, -0.86, 0.46).normalize();
    const fAxis = new THREE.Vector3(sgn, 0.05, 0).normalize();
    // screen up = component of finger axis perpendicular to b
    const u = fAxis.clone().addScaledVector(b, -fAxis.dot(b)).normalize();
    const r = new THREE.Vector3().crossVectors(u, b).normalize(); // check cross(r,u) = b: r = u x b -> r x u = (u x b) x u = b -> yes!
    right = r.toArray(); up = u.toArray();
    const f2 = fitOrthoToPoints(pts, right, up, margin);
    target = f2.target; halfW = f2.halfW;
  } else if (viewKind === 'obliqueBack') {
    const b = new THREE.Vector3(sgn * 0.25, 0.86, 0.44).normalize();
    const fAxis = new THREE.Vector3(sgn, 0.05, 0).normalize();
    const u = fAxis.clone().addScaledVector(b, -fAxis.dot(b)).normalize();
    const r = new THREE.Vector3().crossVectors(u, b).normalize();
    right = r.toArray(); up = u.toArray();
    const f2 = fitOrthoToPoints(pts, right, up, margin);
    target = f2.target; halfW = f2.halfW;
  } else if (viewKind === 'flexSide' || viewKind === 'flexPalm45' || viewKind === 'curlPlane') {
    // View along finger flexion hinge axis (curl plane normal) tilted toward palm so knuckle bends are face-on!
    ensureHandFrameRest();
    // flexion axis in rest world for finger direction fRest and palmN:
    const fRest = new THREE.Vector3(sgn, 0.04, 0.08).normalize();
    const palmN = handFrameRest[side].palmN.clone(); // [0,-1,0]ish
    let ax = new THREE.Vector3().crossVectors(fRest, palmN).normalize(); // hinge axis
    // choose view direction toward camera: along ax with positive Z (front of character) preferred
    let bAxis = ax.clone();
    if (bAxis.z < 0) bAxis.negate(); // now points roughly +Z (thumb/front side) for left, check right too
    // For right hand, fingers point -X; we want screen right to be finger direction [sgn,0,0] and camera on curl-plane side.
    // camera toward viewer = cross(right, up). Choose b = bAxis tilted by palmN so palm surface visible:
    let b;
    if (viewKind === 'curlPlane') b = bAxis.clone().multiplyScalar(0.97).addScaledVector(palmN, 0.24).normalize();
    else if (viewKind === 'flexPalm45') b = bAxis.clone().multiplyScalar(0.72).addScaledVector(palmN, 0.69).normalize();
    else b = bAxis.clone().multiplyScalar(0.86).addScaledVector(palmN, 0.50).normalize();
    // screen right = projection of finger outward axis [sgn,0,0] perpendicular to b
    const fAxis = new THREE.Vector3(sgn, 0, 0);
    const r = fAxis.clone().addScaledVector(b, -fAxis.dot(b)).normalize();
    const u = new THREE.Vector3().crossVectors(b, r).normalize(); // b = r x u -> r x (b x r) = b yes!
    right = r.toArray(); up = u.toArray();
    const f2 = fitOrthoToPoints(pts, right, up, margin);
    target = f2.target; halfW = f2.halfW;
  } else if (viewKind === 'thumbOppView') {
    // View thumb opposition from front-palm oblique so thumb arc swinging toward index (-Z) and palm (-Y) is clearly seen
    ensureHandFrameRest();
    const b = new THREE.Vector3(sgn * 0.52, -0.48, 0.71).normalize();
    const fAxis = new THREE.Vector3(sgn * 0.75, -0.15, -0.45).normalize();
    const r = fAxis.clone().addScaledVector(b, -fAxis.dot(b)).normalize();
    const u = new THREE.Vector3().crossVectors(b, r).normalize();
    right = r.toArray(); up = u.toArray();
    const f2 = fitOrthoToPoints(pts, right, up, margin);
    target = f2.target; halfW = f2.halfW;
  } else if (viewKind === 'sideY') {
    // View along Z (thumb side): screen right = [sgn,0,0] so fingers right, up = [0,1,0] (back up, palm down): cross([sgn,0,0],[0,1,0]) = [0,0,sgn] -> for left camera at +Z (thumb side), for right camera at -Z. Use right=[1,0,0], up=[0,1,0] -> back = +Z for both.
    right = [1, 0, 0]; up = [0, 1, 0];
    const f2 = fitOrthoToPoints(pts, right, up, margin);
    target = f2.target; halfW = f2.halfW;
  }
  // Add a bit of wrist context on left of bbox by shifting target slightly back toward wrist? Keep fit on hand vertices (includes palm from x=0.335).
  const camSpec = { target, right, up, halfW };
  window.__pairSpec = camSpec;
  return camSpec;
}

function renderPrepared(which) {
  attach(which);
  const c = window.__pairSpec;
  orthoView(c.target, c.right, c.up, c.halfW);
  renderer.render(scene, camera);
  return true;
}

function diffPixelsCurrentView() {
  renderPrepared('base');
  const gl = renderer.getContext();
  const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
  const a = new Uint8Array(w * h * 4);
  gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, a);
  renderPrepared('cand');
  const b = new Uint8Array(w * h * 4);
  gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, b);
  let maxDiff = 0, nDiff = 0;
  for (let i = 0; i < a.length; i += 4) {
    const d = Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i+1] - b[i+1]), Math.abs(a[i+2] - b[i+2]));
    if (d > 0) nDiff++;
    if (d > maxDiff) maxDiff = d;
  }
  return { maxChannelDiff: maxDiff, diffPixelCount: nDiff, totalPixels: w * h };
}

function getSkeletonProjection(side, which = 'cand', includeHandOrigin = true) {
  const e = S[which];
  resetRaw(e);
  const names = {
    Thumb: ['Metacarpal', 'Proximal', 'Distal'],
    Index: ['Proximal', 'Intermediate', 'Distal'],
    Middle: ['Proximal', 'Intermediate', 'Distal'],
    Ring: ['Proximal', 'Intermediate', 'Distal'],
    Little: ['Proximal', 'Intermediate', 'Distal'],
  };
  const out = {};
  for (const [fn, segs] of Object.entries(names)) {
    out[fn] = segs.map(sg => {
      const b = e.vrm.humanoid.getRawBoneNode(side + fn + sg);
      return projectPoint(b.getWorldPosition(new THREE.Vector3()).toArray());
    });
    // tip point: transform fingerSegmentsWorld tip by distal bone matrixWorld relative to rest
    const tipRest = rigData.fingerSegmentsWorld[side + fn + segs[2]][1];
    // At rest in this function, distal bone matrixWorld maps rest local point to world. Compute local point via inverse of rest world matrix:
    const bDist = e.vrm.humanoid.getRawBoneNode(side + fn + segs[2]);
    const localTip = new THREE.Vector3().fromArray(tipRest).applyMatrix4(bDist.matrixWorld.clone().invert());
    // Since resetRaw above, bDist is at rest -> localTip is bind-local point; for posed skeleton projection we need posed positions too!
    out[fn + '_tip'] = projectPoint(bDist.localToWorld(localTip.clone()).toArray());
  }
  if (includeHandOrigin) {
    out.Hand = projectPoint(e.vrm.humanoid.getRawBoneNode(side + 'Hand').getWorldPosition(new THREE.Vector3()).toArray());
  }
  return out;
}

function getPosedSkeletonPoints(side) {
  // Returns 3D world positions of finger joint heads and tip in CURRENT pose of S.cand (without reset)
  const e = S.cand;
  syncRaw(e);
  const segsMap = {
    Thumb: ['Metacarpal', 'Proximal', 'Distal'],
    Index: ['Proximal', 'Intermediate', 'Distal'],
    Middle: ['Proximal', 'Intermediate', 'Distal'],
    Ring: ['Proximal', 'Intermediate', 'Distal'],
    Little: ['Proximal', 'Intermediate', 'Distal'],
  };
  const res = {};
  for (const [fn, segs] of Object.entries(segsMap)) {
    const pts3 = segs.map(sg => e.vrm.humanoid.getRawBoneNode(side + fn + sg).getWorldPosition(new THREE.Vector3()));
    const bDist = e.vrm.humanoid.getRawBoneNode(side + fn + segs[2]);
    // bind-local tip computed via IBM of distal joint in skeleton: boneInverses slot!
    const slot = e.mainMesh.skeleton.bones.indexOf(bDist);
    const bindInv = e.mainMesh.skeleton.boneInverses[slot];
    const localInBone = new THREE.Vector3().fromArray(rigData.fingerSegmentsWorld[side + fn + segs[2]][1]).applyMatrix4(bindInv);
    // Wait: boneInverses maps mesh bind space -> bone local at bind; at posed state, world pos = bone.matrixWorld * boneInverse * bindPos!
    const tipW = new THREE.Vector3().fromArray(rigData.fingerSegmentsWorld[side + fn + segs[2]][1]).applyMatrix4(bindInv).applyMatrix4(bDist.matrixWorld);
    pts3.push(tipW);
    res[fn] = pts3.map(p => p.toArray());
  }
  res.Hand = e.vrm.humanoid.getRawBoneNode(side + 'Hand').getWorldPosition(new THREE.Vector3()).toArray();
  return res;
}

function projectPoints3D(pts3Arr) {
  return pts3Arr.map(p => projectPoint(p));
}

function vaSettingsForKey(key) {
  const A = presets.actions;
  if (key === 'pose-heart') return { settings: A['pose-heart'].animation.hand, elapsed: 0.6, strength: 1.0, duration: A['pose-heart'].seconds || 3.6 };
  if (key === 'wave') return { settings: A['wave'].animation.hand, elapsed: 0.22, strength: 1.0, duration: A['wave'].seconds || 2.7 };
  if (key === 'kiss') return { settings: A['kiss'].animation.hand, elapsed: 0.3, strength: 1.0, duration: A['kiss'].seconds || 2.6 };
  if (key === 'dance') return { settings: A['dance'].animation.hand, elapsed: 0.45, strength: 1.0, duration: A['dance'].seconds || 4.0 };
  if (key === 'palmup-curl') {
    return {
      settings: {
        mode: 'aim',
        mirror: {
          from: { anchor: 'center', offset: [0, -0.10, 0.76], gap: 0.85 },
          bend: [0.9, -0.5, 0.2],
          fingers: [0.88, 0.30, 0.0],
          palm: [0, 1, 0],
          curl: [0.85, 0.10],
        },
      },
      elapsed: 0.5, strength: 1.0, duration: 3.0,
    };
  }
  if (key === 'soft-curl') {
    return {
      settings: {
        mode: 'aim',
        right: {
          from: { anchor: 'shoulder', offset: [-0.32, 0.04, 1.35] },
          bend: [0.7, -0.5, 0.1],
          fingers: [0.90, 0.32, 0],
          palm: [0, 0.85, 0.5],
          curl: [0.38, 0.045],
        },
      },
      elapsed: 0.5, strength: 1.0, duration: 3.0,
    };
  }
  throw new Error('Unknown VA key ' + key);
}

function edgeStretchInRegion(entry, afterArr, regionSet) {
  const m = entry.mainMesh;
  const idx = m.geometry.index.array;
  const rest = m.geometry.attributes.position.array;
  let maxS = 1, sumS = 0, n = 0;
  for (let t = 0; t < idx.length; t += 3) {
    const a = idx[t], b = idx[t+1], c = idx[t+2];
    if (!(regionSet.has(a) && regionSet.has(b) && regionSet.has(c))) continue;
    for (const [p, q] of [[a,b],[b,c],[c,a]]) {
      const l0 = Math.hypot(rest[p*3]-rest[q*3], rest[p*3+1]-rest[q*3+1], rest[p*3+2]-rest[q*3+2]);
      if (l0 < 0.001) continue;
      const l1 = Math.hypot(afterArr[p*3]-afterArr[q*3], afterArr[p*3+1]-afterArr[q*3+1], afterArr[p*3+2]-afterArr[q*3+2]);
      const r = l1 / l0;
      maxS = Math.max(maxS, r, 1 / r);
      sumS += Math.max(r, 1 / r);
      n++;
    }
  }
  return { maxEdgeStretchRatio: +maxS.toFixed(3), meanEdgeStretchRatio: +(sumS / Math.max(1, n)).toFixed(4), edgeCount: n, minOriginalEdgeLengthMeters: 0.0008 };
}

window.__suite = {
  async init() {
    rigData = await (await fetch('/finger-rig-data.json')).json();
    presets = await (await fetch('/action-presets.json')).json();
    thumbPoseParams = await (await fetch('/thumb_pose_params.json')).json();
    S.base = await loadOne('/base.vrm', 'base');
    S.cand = await loadOne('/cand.vrm', 'cand');
    resetRaw(S.base); resetRaw(S.cand);
    window.__restSkin = { base: cpuSkin(S.base), cand: cpuSkin(S.cand) };
    ensureHandFrameRest();
    return {
      baseSha256: S.base.sha256, candSha256: S.cand.sha256,
      baseBytes: S.base.byteSize, candBytes: S.cand.byteSize,
      baseWarnings: S.base.loadWarnings, candWarnings: S.cand.loadWarnings,
      baseErrors: S.base.loadErrors, candErrors: S.cand.loadErrors,
    };
  },

  runNumeric() {
    const out = {};
    out.load = {
      baseWarnings: S.base.loadWarnings, candWarnings: S.cand.loadWarnings,
      baseErrors: S.base.loadErrors, candErrors: S.cand.loadErrors,
      baseHumanBones: Object.keys(S.base.vrm.humanoid.humanBones).length,
      candHumanBones: Object.keys(S.cand.vrm.humanoid.humanBones).length,
      baseSkinBones: S.base.mainMesh.skeleton.bones.length,
      candSkinBones: S.cand.mainMesh.skeleton.bones.length,
      candFingerNormalizedFound: FINGER30.filter(n => !!S.cand.vrm.humanoid.getNormalizedBoneNode(n)).length,
      candFingerRawFound: FINGER30.filter(n => !!S.cand.vrm.humanoid.getRawBoneNode(n)).length,
      baseFingerNormalizedFound: FINGER30.filter(n => !!S.base.vrm.humanoid.getNormalizedBoneNode(n)).length,
      candAll52NormalizedFound: ORIG22.concat(FINGER30).every(n => !!S.cand.vrm.humanoid.getNormalizedBoneNode(n)),
      candAll52RawFound: ORIG22.concat(FINGER30).every(n => !!S.cand.vrm.humanoid.getRawBoneNode(n)),
    };

    // Rest LBS identity base vs cand over all vertices (both meshes)
    resetRaw(S.base); resetRaw(S.cand);
    const pB0 = cpuSkin(S.base, 'mainMesh'), pC0 = cpuSkin(S.cand, 'mainMesh');
    const mB0 = cpuSkin(S.base, 'mouthMesh'), mC0 = cpuSkin(S.cand, 'mouthMesh');
    let maxRestDiff = 0, maxMouthDiff = 0;
    for (let i = 0; i < pB0.length; i++) maxRestDiff = Math.max(maxRestDiff, Math.abs(pB0[i] - pC0[i]));
    for (let i = 0; i < mB0.length; i++) maxMouthDiff = Math.max(maxMouthDiff, Math.abs(mB0[i] - mC0[i]));
    const modSetR = new Set(rigData.vertices.map(v => v.index));
    let maxRestUnmod = 0;
    for (let i = 0; i < pB0.length / 3; i++) {
      if (modSetR.has(i)) continue;
      const d = Math.hypot(pC0[i*3]-pB0[i*3], pC0[i*3+1]-pB0[i*3+1], pC0[i*3+2]-pB0[i*3+2]);
      if (d > maxRestUnmod) maxRestUnmod = d;
    }
    out.restIdentity = {
      unmodifiedVerticesMaxSkinDiffMeters: maxRestUnmod,
      mainMeshMaxVertexDiffMeters: maxRestDiff,
      mouthMeshMaxVertexDiffMeters: maxMouthDiff,
      restVertexCountChecked: pB0.length / 3,
    };

    // 52 IBM identity and first 22 bone equality on loaded skeleton
    const skC = S.cand.mainMesh.skeleton, skB = S.base.mainMesh.skeleton;
    let maxIbmIdentErr = 0;
    const mTmp = new THREE.Matrix4();
    for (let i = 0; i < skC.bones.length; i++) {
      mTmp.multiplyMatrices(skC.bones[i].matrixWorld, skC.boneInverses[i]);
      const el = mTmp.elements;
      for (let k = 0; k < 16; k++) {
        const ref = (k % 5 === 0) ? 1 : 0;
        maxIbmIdentErr = Math.max(maxIbmIdentErr, Math.abs(el[k] - ref));
      }
    }
    let ibmFirst22MaxDiff = 0, orig22LocalMaxDiff = 0;
    for (let i = 0; i < 22; i++) {
      for (let k = 0; k < 16; k++) ibmFirst22MaxDiff = Math.max(ibmFirst22MaxDiff, Math.abs(skB.boneInverses[i].elements[k] - skC.boneInverses[i].elements[k]));
    }
    const perBoneO22 = {};
    resetRaw(S.base); resetRaw(S.cand);
    for (const k of ORIG22) {
      const rb = S.base.vrm.humanoid.getRawBoneNode(k), rc = S.cand.vrm.humanoid.getRawBoneNode(k);
      const sb = S.base.rawSnapshot.find(s => s.node === rb);
      const sc = S.cand.rawSnapshot.find(s => s.node === rc);
      const dp = Math.max(rb.position.distanceTo(sb.p), rc.position.distanceTo(sc.p));
      const dq = Math.max(rb.quaternion.angleTo(sb.q), rc.quaternion.angleTo(sc.q));
      const ds = Math.max(rb.scale.distanceTo(sb.s), rc.scale.distanceTo(sc.s));
      const dSnap = sb.p.distanceTo(sc.p) + sb.q.angleTo(sc.q);
      perBoneO22[k] = [+dp.toExponential(2), +dq.toExponential(2), +dSnap.toExponential(2)];
      orig22LocalMaxDiff = Math.max(orig22LocalMaxDiff, dp, dq, ds);
    }
    out.skeletonLoadedChecks = {
      maxBoneMatrixWorldTimesIBMMinusIdentityErrorAtRest52: maxIbmIdentErr,
      first22BoneInversesMaxDiffLoaded: ibmFirst22MaxDiff,
      original22RawBoneTRSMaxDiffAtRest: orig22LocalMaxDiff, perBoneOrig22Diff: perBoneO22,
    };

    // VA findFinger sweeps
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
      // Also run unmodified createHandRig to count knuckles non-null
      const hr = createHandRig(makeRigAndFindFinger(entry.vrm).rig, entry.root, findFinger, basisVA);
      let knNonNull = 0;
      for (const a of Object.values(hr.arms)) for (const j of a.knuckles) if (j) knNonNull++;
      return { validVRM1FingerCallsTotal: total, foundCount: found, handRigInitCallsTotal: rigCalls, handRigInitCallsFound: rigFound, createHandRigKnucklesNonNull: knNonNull, createHandRigKnucklesTotal: 8 };
    };
    out.vaFindFinger = { base: sweep(S.base), cand: sweep(S.cand) };

    // VA live hand gestures
    resetRaw(S.base); resetRaw(S.cand);
    window.__restHandWorld = { left: S.cand.vrm.humanoid.getRawBoneNode('leftHand').matrixWorld.clone(), right: S.cand.vrm.humanoid.getRawBoneNode('rightHand').matrixWorld.clone() };
    const hrRestTrue = {
      base: { left: S.base.vrm.humanoid.getRawBoneNode('leftHand').matrixWorld.clone(), right: S.base.vrm.humanoid.getRawBoneNode('rightHand').matrixWorld.clone() },
      cand: { left: S.cand.vrm.humanoid.getRawBoneNode('leftHand').matrixWorld.clone(), right: S.cand.vrm.humanoid.getRawBoneNode('rightHand').matrixWorld.clone() },
    };
    const vaKeys = ['pose-heart', 'palmup-curl', 'soft-curl', 'wave', 'kiss', 'dance'];
    const vaRes = [];
    const modSet = new Set(rigData.vertices.map(v => v.index));
    const modArr = Array.from(modSet);
    const modSetObj = new Set(modArr);
    const handRegionSet = new Set(rigData.vertices.map(v => v.index));
    const posAttr = S.cand.mainMesh.geometry.attributes.position.array;
    for (const key of vaKeys) {
      const vs = vaSettingsForKey(key);
      const gr = { key, settings: vs.settings, elapsed: vs.elapsed };
      for (const which of ['base', 'cand']) {
        const e = S[which];
        const hrRest = hrRestTrue[which];
        applyVA(e, vs.settings, vs.elapsed, vs.strength, vs.duration);
        const after = cpuSkin(e);
        const { findFinger } = makeRigAndFindFinger(e.vrm);
        let knNonNull = 0;
        const interAngles = [], proxAngles = [];
        for (const side of ['left', 'right']) for (const f of ['index', 'middle', 'ring', 'little']) {
          const kn = findFinger(side, f, 'Intermediate');
          if (kn) knNonNull++;
          const rawI = e.vrm.humanoid.getRawBoneNode(side + f[0].toUpperCase() + f.slice(1) + 'Intermediate');
          const rawP = e.vrm.humanoid.getRawBoneNode(side + f[0].toUpperCase() + f.slice(1) + 'Proximal');
          const snapI = e.rawSnapshot.find(s => s.node === rawI);
          const snapP = rawP ? e.rawSnapshot.find(s => s.node === rawP) : null;
          if (rawI && snapI) interAngles.push(+THREE.MathUtils.radToDeg(rawI.quaternion.angleTo(snapI.q)).toFixed(2));
          if (rawP && snapP) proxAngles.push(+THREE.MathUtils.radToDeg(rawP.quaternion.angleTo(snapP.q)).toFixed(2));
        }
        let maxResid = 0;
        // Compute finger skin positions expressed in current Hand bone local frame vs their raw-rest Hand-local positions (isolates finger articulation from arm/wrist motion)
        for (const side of ['left', 'right']) {
          const hCur = e.vrm.humanoid.getRawBoneNode(side + 'Hand');
          const invCur = hCur.matrixWorld.clone().invert();
          // rest hand local matrix at true GLB rest:
          const invRestH = new THREE.Matrix4().copy(e.rawSnapshot.find(s => s.node === e.vrm.humanoid.getRawBoneNode(side + 'Hand')).node.matrixWorld).invert();
          const hRestM = new THREE.Matrix4();
          // compute rest hand world matrix from rest snapshot parent chain (use captured restMatrix from window.__restHandWorld)
          const restHM = window.__restHandWorld[side];
          for (const idx of modArr) {
            const rx = window.__restSkin[which][idx * 3];
            if ((rx > 0) !== (side === 'left')) continue;
            const restLocal = new THREE.Vector3(window.__restSkin[which][idx*3], window.__restSkin[which][idx*3+1], window.__restSkin[which][idx*3+2]).applyMatrix4(restHM.clone().invert());
            const curLocal = new THREE.Vector3(after[idx*3], after[idx*3+1], after[idx*3+2]).applyMatrix4(invCur);
            maxResid = Math.max(maxResid, restLocal.distanceTo(curLocal));
          }
        }
        let nanCnt = 0;
        for (let i = 0; i < after.length; i++) if (!Number.isFinite(after[i])) nanCnt++;
        gr[which] = {
          knucklesNonNull: knNonNull,
          intermediateRawLocalAngleDeg: interAngles,
          proximalRawLocalAngleDeg: proxAngles,
          maxFingerResidualVsRigidWristMeters: +maxResid.toFixed(6),
          nanSkinnedComponents: nanCnt,
          edgeStretchHandRegion: edgeStretchInRegion(e, after, handRegionSet),
        };
      }
      vaRes.push(gr);
    }
    out.vaHandGesturesLive = vaRes;

    // Single bone isolation across all 30 finger bones via raw bone world-hinge 25 deg rotation
    const modifiedSet = new Set(rigData.vertices.map(v => v.index));
    ensureHandFrameRest();
    const isoResults = [];
    for (const hb of FINGER30) {
      const entry = S.cand;
      resetRaw(entry);
      entry.vrm.humanoid.autoUpdateHumanBones = false;
      const m = hb.match(/^(left|right)(Thumb|Index|Middle|Ring|Little)(Metacarpal|Proximal|Intermediate|Distal)$/);
      const side = m[1], fname = m[2];
      const segs = fname === 'Thumb' ? ['Metacarpal', 'Proximal', 'Distal'] : ['Proximal', 'Intermediate', 'Distal'];
      const fBones = new Set(segs.map(s => side + fname + s));
      const raw = entry.vrm.humanoid.getRawBoneNode(hb);
      const pHead = raw.getWorldPosition(new THREE.Vector3());
      // Hinge axis perpendicular to segment dir & palmN
      const segArr = rigData.fingerSegmentsWorld[hb];
      const segD = new THREE.Vector3().fromArray(segArr[1]).sub(new THREE.Vector3().fromArray(segArr[0])).normalize();
      let axisW = new THREE.Vector3().crossVectors(segD, handFrameRest[side].palmN).normalize();
      syncRaw(entry);
      const qParentInv = raw.parent.getWorldQuaternion(new THREE.Quaternion()).invert();
      const axisL = axisW.clone().applyQuaternion(qParentInv).normalize();
      raw.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(axisL, THREE.MathUtils.degToRad(25)));
      syncRaw(entry);
      const after = cpuSkin(entry);
      const restArr = window.__restSkin.cand;
      let maxNonModified = 0, maxOtherSide = 0, maxOverall = 0, movedVerts = 0;
      for (let i = 0; i < after.length / 3; i++) {
        const dx = after[i*3] - restArr[i*3], dy = after[i*3+1] - restArr[i*3+1], dz = after[i*3+2] - restArr[i*3+2];
        const d = Math.hypot(dx, dy, dz);
        if (d > maxOverall) maxOverall = d;
        if (d > 1e-6) movedVerts++;
        if (!modifiedSet.has(i)) maxNonModified = Math.max(maxNonModified, d);
        const rx = restArr[i*3];
        if ((side === 'left' && rx < -0.001) || (side === 'right' && rx > 0.001)) maxOtherSide = Math.max(maxOtherSide, d);
      }
      isoResults.push({ bone: hb, maxOverallDispMeters: +maxOverall.toFixed(6), movedVertexCount: movedVerts, nonModifiedVerticesMaxDispMeters: maxNonModified, oppositeHandMaxDispMeters: maxOtherSide });
    }
    out.singleBoneIsolation30 = {
      perBone: isoResults,
      minMaxOverallDispMeters: Math.min(...isoResults.map(r => r.maxOverallDispMeters)),
      maxNonModifiedVerticesDispMeters: Math.max(...isoResults.map(r => r.nonModifiedVerticesMaxDispMeters)),
      maxOppositeHandDispMeters: Math.max(...isoResults.map(r => r.oppositeHandMaxDispMeters)),
      all30MoveOwnSkin: isoResults.every(r => r.maxOverallDispMeters > 0.0008 && r.movedVertexCount > 15),
    };

    // Also test via normalized humanBones channel (vrm.humanoid.getNormalizedBoneNode(hb).quaternion + vrm.update) for all 30 bones
    let normPassCount = 0, normMaxOutside = 0;
    ensureHandFrameRest();
    for (const hb of FINGER30) {
      const entry = S.cand;
      resetRaw(entry);
      entry.vrm.humanoid.autoUpdateHumanBones = true;
      const nb = entry.vrm.humanoid.getNormalizedBoneNode(hb);
      const m2 = hb.match(/^(left|right)(Thumb|Index|Middle|Ring|Little)/);
      const sideN = m2[1], fnameN = m2[2];
      const segArrN = rigData.fingerSegmentsWorld[hb];
      const segDN = new THREE.Vector3().fromArray(segArrN[1]).sub(new THREE.Vector3().fromArray(segArrN[0])).normalize();
      const axWN = new THREE.Vector3().crossVectors(segDN, handFrameRest[sideN].palmN).normalize();
      const testVN = segDN.clone().applyAxisAngle(axWN, 0.05);
      if (testVN.dot(handFrameRest[sideN].palmN) < segDN.dot(handFrameRest[sideN].palmN)) axWN.negate();
      const qDeltaW = new THREE.Quaternion().setFromAxisAngle(axWN, THREE.MathUtils.degToRad(25));
      entry.root.updateMatrixWorld(true);
      const qParW = nb.parent.getWorldQuaternion(new THREE.Quaternion());
      const qDeltaLocal = qParW.clone().invert().multiply(qDeltaW).multiply(qParW);
      nb.quaternion.premultiply(qDeltaLocal);
      entry.vrm.update(0.016);
      syncRaw(entry);
      const after = cpuSkin(entry);
      const restArr = window.__restSkin.cand;
      let maxOverall = 0, maxUnmod = 0;
      for (let i = 0; i < after.length / 3; i++) {
        const d = Math.hypot(after[i*3]-restArr[i*3], after[i*3+1]-restArr[i*3+1], after[i*3+2]-restArr[i*3+2]);
        maxOverall = Math.max(maxOverall, d);
        if (!modifiedSet.has(i)) maxUnmod = Math.max(maxUnmod, d);
      }
      normMaxOutside = Math.max(normMaxOutside, maxUnmod);
      if (maxOverall > 0.0008 && maxUnmod < 1e-6) normPassCount++;
    }
    resetRaw(S.cand);
    out.normalizedChannel30 = { bonesMovingSkinWithZeroOutsideLeak: normPassCount, total: 30, maxUnmodifiedVertexDispMeters: normMaxOutside };

    // Articulation pose numeric checks & single-finger cross-finger interference
    const modBySideLeft = modArr.filter(i => posAttr[i*3] > 0);
    // Define core vertex sets per finger on cand from weights: vertices with >0.5 weight on that finger's phalanx bones
    const mGeom = S.cand.mainMesh.geometry;
    const jAttr = mGeom.attributes.skinIndex.array, wAttr = mGeom.attributes.skinWeight.array;
    const boneSlot = hb => skC.bones.indexOf(S.cand.vrm.humanoid.getRawBoneNode(hb));
    const fingerCoreSets = {};
    for (const side of ['left', 'right']) {
      for (const fname of ['Thumb', 'Index', 'Middle', 'Ring', 'Little']) {
        const segs = fname === 'Thumb' ? ['Metacarpal', 'Proximal', 'Distal'] : ['Proximal', 'Intermediate', 'Distal'];
        const slots = new Set(segs.map(sg => boneSlot(side + fname + sg)));
        const set = new Set();
        for (const i of modArr) {
          if ((posAttr[i*3] > 0) !== (side === 'left')) continue;
          let wf = 0;
          for (let k = 0; k < 4; k++) if (slots.has(jAttr[i*4+k])) wf += wAttr[i*4+k];
          if (wf > 0.5) set.add(i);
        }
        fingerCoreSets[side + '_' + fname] = set;
      }
    }
    const poseNames = ['spread', 'half', 'fist', 'opposition', 'single_index', 'single_middle', 'single_ring', 'single_little', 'single_thumb'];
    const poseMetrics = {};
    for (const pn of poseNames) {
      applyNamedPose(S.cand, pn, ['left', 'right']);
      const after = cpuSkin(S.cand);
      let nanCnt = 0;
      for (let i = 0; i < after.length; i++) if (!Number.isFinite(after[i])) nanCnt++;
      const fSingle = pn.startsWith('single_') ? pn.slice(7) : null;
      const fCap = fSingle ? fSingle[0].toUpperCase() + fSingle.slice(1) : null;
      let otherCoreMaxDisp = null;
      if (fCap) {
        otherCoreMaxDisp = 0;
        for (const fname of ['Thumb', 'Index', 'Middle', 'Ring', 'Little']) {
          if (fname === fCap) continue;
          for (const i of fingerCoreSets['left_' + fname]) {
            const d = Math.hypot(after[i*3]-pC0[i*3], after[i*3+1]-pC0[i*3+1], after[i*3+2]-pC0[i*3+2]);
            otherCoreMaxDisp = Math.max(otherCoreMaxDisp, d);
          }
        }
      }
      poseMetrics[pn] = {
        maxVertexDispMeters: +(function(){ let m=0; for (let i=0; i<after.length/3; i++) { const d = Math.hypot(after[i*3]-pC0[i*3], after[i*3+1]-pC0[i*3+1], after[i*3+2]-pC0[i*3+2]); if (d>m) m=d; } return m; })().toFixed(5),
        nanSkinnedComponents: nanCnt,
        edgeStretchHandRegion: edgeStretchInRegion(S.cand, after, handRegionSet),
        otherFingerCoreMaxDispMeters: otherCoreMaxDisp === null ? null : +otherCoreMaxDisp.toFixed(6),
      };
    }
    out.articulationPosesNumeric = poseMetrics;

    // Expressions regression (morph target weights & CPU skin positions must be identical base vs cand)
    const exprRes = {};
    for (const ex of ['happy', 'surprised', 'aa', 'blink', 'sad']) {
      resetRaw(S.base); resetRaw(S.cand);
      S.base.vrm.humanoid.autoUpdateHumanBones = true;
      S.cand.vrm.humanoid.autoUpdateHumanBones = true;
      S.base.vrm.expressionManager.setValue(ex, 1.0);
      S.cand.vrm.expressionManager.setValue(ex, 1.0);
      S.base.vrm.expressionManager.update();
      S.cand.vrm.expressionManager.update();
      S.base.vrm.update(0.016);
      S.cand.vrm.update(0.016);
      syncRaw(S.base); syncRaw(S.cand);
      const a = cpuSkin(S.base), b = cpuSkin(S.cand);
      let md = 0;
      for (let i = 0; i < a.length; i++) md = Math.max(md, Math.abs(a[i] - b[i]));
      exprRes[ex] = { maxVertexDiffMeters: md };
    }
    out.expressionRegression = exprRes;

    resetRaw(S.base); resetRaw(S.cand);
    return out;
  },

  // Shot preparation APIs for runner
  prepRestCloseup(side = 'left', viewKind = 'palm') {
    return prepHandCloseup('rest', side, viewKind, 1.16);
  },
  render(which) { return renderPrepared(which); },
  diffRestPixels() { return diffPixelsCurrentView(); },
  diffRestPixelsNonMSAA() {
    const rt = new THREE.WebGLRenderTarget(W, H, { samples: 0 });
    const readBuf = (which) => {
      attach(which);
      const c = window.__pairSpec;
      orthoView(c.target, c.right, c.up, c.halfW);
      renderer.setRenderTarget(rt);
      renderer.render(scene, camera);
      const b = new Uint8Array(W * H * 4);
      renderer.readRenderTargetPixels(rt, 0, 0, W, H, b);
      renderer.setRenderTarget(null);
      return b;
    };
    const a = readBuf('base');
    const b = readBuf('cand');
    rt.dispose();
    let maxD = 0, nD = 0;
    for (let i = 0; i < a.length; i += 4) {
      const d = Math.max(Math.abs(a[i]-b[i]), Math.abs(a[i+1]-b[i+1]), Math.abs(a[i+2]-b[i+2]));
      if (d > 0) nD++;
      if (d > maxD) maxD = d;
    }
    return { maxChannelDiff: maxD, diffPixelCount: nD, totalPixels: W * H, identicalFraction: 1 - nD / (W * H) };
  },
  computeCurrentPixelStatsNonMSAA() {
    return this.diffRestPixelsNonMSAA();
  },
  getRestSkeletonScreen(side, which = 'cand') {
    const pts3 = getPosedSkeletonPoints(side);
    // apply to given which (reset first)
    const saved = [];
    for (const k of Object.keys(S)) if (k !== which) saved.push(k);
    // get positions from chosen entry at rest
    const e = S[which];
    resetRaw(e);
    const segsMap = { Thumb: ['Metacarpal', 'Proximal', 'Distal'], Index: ['Proximal', 'Intermediate', 'Distal'], Middle: ['Proximal', 'Intermediate', 'Distal'], Ring: ['Proximal', 'Intermediate', 'Distal'], Little: ['Proximal', 'Intermediate', 'Distal'] };
    const res = {};
    for (const [fn, segs] of Object.entries(segsMap)) {
      const bArr = segs.map(sg => e.vrm.humanoid.getRawBoneNode(side + fn + sg).getWorldPosition(new THREE.Vector3()).toArray());
      const tipRest = rigData.fingerSegmentsWorld[side + fn + segs[2]][1];
      bArr.push(tipRest);
      res[fn] = projectPoints3D(bArr);
    }
    res.Hand = projectPoints3D([e.vrm.humanoid.getRawBoneNode(side + 'Hand').getWorldPosition(new THREE.Vector3()).toArray()])[0];
    return res;
  },

  setThumbParam(key, side, obj) { thumbPoseParams[key][side] = obj; },
  applyThumbCustom(side, cmcEuler, mcpX, ipX) {
    applyLocalDelta(S.cand, side, 'Thumb', 'Metacarpal', cmcEuler);
    applyLocalDelta(S.cand, side, 'Thumb', 'Proximal', [mcpX, 0, 0]);
    applyLocalDelta(S.cand, side, 'Thumb', 'Distal', [ipX, 0, 0]);
    applyLocalDelta(S.base, side, 'Thumb', 'Metacarpal', cmcEuler);
  },
  refitSideCamera(side, bVec, upHint, margin = 1.15) {
    ensureHandVerts();
    const pts = [];
    for (const which of ['base', 'cand']) {
      const arr = cpuSkin(S[which]);
      for (const i of handVertsBySide[side]) pts.push([arr[i*3], arr[i*3+1], arr[i*3+2]]);
    }
    const b = new THREE.Vector3().fromArray(bVec).normalize();
    const uh = new THREE.Vector3().fromArray(upHint);
    const u = uh.clone().addScaledVector(b, -uh.dot(b)).normalize();
    const r = new THREE.Vector3().crossVectors(u, b).normalize();
    const f = fitOrthoToPoints(pts, r.toArray(), u.toArray(), margin);
    window.__pairSpec = { target: f.target, right: f.right, up: f.up, halfW: f.halfW };
    return window.__pairSpec;
  },
  prepThumbFlexOnly(side, cmcEuler, mcpX, ipX, idxFlex, bVec, upHint, margin = 1.15) {
    applyNamedPose(S.cand, 'rest', [side]);
    applyNamedPose(S.base, 'rest', [side]);
    S.cand.vrm.humanoid.autoUpdateHumanBones = false;
    S.base.vrm.humanoid.autoUpdateHumanBones = false;
    if (idxFlex) {
      for (let i = 0; i < 3; i++) applyLocalDelta(S.cand, side, 'Index', ['Proximal','Intermediate','Distal'][i], [idxFlex[i], 0, 0]);
      for (let i = 0; i < 3; i++) applyLocalDelta(S.base, side, 'Index', ['Proximal','Intermediate','Distal'][i], [idxFlex[i], 0, 0]);
    }
    applyLocalDelta(S.cand, side, 'Thumb', 'Metacarpal', cmcEuler);
    applyLocalDelta(S.cand, side, 'Thumb', 'Proximal', [mcpX, 0, 0]);
    applyLocalDelta(S.cand, side, 'Thumb', 'Distal', [ipX, 0, 0]);
    return this.refitSideCamera(side, bVec, upHint, margin);
  },
  prepThumbFlexOnlyRightSame(side, cmcEuler, mcpX, ipX, idxFlex, bVec, upHint, margin = 1.15) {
    // apply same to right hand as well (for both-hand renders)
    return this.prepThumbFlexOnly(side, cmcEuler, mcpX, ipX, idxFlex, bVec, upHint, margin);
  },

  prepCustomCam(poseName, side = 'left', bVec, upHint = [0, 1, 0], margin = 1.15, fixedHalfW = null) {
    ensureHandVerts();
    for (const which of ['base', 'cand']) applyNamedPose(S[which], poseName, [side]);
    const pts = [];
    for (const which of ['base', 'cand']) {
      const arr = cpuSkin(S[which]);
      for (const i of handVertsBySide[side]) pts.push([arr[i*3], arr[i*3+1], arr[i*3+2]]);
    }
    const b = new THREE.Vector3().fromArray(bVec).normalize();
    const uh = new THREE.Vector3().fromArray(upHint);
    const u = uh.clone().addScaledVector(b, -uh.dot(b)).normalize();
    const r = new THREE.Vector3().crossVectors(u, b).normalize();
    const f = fitOrthoToPoints(pts, r.toArray(), u.toArray(), margin);
    const halfW = fixedHalfW || f.halfW;
    window.__pairSpec = { target: f.target, right: f.right, up: f.up, halfW };
    return window.__pairSpec;
  },

  prepPoseBothCustom(poseName, bVec, upHint, margin = 1.15) {
    for (const side of ['left', 'right']) {
      applyNamedPose(S.cand, poseName, [side]);
      applyNamedPose(S.base, poseName, [side]);
    }
    const pts = [];
    for (const which of ['base', 'cand']) {
      const arr = cpuSkin(S[which]);
      for (let i = 0; i < arr.length / 3; i++) if (Math.abs(arr[i*3]) > 0.335 && arr[i*3+1] > 0.235 && arr[i*3+1] < 0.30) pts.push([arr[i*3], arr[i*3+1], arr[i*3+2]]);
    }
    const b = new THREE.Vector3().fromArray(bVec).normalize();
    const uh = new THREE.Vector3().fromArray(upHint);
    const u = uh.clone().addScaledVector(b, -uh.dot(b)).normalize();
    const r = new THREE.Vector3().crossVectors(u, b).normalize();
    const f = fitOrthoToPoints(pts, r.toArray(), u.toArray(), margin);
    window.__pairSpec = { target: f.target, right: f.right, up: f.up, halfW: f.halfW };
    return window.__pairSpec;
  },

  prepPose(poseName, side = 'left', viewKind = 'palm', margin = 1.15) {
    return prepHandCloseup(poseName, side, viewKind, margin);
  },
  prepPoseBothHands(poseName, viewKind = 'palm', margin = 1.1) {
    applyNamedPose(S.base, poseName, ['left', 'right']);
    applyNamedPose(S.cand, poseName, ['left', 'right']);
    // Fit around both hands
    const pts = [];
    for (const which of ['base', 'cand']) {
      const arr = cpuSkin(S[which]);
      for (let i = 0; i < arr.length / 3; i++) {
        if (Math.abs(arr[i*3]) > 0.335 && arr[i*3+1] > 0.235 && arr[i*3+1] < 0.30) pts.push([arr[i*3], arr[i*3+1], arr[i*3+2]]);
      }
    }
    let right = [1, 0, 0], up = [0, 0, 1];
    if (viewKind === 'back') { right = [1, 0, 0]; up = [0, 0, -1]; }
    const f = fitOrthoToPoints(pts, right, up, margin);
    window.__pairSpec = { target: f.target, right, up, halfW: f.halfW };
    return window.__pairSpec;
  },

  // Pose measurement for single finger labels: non-target finger core displacement in mm for left hand
  measureSingleInterference(poseName) {
    applyNamedPose(S.cand, poseName, ['left', 'right']);
    const after = cpuSkin(S.cand);
    const restArr = window.__restSkin.cand;
    const fMap = { single_index: 'Index', single_middle: 'Middle', single_ring: 'Ring', single_little: 'Little', single_thumb: 'Thumb' };
    const targetF = fMap[poseName];
    // non-target = all left-hand vertices x > 0.34 that are NOT in target finger's core (weight on target finger < 0.05)
    const skC = S.cand.mainMesh.skeleton;
    const segs = targetF === 'Thumb' ? ['Metacarpal', 'Proximal', 'Distal'] : ['Proximal', 'Intermediate', 'Distal'];
    const slots = new Set(segs.map(sg => skC.bones.indexOf(S.cand.vrm.humanoid.getRawBoneNode('left' + targetF + sg))));
    const jAttr = S.cand.mainMesh.geometry.attributes.skinIndex.array, wAttr = S.cand.mainMesh.geometry.attributes.skinWeight.array;
    let maxNonTargetAll = 0, maxOtherFingerCore = 0;
    for (const v of rigData.vertices) {
      const i = v.index;
      if (S.cand.mainMesh.geometry.attributes.position.array[i*3] < 0.34) continue;
      let wt = 0;
      for (let k = 0; k < 4; k++) if (slots.has(jAttr[i*4+k])) wt += wAttr[i*4+k];
      const d = Math.hypot(after[i*3]-restArr[i*3], after[i*3+1]-restArr[i*3+1], after[i*3+2]-restArr[i*3+2]);
      if (wt < 0.05) maxNonTargetAll = Math.max(maxNonTargetAll, d);
      if (wt < 0.001) maxOtherFingerCore = Math.max(maxOtherFingerCore, d);
    }
    return {
      maxVertexDispOutsideTargetFingerWeightsBelow05_mm: +(maxNonTargetAll * 1000).toFixed(3),
      maxDispVerticesWithTargetFingerWeightBelow0001_mm: +(maxOtherFingerCore * 1000).toFixed(3),
    };
  },

  getPosedSkeletonScreen(side, which = 'cand') {
    // Ensure camera is current (window.__pairSpec already set and render called)
    const e = S[which];
    const segsMap = { Thumb: ['Metacarpal', 'Proximal', 'Distal'], Index: ['Proximal', 'Intermediate', 'Distal'], Middle: ['Proximal', 'Intermediate', 'Distal'], Ring: ['Proximal', 'Intermediate', 'Distal'], Little: ['Proximal', 'Intermediate', 'Distal'] };
    const res = {};
    for (const [fn, segs] of Object.entries(segsMap)) {
      const bArr = segs.map(sg => e.vrm.humanoid.getRawBoneNode(side + fn + sg).getWorldPosition(new THREE.Vector3()).toArray());
      const bDist = e.vrm.humanoid.getRawBoneNode(side + fn + segs[2]);
      const slot = e.mainMesh.skeleton.bones.indexOf(bDist);
      const tipW = new THREE.Vector3().fromArray(rigData.fingerSegmentsWorld[side + fn + segs[2]][1])
        .applyMatrix4(e.mainMesh.skeleton.boneInverses[slot]).applyMatrix4(bDist.matrixWorld).toArray();
      bArr.push(tipW);
      res[fn] = projectPoints3D(bArr);
    }
    res.Hand = projectPoints3D([e.vrm.humanoid.getRawBoneNode(side + 'Hand').getWorldPosition(new THREE.Vector3()).toArray()])[0];
    return res;
  },

  prepExprView(exprName) {
    resetRaw(S.base); resetRaw(S.cand);
    for (const w of ['base', 'cand']) {
      S[w].vrm.humanoid.autoUpdateHumanBones = true;
      S[w].vrm.expressionManager.setValue(exprName, 1.0);
      S[w].vrm.expressionManager.update();
      S[w].vrm.update(0.016);
      syncRaw(S[w]);
    }
    const hp = S.cand.vrm.humanoid.getRawBoneNode('head').getWorldPosition(new THREE.Vector3());
    const target = [hp.x, hp.y + 0.01, hp.z];
    window.__pairSpec = { target, right: [1, 0, 0], up: [0, 1, 0], halfW: 0.075 };
    return window.__pairSpec;
  },

  prepVA(key, viewOpts) {
    const vs = vaSettingsForKey(key);
    applyVA(S.base, vs.settings, vs.elapsed, vs.strength, vs.duration);
    applyVA(S.cand, vs.settings, vs.elapsed, vs.strength, vs.duration);
    // Choose close-up view of specified side or both hands, or upper-body
    ensureHandVerts();
    if (viewOpts && viewOpts.mode === 'bothHands') {
      const pts = [];
      for (const which of ['base', 'cand']) {
        const arr = cpuSkin(S[which]);
        for (const side of ['left', 'right']) for (const i of handVertsBySide[side]) pts.push([arr[i*3], arr[i*3+1], arr[i*3+2]]);
      }
      const right = viewOpts.right || [1, 0, 0];
      const up = viewOpts.up || [0, 1, 0];
      const f = fitOrthoToPoints(pts, right, up, viewOpts.margin || 1.15);
      window.__pairSpec = { target: f.target, right: f.right, up: f.up, halfW: f.halfW };
      return { spec: window.__pairSpec, settings: vs.settings };
    } else if (viewOpts && viewOpts.mode === 'upperBody') {
      resetRaw(S.base); // noop
      const right = new THREE.Vector3().fromArray(viewOpts.right || [1, 0, 0]).normalize();
      const dir = new THREE.Vector3().fromArray(viewOpts.camDir || [0, 0.1, 1]).normalize();
      const up = new THREE.Vector3().crossVectors(dir, right).normalize();
      if (up.y < 0) up.negate();
      const r2 = new THREE.Vector3().crossVectors(up, dir).normalize();
      // Fit box around head/shoulders/hands
      const pts = [];
      for (const which of ['base', 'cand']) {
        const arr = cpuSkin(S[which]);
        for (let i = 0; i < arr.length / 3; i += 2) {
          if (arr[i*3+1] > 0.10) pts.push([arr[i*3], arr[i*3+1], arr[i*3+2]]);
        }
      }
      const f = fitOrthoToPoints(pts, r2.toArray(), up.toArray(), viewOpts.margin || 1.12);
      window.__pairSpec = { target: f.target, right: f.right, up: f.up, halfW: f.halfW };
      return { spec: window.__pairSpec, settings: vs.settings };
    } else {
      // close-up of hand region in current world coordinates of posed hands
      const side = (viewOpts && viewOpts.side) || 'left';
      const pts = [];
      for (const which of ['base', 'cand']) {
        const arr = cpuSkin(S[which]);
        for (const i of handVertsBySide[side]) pts.push([arr[i*3], arr[i*3+1], arr[i*3+2]]);
      }
      const camDir = new THREE.Vector3().fromArray((viewOpts && viewOpts.camDir) || [0, -1, 0]).normalize();
      const upTarget = new THREE.Vector3().fromArray((viewOpts && viewOpts.up) || [0, 0, 1]);
      const up = upTarget.clone().addScaledVector(camDir, -upTarget.dot(camDir)).normalize();
      const r = new THREE.Vector3().crossVectors(up, camDir).normalize();
      const f = fitOrthoToPoints(pts, r.toArray(), up.toArray(), (viewOpts && viewOpts.margin) || 1.2);
      window.__pairSpec = { target: f.target, right: f.right, up: f.up, halfW: f.halfW };
      return { spec: window.__pairSpec, settings: vs.settings };
    }
  },
};

window.__suiteReady = true;
