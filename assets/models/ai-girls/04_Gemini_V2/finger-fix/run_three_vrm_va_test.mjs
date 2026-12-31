#!/usr/bin/env node
/**
 * Reproducible three-vrm 3.7 + unmodified VA hand-gestures/hand-rig verification and A/B screenshot runner
 * for 04_Gemini_V2 finger bones.
 *
 * Usage:
 *   node run_three_vrm_va_test.mjs <base-upstream.vrm> <new-finger.vrm> <va-action-presets.json>
 *
 * Environment overrides:
 *   SITE_DIR (default ./va-test-site), OUT_DIR (default ./va-test-out)
 *   VITE_PORT (default 16472), NODE_MODULES_DIR (dir containing three / @pixiv/three-vrm / vite)
 *   PW_ENTRY (path to playwright index.js or package name; default 'playwright')
 *   CHROME_BIN (path to Chromium executable; default Playwright's chromium or ms-playwright chromium-1148)
 *   VA_DESKTOP_DIR (optional local dir containing unmodified hand-gestures.js / hand-rig.js / limb-ik.js;
 *                   otherwise fetched from https://raw.githubusercontent.com/yincongcyincong/VA/main/desktop/
 *                   and SHA-256 verified against the exact unmodified upstream hashes below)
 */
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const [baseVrmArg, newVrmArg, presetsArg] = process.argv.slice(2);
if (!baseVrmArg || !newVrmArg || !presetsArg) {
  console.error('Usage: node run_three_vrm_va_test.mjs <base-upstream.vrm> <new-finger.vrm> <va-action-presets.json>');
  process.exit(2);
}
const SITE_DIR = path.resolve(process.env.SITE_DIR || './va-test-site');
const OUT = path.resolve(process.env.OUT_DIR || './va-test-out');
const SHOTS = path.join(OUT, 'shots');
fs.mkdirSync(SHOTS, { recursive: true });
fs.mkdirSync(path.join(SITE_DIR, 'va'), { recursive: true });

const sha256Hex = b => crypto.createHash('sha256').update(b).digest('hex');
const VA_SHA = {
  'hand-gestures.js': '8fcf369363b400942fc2a418665e108cf8c88a3908014e550df1c981c5025d61',
  'hand-rig.js': '88ddc3e9cfbc1dfef0b19d7a632e8f9980feac5ca9c50be1c31942aebde18140',
  'limb-ik.js': '7e51cec7ea68367ef169619e2fb6d4a6d527f9644f1f80ae76b74a057ce87353',
};
for (const [fn, expectedSha] of Object.entries(VA_SHA)) {
  const dst = path.join(SITE_DIR, 'va', fn);
  let buf = null;
  if (process.env.VA_DESKTOP_DIR && fs.existsSync(path.join(process.env.VA_DESKTOP_DIR, fn))) {
    buf = fs.readFileSync(path.join(process.env.VA_DESKTOP_DIR, fn));
  } else {
    const res = await fetch(`https://raw.githubusercontent.com/yincongcyincong/VA/main/desktop/${fn}`);
    if (!res.ok) throw new Error(`Failed to fetch VA ${fn}: HTTP ${res.status}`);
    buf = Buffer.from(await res.arrayBuffer());
  }
  const got = sha256Hex(buf);
  if (got !== expectedSha) throw new Error(`VA ${fn} SHA-256 mismatch (expected unmodified upstream ${expectedSha}, got ${got})`);
  fs.writeFileSync(dst, buf);
}
fs.copyFileSync(path.resolve(baseVrmArg), path.join(SITE_DIR, 'base.vrm'));
fs.copyFileSync(path.resolve(newVrmArg), path.join(SITE_DIR, 'cand.vrm'));
fs.copyFileSync(path.join(__dirname, 'finger-rig-data.json'), path.join(SITE_DIR, 'finger-rig-data.json'));
fs.copyFileSync(path.join(__dirname, 'thumb_pose_params.json'), path.join(SITE_DIR, 'thumb_pose_params.json'));
fs.copyFileSync(path.resolve(presetsArg), path.join(SITE_DIR, 'action-presets.json'));
fs.copyFileSync(path.join(__dirname, 'three_vrm_va_suite_browser.js'), path.join(SITE_DIR, 'three_vrm_va_suite_browser.js'));
fs.writeFileSync(path.join(SITE_DIR, 'index.html'), '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"/><link rel="icon" href="data:,"/><title>Gemini Finger Bones Verification</title><style>html,body{margin:0;padding:0;width:100%;height:100%;overflow:hidden;background:#f2f4f8}canvas{display:block;width:100vw;height:100vh}</style></head><body><script type="module" src="/three_vrm_va_suite_browser.js"></script></body></html>');

const NM_DIR = process.env.NODE_MODULES_DIR || path.resolve(__dirname, '..', 'node_modules');
const require = createRequire(fs.existsSync(path.join(NM_DIR, 'package.json')) ? path.join(NM_DIR, 'package.json') : import.meta.url);
const { createServer } = await import(require.resolve('vite')).then(m => m.default ?? m);
const pwEntry = process.env.PW_ENTRY || 'playwright';
const pwMod = await import(pwEntry);
const { chromium } = (pwMod.default ?? pwMod);
const CHROME_BIN = process.env.CHROME_BIN || '/root/.cache/ms-playwright/chromium-1148/chrome-linux/chrome';
const PORT = Number(process.env.VITE_PORT || 16472);

const server = await createServer({
  root: SITE_DIR, configFile: false, logLevel: 'error', cacheDir: path.join(OUT, '.vite-cache'),
  optimizeDeps: { include: ['three', '@pixiv/three-vrm', 'three/addons/loaders/GLTFLoader.js'] },
  resolve: { dedupe: ['three', '@pixiv/three-vrm'] },
  server: { host: '127.0.0.1', port: PORT, strictPort: true, fs: { allow: [SITE_DIR, NM_DIR] } },
});
await server.listen();

let browser;
const t0 = Date.now();
const pageErrors = [], consoleErrors = [], consoleWarnings = [];
try {
  browser = await chromium.launch({
    headless: true, ...(fs.existsSync(CHROME_BIN) ? { executablePath: CHROME_BIN } : {}),
    args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  const page = await browser.newPage({ viewport: { width: 1100, height: 850 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { pageErrors.push(e.message); console.log('PAGE_ERR', e.message); });
  page.on('console', m => {
    if (m.type() === 'error') { consoleErrors.push(m.text()); console.log('CONSOLE_ERR', m.text()); }
    else if (m.type() === 'warning') consoleWarnings.push(m.text());
  });
  await page.goto(`http://127.0.0.1:${PORT}/index.html`, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForFunction(() => window.__suiteReady === true, { timeout: 60000 });
  const initInfo = await page.evaluate(() => window.__suite.init());
  const glInfo = await page.evaluate(() => {
    const gl = document.querySelector('canvas').getContext('webgl2');
    const e = gl.getExtension('WEBGL_debug_renderer_info');
    return { version: gl.getParameter(gl.VERSION), renderer: e ? gl.getParameter(e.UNMASKED_RENDERER_WEBGL) : 'unknown' };
  });
  const numeric = await page.evaluate(() => window.__suite.runNumeric());
  console.log('NUMERIC_DONE', JSON.stringify({ findFinger: numeric.vaFindFinger, restIdentity: numeric.restIdentity }));

  const manifest = { rest: [], restSkeleton: {}, poseCandidates: {}, singleInterference: {}, va: [], expr: [] };
  async function renderPairFiles(tag) {
    const files = {};
    for (const w of ['base', 'cand']) {
      await page.evaluate(w => window.__suite.render(w), w);
      const fn = `${tag}__${w}.png`;
      await page.screenshot({ path: path.join(SHOTS, fn) });
      files[w] = fn;
    }
    return files;
  }

  for (const side of ['left', 'right']) {
    for (const vk of ['palm', 'back']) {
      const tag = `rest_${side}_${vk}`;
      const spec = await page.evaluate(([s, v]) => window.__suite.prepRestCloseup(s, v), [side, vk]);
      const files = await renderPairFiles(tag);
      const diffMSAA = await page.evaluate(() => window.__suite.diffRestPixels());
      const skCand = await page.evaluate(([s, w]) => window.__suite.getRestSkeletonScreen(s, w), [side, 'cand']);
      manifest.rest.push({ id: tag, side, viewKind: vk, spec, files, pixelDiffMSAA: diffMSAA });
      manifest.restSkeleton[tag] = skCand;
    }
  }

  const poseCands = {
    half_V1: ['half', 'left', [0.2, -0.86, -0.46], [0, 0, 1], 1.15],
    fist_V1: ['fist', 'left', [0.2, -0.86, -0.46], [0, 0, 1], 1.15],
    fist_backA: ['fist', 'left', [0.12, 0.90, -0.42], [0, 0, -1], 1.16],
    single_thumb_V1: ['single_thumb', 'left', [0.2, -0.86, -0.46], [0, 0, 1], 1.16],
    spread_wide_palm: ['spread', 'left', [0, -1, 0], [0, 0, 1], 1.14],
  };
  for (const [key, [pn, side, b, u, mg]] of Object.entries(poseCands)) {
    const spec = await page.evaluate(([p, s, b, u, m]) => window.__suite.prepCustomCam(p, s, b, u, m), [pn, side, b, u, mg]);
    const files = await renderPairFiles(poseFilesName(key));
    manifest.poseCandidates[key] = { poseName: pn, side, bVec: b, upHint: u, margin: mg, spec, files };
  }
  function poseFilesName(key) {
    return key === 'spread_wide_palm' ? 'pose_spread_wide_palm' : `pose_${key}`;
  }

  for (const f of ['index', 'middle', 'ring', 'little', 'thumb']) {
    const tag = `extra_single_${f}_V3`;
    await page.evaluate(pn => window.__suite.prepCustomCam(pn, 'left', [0.15, -0.52, -0.84], [0, -1, 0], 1.2), `single_${f}`);
    const files = await renderPairFiles(tag);
    manifest.poseCandidates[`extra_${f}`] = { files };
  }
  await page.evaluate(() => window.__suite.prepCustomCam('opposition', 'left', [0.4, -0.82, -0.4], [0, 0, 1], 1.16));
  await renderPairFiles('extra_opposition_final');

  const singleInterference = {};
  for (const f of ['index', 'middle', 'ring', 'little', 'thumb']) {
    singleInterference[`single_${f}`] = await page.evaluate(pn => window.__suite.measureSingleInterference(pn), `single_${f}`);
  }
  manifest.singleInterference = singleInterference;

  const vaShots = [
    ['pose-heart', { mode: 'bothHands', right: [1, 0, 0], up: [0, 1, 0], margin: 1.15 }, 'va1_poseheart_both'],
    ['palmup-curl', { mode: 'closeup', side: 'left', camDir: [0.2, 0.25, 1], up: [0, 1, 0], margin: 1.25 }, 'va2_palmup_curl_left'],
    ['soft-curl', { mode: 'closeup', side: 'right', camDir: [-0.2, 0.35, 1], up: [0, 1, 0], margin: 1.25 }, 'va3_softcurl_right'],
    ['wave', { mode: 'upperBody', right: [1, 0, 0], camDir: [0, 0.08, 1], margin: 1.12 }, 'va4_wave_upper'],
  ];
  for (const [k, vo, tag] of vaShots) {
    await page.evaluate(([k, vo]) => window.__suite.prepVA(k, vo), [k, vo]);
    const files = await renderPairFiles(tag);
    manifest.va.push({ id: tag, vaKey: k, files });
  }

  for (const ex of ['happy', 'surprised', 'aa', 'blink']) {
    const spec = await page.evaluate(e => window.__suite.prepExprView(e), ex);
    const files = await renderPairFiles(`expr_${ex}`);
    const diffMSAA = await page.evaluate(() => window.__suite.diffRestPixels());
    manifest.expr.push({ expr: ex, spec, files, pixelDiffMSAA: diffMSAA });
  }

  const report = {
    generatedAtUtc: new Date().toISOString(),
    runtime: { three: JSON.parse(fs.readFileSync(path.join(NM_DIR, 'three/package.json'), 'utf8')).version, threeVrm: JSON.parse(fs.readFileSync(path.join(NM_DIR, '@pixiv/three-vrm/package.json'), 'utf8')).version, webgl: glInfo, elapsedMs: Date.now() - t0 },
    initInfo, numeric, pageErrors, consoleErrors, consoleWarnings,
  };
  fs.writeFileSync(path.join(OUT, 'runtime-verification.json'), JSON.stringify(report, null, 2));
  fs.writeFileSync(path.join(OUT, 'manifest.json'), JSON.stringify(manifest, null, 2));
  console.log('TEST_RUN_DONE ms=', Date.now() - t0, 'pageErrors=', pageErrors.length, 'consoleErrors=', consoleErrors.length);
} finally {
  if (browser) await browser.close();
  await server.close();
}
process.exit(0);
