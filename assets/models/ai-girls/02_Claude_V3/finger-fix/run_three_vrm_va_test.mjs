/**
 * Reproducible three-vrm + VA hand-gestures verification and screenshot runner.
 *
 * Prerequisites (npm packages on the test machine):
 *   - three (tested: 0.188.0), @pixiv/three-vrm (tested: 3.7.0), vite
 *   - playwright + Chromium supporting SwiftShader WebGL2
 *   - VA desktop scripts (unmodified): hand-gestures.js, hand-rig.js, limb-ik.js under site/va/
 *     and config/action-presets.json copied to site/action-presets.json
 *
 * Environment overrides:
 *   SITE_DIR (directory containing index.html, suite.js, upstream-model.vrm, model-finger.vrm, etc.)
 *   OUT_DIR  (output directory for JSON report and PNG screenshots)
 *   NODE_MODULES_DIR (optional: directory with three / @pixiv/three-vrm / vite)
 *   PW_ENTRY (path to playwright index.js), VITE_PORT (default 18781)
 *   CHROME_BIN (Chromium executable path)
 */
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const SITE_DIR = process.env.SITE_DIR || path.resolve('site');
const OUT_DIR = process.env.OUT_DIR || path.resolve('out');
const PORT = Number(process.env.VITE_PORT || 18781);
const CHROME_BIN = process.env.CHROME_BIN || undefined;
const NM_DIR = process.env.NODE_MODULES_DIR || '';
const require = NM_DIR ? createRequire(path.join(NM_DIR, 'package.json')) : createRequire(import.meta.url);

const { createServer } = await import(process.env.VITE_ENTRY || require.resolve('vite')).then(m => m.default ?? m);
const pwPath = process.env.PW_ENTRY || 'playwright';
const pwMod = await import(pwPath);
const playwright = pwMod.default ?? pwMod;
const { chromium } = playwright;

fs.mkdirSync(path.join(OUT_DIR, 'shots'), { recursive: true });
const SHOTS = path.join(OUT_DIR, 'shots');

const server = await createServer({
  root: SITE_DIR,
  configFile: false,
  logLevel: 'error',
  cacheDir: path.join(OUT_DIR, '.vite-cache'),
  optimizeDeps: { include: ['three', '@pixiv/three-vrm', 'three/addons/loaders/GLTFLoader.js'] },
  resolve: { dedupe: ['three', '@pixiv/three-vrm'] },
  server: {
    host: '127.0.0.1',
    port: PORT,
    strictPort: true,
    fs: { allow: [SITE_DIR, NM_DIR || process.cwd()] },
  },
});
await server.listen();

const glArgs = ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
let browser;
const t0 = Date.now();
const pageErrors = [], consoleErrors = [], consoleWarnings = [];
try {
  browser = await chromium.launch({
    headless: true,
    ...(CHROME_BIN ? { executablePath: CHROME_BIN } : {}),
    args: glArgs,
  });
  const page = await browser.newPage({ viewport: { width: 960, height: 720 }, deviceScaleFactor: 2 });
  page.on('pageerror', e => pageErrors.push(e.message));
  page.on('console', m => {
    if (m.type() === 'error') consoleErrors.push(m.text());
    else if (m.type() === 'warning') consoleWarnings.push(m.text());
  });
  await page.goto(`http://127.0.0.1:${PORT}/index.html`, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForFunction(() => window.__suiteReady === true, { timeout: 60000 });
  const glInfo = await page.evaluate(() => {
    const gl = document.querySelector('canvas').getContext('webgl2');
    const e = gl.getExtension('WEBGL_debug_renderer_info');
    return { version: gl.getParameter(gl.VERSION), renderer: e ? gl.getParameter(e.UNMASKED_RENDERER_WEBGL) : 'unknown', args: navigator.userAgent };
  });
  const initInfo = await page.evaluate(() => window.__suite.init());
  const numeric = await page.evaluate(() => window.__suite.runAll());

  fs.writeFileSync(path.join(OUT_DIR, 'numeric-only.json'), JSON.stringify({ inputModels: { baseSha256: initInfo.baseSha256, candSha256: initInfo.candSha256 }, numeric }, null, 2));
  const shots = { va: [], curl: [], rest: [], expr: [] };
  async function shootPair(list, tag, prepFn, arg = null) {
    await page.evaluate(prepFn, arg);
    const files = {};
    for (const w of ['base', 'cand']) {
      await page.evaluate(w => window.__suite.render(w), w);
      const fn = `${tag}__${w}.png`;
      await page.screenshot({ path: path.join(SHOTS, fn) });
      files[w] = fn;
    }
    list.push({ id: tag, files });
  }

  await shootPair(shots.va, 'va1_poseheart_both', () => window.__suite.prepVA('pose-heart', 'both', [0.35, 0.22, 1], 'up', 1.06));
  await shootPair(shots.va, 'va2_poseheart_alt', () => window.__suite.prepVA('pose-heart', 'both', [0.1, 0.12, 1], 'up', 1.05));
  await shootPair(shots.va, 'va3_palmup_curl', () => window.__suite.prepVA('aim-curl-palmup-left', 'left', [0.2, 0.4, 1], 'fingersUp', 1.04));
  await shootPair(shots.va, 'va4_wave', () => window.__suite.prepVA('wave', 'right', [-0.2, 0.18, 1], 'fingersUp', 1.1));
  await shootPair(shots.va, 'va5_dance', () => window.__suite.prepVA('dance', 'left', [0.3, 0.25, 1], 'fingersUp', 1.12));

  await shootPair(shots.curl, 'raw1_natural_profile', () => window.__suite.prepRaw('natural', 'profileNeg', 1.0));
  await shootPair(shots.curl, 'raw2_natural_q34', () => window.__suite.prepRaw('natural', 'q34Neg', 1.02));
  await shootPair(shots.curl, 'raw3_grip_profile', () => window.__suite.prepRaw('grip', 'profileNeg', 1.02));
  await shootPair(shots.curl, 'raw4_grip_q34', () => window.__suite.prepRaw('grip', 'q34Neg', 1.02));
  await shootPair(shots.curl, 'raw5_relaxed_profile', () => window.__suite.prepRaw('relaxed', 'profileNeg', 1.0));
  await shootPair(shots.curl, 'raw6_relaxed_palm', () => window.__suite.prepRaw('relaxed', 'palm', 1.0));

  await shootPair(shots.rest, 'rest_front', () => window.__suite.prepRest([0, 0.02, 1]));
  await shootPair(shots.rest, 'rest_q34', () => window.__suite.prepRest([0.5, 0.08, 1]));

  for (const expr of ['happy', 'surprised', 'blink', 'aa']) {
    await shootPair(shots.expr, `expr_${expr}`, (e) => window.__suite.prepExpr(e), expr);
  }

  const report = {
    generatedAtUtc: new Date().toISOString(),
    runtime: {
      three: '0.188.0', threeVrm: '3.7.0',
      webgl: glInfo,
      chromiumArgs: glArgs,
      elapsedMs: Date.now() - t0,
    },
    inputModels: { baseSha256: initInfo.baseSha256, candSha256: initInfo.candSha256 },
    runtimeErrors: { pageErrors, consoleErrors, consoleWarnings },
    numeric,
    shots,
  };
  fs.writeFileSync(path.join(OUT_DIR, 'runtime-verification.json'), JSON.stringify(report, null, 2));
  console.log('SUITE_DONE ms=', Date.now() - t0, 'pageErrors=', pageErrors.length, 'consoleErrors=', consoleErrors.length, 'warnings=', consoleWarnings.length);
} finally {
  if (browser) await browser.close();
  await server.close();
}
process.exit(0);
