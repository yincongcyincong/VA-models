# 02_Claude_V3 补充手指人形骨说明（2026-12-31）

本目录的 `model.vrm` 是在上游 PR #1（蒙皮权重修复，SHA-256 `93044b6e4a2562b9aad8f8d9ccfb7395a27b81f3c50e853ee873f4a25e01e25b`）合并后的版本之上，**只新增 30 根手指人形骨（VRM 1.0）及对应纯手指区域蒙皮权重**后的增量版本：不加裙摆辅助骨（无 `SkirtLap` / `SkirtHem`）、不改裙摆权重、不改几何与表情，也不依赖任何私有运行时代码。已有 `WEIGHT_FIX.md` 与 `weight-fix/` 保持原样未动。

## 1. 问题与背景

原版 `02_Claude_V3/model.vrm` 只有 22 根人形骨（`hips` 到 `leftHand` / `rightHand` 等基础躯干四肢骨），`VRMC_vrm.humanoid.humanBones` 中没有任何手指人形骨，`skin.joints` 只有 22 个关节。

在 VA（`yincongcyincong/VA`）中：

- `desktop/avatar.js` 约 209–216 行实现指骨查找（VRM 分支）：

  ```js
  const findFinger = (side, finger, segment = 'Proximal') => {
    if (!pmx) return vrm?.humanoid?.getNormalizedBoneNode(side + finger[0].toUpperCase() + finger.slice(1) + segment);
    // ... PMX 分支
  };
  ```

- `desktop/hand-rig.js` 的 `createHandRig`（被 `hand-gestures.js` 的 `createHandGestures` 调用，macOS/Linux 的 `avatar.js` 与 Windows 的 `windows-hand-gestures.js` 都复用该 `createHandRig`）在初始化时查询：
  - 掌心/掌向参考：`findFinger(side, 'middle')`、`findFinger(side, 'index')`、`findFinger(side, 'little')`（默认 segment `'Proximal'`，即 `leftMiddleProximal` / `leftIndexProximal` / `leftLittleProximal` 等）；
  - 指节驱动列表 `knuckles`：`['index','middle','ring','little']` 对应的 `findFinger(side, digit, 'Intermediate')`（即 `leftIndexIntermediate` 等，VRM 1.0 中指骨中段名为 `Intermediate`）。
- 当模型没有手指人形骨时，上述 `getNormalizedBoneNode(...)` 全部返回 `undefined`：
  - 14 次初始化指骨查询全部落空，`knuckles` 数组 8 个元素全为 `undefined`；
  - `aim`/`curl` 里的 `curl(...)` 对 `knuckles` 循环全部 `continue`，手指完全不弯（保持刚性“平板手”）；
  - `palmBasis` 和 `palmLength` 回退用前臂方向估算。

同时如实说明 VA 当前运行时的两个既有行为（本 PR 不修改 VA 代码或动作配置）：

1. VA `desktop/hand-rig.js` 的 `curl` 目前只旋转 `knuckles`（4 个 `Intermediate` 关节），并且旋转轴固定为模型前向 `front` 轴：当掌心朝向与 `front` 接近平行（如 `pose-heart` 的 `palm: [0.18, 0, 1]`）时，`curl` 表现为指节侧向弯曲；当掌心朝上（`palm: [0, 1, 0]`）且手指横向时，`front` 与掌铰链轴几乎重合，`curl` 即为自然掌侧屈曲。全 30 根指骨（近节/中节/远节/拇指三节）的完整关节驱动可由 `vrm.humanoid.getNormalizedBoneNode`、VRMA 或 `animation.body.bones` 等通用通道驱动（本说明第 3 节大图 02 亦作了展示）。
2. VA 的 `config/model-actions/claude.json` 为 Claude 内置 `pose-heart` 配置了 `armBase: "idle"`。按 `desktop/avatar.js`（`restingArms = !clip && armBase === 'idle'`，`if (!clip && !restingArms) ... handGestures.apply(...)`）和 `docs/motion-presets.md` 的说明，`armBase: "idle"` 会关闭该动作的程序手部引导，改走 `timeline` 手臂关键帧。未设置 `armBase: "idle"` 的动作、用户自定义动作（`config/action-presets.json` / `performance.json` 中允许配置 `aim.curl`）以及直接使用 `vrm.humanoid` 指骨的查看器/VRMA 运行时，均可直接使用本 PR 补齐的手指人形骨。

## 2. 修改内容（严格增量边界）

基线：上游 `yincongcyincong/VA-models` `main`（基线 commit `6e07d3cef78f767bc6d60f72700c7f43bc4ba752`，已含 PR #1），其 `model.vrm` SHA-256 为 `93044b6e4a2562b9aad8f8d9ccfb7395a27b81f3c50e853ee873f4a25e01e25b`。

### 2.1 新增的 30 根手指人形骨清单（VRM 1.0 标准键名）

全部 30 个键均为 `@pixiv/three-vrm`（实测 3.7.0）支持的合法 VRM 1.0 `humanBones` 键，加载时无 unknown human bone 警告或报错：

| 手 | VRM 1.0 humanBone 键（节点名均为 `mixamorig:` 后接首字母大写同名） |
| --- | --- |
| 左手拇指 | `leftThumbMetacarpal`、`leftThumbProximal`、`leftThumbDistal` |
| 左手食指 | `leftIndexProximal`、`leftIndexIntermediate`、`leftIndexDistal` |
| 左手中指 | `leftMiddleProximal`、`leftMiddleIntermediate`、`leftMiddleDistal` |
| 左手无名指 | `leftRingProximal`、`leftRingIntermediate`、`leftRingDistal` |
| 左手小指 | `leftLittleProximal`、`leftLittleIntermediate`、`leftLittleDistal` |
| 右手拇指 | `rightThumbMetacarpal`、`rightThumbProximal`、`rightThumbDistal` |
| 右手食指 | `rightIndexProximal`、`rightIndexIntermediate`、`rightIndexDistal` |
| 右手中指 | `rightMiddleProximal`、`rightMiddleIntermediate`、`rightMiddleDistal` |
| 右手无名指 | `rightRingProximal`、`rightRingIntermediate`、`rightRingDistal` |
| 右手小指 | `rightLittleProximal`、`rightLittleIntermediate`、`rightLittleDistal` |

层级与 palm 比例完全沿用已验证指骨绑定中的指骨静止层级（拇指三节 `Metacarpal → Proximal → Distal`，其余四指三节 `Proximal → Intermediate → Distal`）。

### 2.2 glTF 结构、索引与字节边界

采用“原 BIN 原样保留 + 原位覆盖目标顶点 J/W + BIN 末尾追加 IBM”策略：

- **节点数组 `nodes`**：原有节点 `0..23` 的 index 全部不变，除 `leftHand`（node `8`）与 `rightHand`（node `14`）只在 `children` 中追加指根节点（原 `children` 为空，其余字段 `name/translation/rotation/scale` 完全不变）外，其余 `0..23` 节点 JSON 完全相等。30 个新指骨节点按父先于子的顺序追加在 `nodes` 末尾（node index `24..53`），只包含 `name/translation/rotation/children`。没有任何 `SkirtLap` / `SkirtHem` 节点。
- **`skin.joints`**：保持上游原 22 个关节顺序与索引 `0..21` **完全不变**，把 30 个新指骨节点 index 追加到末尾，`skin.joints` 长度变为 **52**；`skin` 其余字段不变。
- **`JOINTS_0` 下标语义**：写入 `JOINTS_0` 的整数全部是 **`skin.joints` 数组下标（`0..51`）**，不是 glTF `nodes` 下标。构建与加载验证（three-vrm `skeleton.bones` 顺序核对、每根指骨单独旋转蒙皮测试、rest 蒙皮矩阵单位阵核对）均确认下标无误。
- **`inverseBindMatrices`**：不复用、不截断原 IBM accessor（原 accessor 与其 bufferView 字节原样保留在 BIN 中），在 BIN 末尾 4 字节对齐处追加新 bufferView 与新 accessor（`count=52, type="MAT4", componentType=5126`，共 3,328 字节），把 `skin.inverseBindMatrices` 指向新 accessor：
  - 前 22 个矩阵（1,408 字节）从上游原 IBM 区间**逐字节直接复制**；
  - 后 30 个矩阵为对应指骨的逆绑定矩阵（与各自骨骼 rest 全局矩阵互逆，误差 `< 5e-7`）。
- **蒙皮权重原位覆盖**：
  - 上游 `JOINTS_0` 为 `VEC4 UNSIGNED_BYTE`、`WEIGHTS_0` 为 `VEC4 FLOAT`，与指骨权重格式一致，直接在上游原 bufferView 字节偏移上原位写入；
  - 共改动 **1,118 个顶点**（左手侧 570 个、右手侧 548 个，上游权重均为同侧 `Hand` 主导，`Hand` 权重 min 0.5804、mean 0.9962，`UpperArm` 权重全为 0，非手/前臂骨权重全为 0，30 个手腕过渡包络顶点含 `ForeArm <= 0.42`），其余 **50,806 个顶点**的 `JOINTS_0` / `WEIGHTS_0` **100% 逐字节等于上游**；
  - 权重采用平滑场方式（指骨段距离 softmax `exp(-d^2/tau)` 与手指中心线 Lipschitz 包络 `alpha(p)` 平滑混合），权重是三维位置的连续平滑函数、在包络外严格为 0，避免硬阈值切割手指网格造成相邻边拉伸尖刺；每个顶点最多 4 个非零权重、权重和为 1（实测最大归一化误差 `5.3e-8`，无 NaN）。
  - 关于顶点数与参考绑定 915 顶点的差异：我们最初提取参考绑定中的 915 个指骨权重时，在 40° 以上弯曲的测试中发现部分相邻手指间存在交叉权重（例如食指指尖顶点混入中指骨权重）与硬边界拉伸（VA 内置 `pose-heart` 下出现 >15x 局部边拉伸与尖角折面）。因此本次为保证实际手势下不变形、不“麻花”，仅沿用其 30 根指骨的静止层级与 IBM，在纯手指主导顶点上重新计算了连续平滑权重（1,118 个顶点），严格保证改动范围只落在双手指区（`|x| >= 0.338`），不涉及袖口非手指主导区或身体裙摆。

### 2.3 未改动项与 PR #1 保护核对

| 项目 | 核对结果 |
| --- | --- |
| 原始（PR #1 前）→ 上游 PR #1 差异 | 全文件仅 10,418 个字节变化，全部位于主网格 `JOINTS_0`/`WEIGHTS_0` 区间；JSON 块完全相等；权重变化量 `>1e-6` 的顶点恰为 **624 个**（另有 554 个顶点仅存在 `<1e-6` 的浮点末位重序列化差，合计字节有差异顶点 1,178 个） |
| 本次改动顶点 ∩ PR #1 顶点 | 与 624 个语义改动顶点交集 **0**；与全部 1,178 个字节有差异顶点交集 **0**；624 与 1,178 两组顶点的 J/W 均 **100% 逐字节保留** |
| `POSITION` / `NORMAL` / `TEXCOORD_0` / `COLOR_0` / `COLOR_1` / 索引 | 与上游 SHA-256 **逐字节相等**（各 accessor 哈希见 JSON） |
| 13 个 morph target 全部属性与 mesh 0 全部属性/索引 | 与上游 **逐字节相等** |
| 除 `JOINTS_0`/`WEIGHTS_0` 外原 BIN 前缀所有字节（含 IBM 原字节、贴图 image 字节、材质参数等） | **0 字节差异** |
| 原 `bufferViews`（56 个）、原 `accessors`（55 个） | JSON **全部不变**；仅在末尾各追加 1 个（用于 52 关节 IBM） |
| `materials` / `textures` / `images` / `samplers` / `scenes` / `meta` / `expressions` / `lookAt` / `firstPerson` / `specVersion` / `extensionsUsed` | JSON **深度相等**（`humanBones` 中原 22 项也深度相等，只新增 30 项） |
| 裙摆 / 下体区域权重 | 改动顶点中裙摆/下体/躯干/头部权重非零顶点数 **0**；裙摆与下体权重改动顶点数 **0** |

## 3. 验证结果

机器可读完整结果见 `finger-fix/finger-verification.json`（含全部字节级断言、属性 SHA-256、624 个 `P1` 顶点索引清单、three-vrm 运行时结果与 VA 手势数值）。测试环境：真实 `three@0.188.0` + `@pixiv/three-vrm@3.7.0`，Playwright Chromium（SwiftShader WebGL2，参数含 `--enable-unsafe-swiftshader`），加载时浏览器内计算被测两个 `model.vrm` 的 SHA-256 并写入 JSON 核对（上游 `93044b…`、新模型 `7cbbbf…`）。

- **three-vrm 加载与人形骨**：0 报错、0 警告（含 0 条 unknown human bone 警告）。`vrm.humanoid.humanBones` 非空人形骨数 **22 → 52**；52 个键的 `getNormalizedBoneNode(name)` 与 `getRawBoneNode(name)` 全部非空。
- **VA `findFinger` 实测**（原样使用 `avatar.js` 的 `findFinger` 实现与 `rig` 映射）：
  - 按 VRM 1.0 合法段名遍历 30 个指骨：`0/30 → 30/30`；
  - `createHandRig` 初始化实际发出的 14 次查询（每侧 3 个默认 `'Proximal'` + 4 个 `'Intermediate'`）：`0/14 → 14/14`。
- **VA 未修改 `createHandGestures` 实跑**（原样加载 VA `desktop/hand-gestures.js`、`hand-rig.js`、`limb-ik.js`，调用方式与 `avatar.js` 一致：末尾 `vrm.update(0.016)`）：
  - `pose-heart`（内置含 `curl: [0.73, 0.14]` 预设）：原版 `knuckles` 非空数 0、手指无关节弯曲；新模型 `knuckles` 非空数 8，8 个 `Intermediate` 原始骨骼局部转角实测 `41.83°、49.85°、57.87°、65.89°`（左右对称），手指相对刚性手腕最大位移残差 `0.0271 m`（原版因腕骨带动下仅 `0.0056 m`），`skinned` 顶点无 NaN；
  - `aim` + `palm: [0, 1, 0]` + `curl: [0.85, 0.10]`：新模型 8 个 `Intermediate` 转角 `48.70°–65.89°`，旋转轴与解剖掌铰链轴夹角约 `3.16°`（接近纯掌侧屈曲），展示图 01 第①行；
  - `wave`（`mode: 'aim'`）、`dance`（`mode: 'follow'`）等同样实跑通过，0 报错。
- **原 22 骨与 IBM 不变（加载后与字节级双重核对）**：
  - GLB JSON 层面原节点 `0..23` 的 `translation/rotation/scale`、父子关系、`skin.joints[:22]` 及前 22 个 IBM 矩阵字节与上游完全相等；
  - 加载后 `skeleton.bones` 前 22 个骨骼名与顺序一致，`boneInverses` 前 22 个最大差 `0`，原 22 骨局部 T/R/S 最大分量差 `0`，父节点名不匹配数 `0`；
  - 新模型 52 个关节在 rest 下的 `bone.matrixWorld × boneInverses[i]` 与单位阵最大误差 `4.49e-7`。
- **全 30 指骨隔离性测试**（three-vrm 正常 `humanoid.update()` 通道逐根旋转）：
  - 30/30 根指骨单独旋转均驱动对应指骨网格（非零蒙皮影响），每根骨影响顶点数、最大位移均在合理范围（最大位移约 `0.9 cm`）；
  - 所有 30 次测试中，非手指区域顶点最大位移 **`0.0 m`**，对侧手指误动顶点数 **0**；
  - 固定手腕对全部 30 根指骨做全链路自然弯曲时，非改动区域顶点与上游蒙皮位置最大差 `0.0 m`。
- **几何与权重回归（字节级 + 加载后）**：
  - 加载后 `position` / `normal` / `uv` / `color` / 索引 / 13 个 morph target `position` 最大差均为 **`0`**；
  - 非改动的 50,806 个顶点 `JOINTS_0` / `WEIGHTS_0` 与上游 **100% 逐字节一致**；
  - 所有 51,924 个顶点权重和与 1 的最大绝对误差 `5.22e-8`（`< 1e-5`），NaN/Inf 数 `0`，越界关节下标 `0`，同一顶点正权重重复关节槽 `0`。
- **表情回归**：`expressionManager.expressions` 数量 **18 → 18** 且名称集合完全一致（preset `18` 个、custom `0` 个）；对全部 18 个表情调用 `vrm.expressionManager.setValue(name, 1.0)`（three-vrm 3.7 的官方接口；`VRMExpression` 实例在 3.7 中对应 `.weight` 属性，本报告两种写法均做了测试，二者结果一致）均正常执行并生效，与上游模型的 morph 影响值最大差 **`0`**；渲染 `happy`、`surprised`、`blink`、`aa` 与上游同机位图逐像素差 **0**。
- **静止姿态回归**：Rest 站姿正面与 3/4 视角全身渲染图与上游原版逐像素差 **0**（RGB 三通道最大差均为 `0`）；CPU 蒙皮计算非手指顶点位置最大差 `0.0 m`。

`finger-fix/` 目录文件：

- `01-va-hand-gestures-ab.png`、`02-finger-bones-articulation-ab.png`、`03-regression-rest-expressions.png`：3 张中文标注 A/B 对比大图（宽 1800px），左=上游 `main` 原版、右=本 PR 新模型（第 3 张下半部分为本 PR 四个表情特写）。
- `finger-verification.json`：机器可读验证报告。
- `finger-fix-sha256.txt`：SHA-256 记录。
- `finger-rig-data.json`、`build_finger_model.mjs`：自包含指骨数据与纯 Node 拼装脚本（可字节级复现 `model.vrm`）。
- `verify_glb_bytes.py`：纯 Python 标准库字节级与回归校验脚本。
- `compute_finger_weights.py`：平滑场权重数据生成脚本（用于说明权重来源与参数）。
- `three_vrm_va_test_browser.js`、`run_three_vrm_va_test.mjs`：真实 three-vrm + VA 实跑与 Playwright SwiftShader 验证出图脚本。

### 看图冷读记录（具体观察）

- 大图 01：第①行（掌心向上 `aim+curl`）右侧手指明显向掌心方向弯曲，左侧原版手指保持刚性平直；第②行（`pose-heart`）右侧双手指节出现明显的向心弧弯（VA `curl` 绕 `front` 轴侧向弯曲的表现），左侧为两片平直手掌；第③、④行（`wave`、`dance`）右侧手掌手指分离自然、腕部袖口与原模型结构一致，未见袖口新增撕裂或整根乱飞。在 `pose-heart` 第②行中，由于模型指尖本身偏尖细，侧弯后的指尖折角略显锐利（对应上文说明的 VA `curl` 轴方向特性）。
- 大图 02：四行中右侧五指分节弯曲、拇指与四指区分清晰，手掌饱满无塌陷，指根过渡连续，无跨指麻花；第④行掌面正视因指骨朝观察者弯曲存在透视缩短，属正常视角现象。左侧原版四行均无指骨可驱动、保持张开平直。
- 大图 03：四张站姿图在正面对比和 3/4 对比中身体、脸、发丝、裙摆外形完全一致；下方四张表情图 `happy`、`surprised`（张口惊讶）、`blink`（闭眼微笑）、`aa`（张口）形态均正常生效。

## 4. 复现方法

### 4.1 字节级精确复现 `model.vrm`（无需任何私有仓库文件）

只需要上游 PR #1 之后的原版 `model.vrm`（SHA-256 `93044b6e…`）以及本目录 `finger-fix/` 中的 `finger-rig-data.json` 和 `build_finger_model.mjs`（纯 Node.js、零第三方依赖）：

```bash
# 将上游原版 model.vrm 放到临时目录 base-model.vrm
node finger-fix/build_finger_model.mjs base-model.vrm finger-fix/finger-rig-data.json reproduced-model.vrm
sha256sum reproduced-model.vrm
# 预期 SHA-256：7cbbbf787258bca516a3781b95242b19e5e7cddc74ba44a0ac272785f6321476
```

脚本默认严格校验输入基线 SHA-256 必须等于 `finger-rig-data.json` 中的 `baseModelSha256`（本 PR 基线 `93044b6e…`），并检查 `JOINTS_0`/`WEIGHTS_0` 格式、权重归一化、节点索引合法性。连续运行两次输出字节完全相同。

### 4.2 字节级回归断言

`verify_glb_bytes.py` 只用 Python 标准库。参数依次为：PR #1 之前的原始 `model.vrm`（SHA-256 `68d45e31…`，用于精确计算 PR #1 修改的 624 个顶点集合）、PR #1 之后上游 `model.vrm`（`93044b6e…`）、本 PR 新 `model.vrm`、本目录 `finger-rig-data.json`、输出 JSON 路径：

```bash
python3 finger-fix/verify_glb_bytes.py orig-pre-pr1.vrm upstream-pr1.vrm model.vrm finger-fix/finger-rig-data.json byte-report.json
# 输出 ALL_BYTE_LEVEL_CHECKS_PASSED = True，退出码 0
```

### 4.3 three-vrm + VA 实跑与出图复现

1. 准备 Node 环境并安装 `three@0.188.0`、`@pixiv/three-vrm@3.7.0`、`vite`、`playwright`（浏览器为 Chromium，支持 SwiftShader WebGL2）。
2. 从 `yincongcyincong/VA` 原样复制以下未修改文件到一个 `site/` 目录：
   - `desktop/hand-gestures.js`、`desktop/hand-rig.js`、`desktop/limb-ik.js` → `site/va/` 下同名文件；
   - `config/action-presets.json` → `site/action-presets.json`。
3. 把上游原版 `model.vrm` 复制为 `site/upstream-model.vrm`，把新模型复制为 `site/model-finger.vrm`，把 `finger-rig-data.json` 复制到 `site/finger-rig-data.json`；将本目录的 `three_vrm_va_test_browser.js` 复制为 `site/suite.js`，并为其写一个引用 `type="module" src="/suite.js"` 的 `site/index.html`（或在仓库脚本同目录使用自带 HTML 模板）。
4. 运行 `run_three_vrm_va_test.mjs`（所有路径与模块入口通过环境变量传入，HTTP 服务仅监听 `127.0.0.1` 指定 `18xxx` 端口，结束后自动 `server.close()` 与 `browser.close()`）：

```bash
SITE_DIR=/abs/path/site OUT_DIR=/abs/path/out VITE_PORT=18781 \
NODE_MODULES_DIR=/abs/path/node_modules \
CHROME_BIN=/abs/path/to/chrome PW_ENTRY=playwright \
node finger-fix/run_three_vrm_va_test.mjs
```

Chromium 启动参数固定为 `['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']`。

## 5. SHA-256 与文件大小

- 原始（PR #1 前）`model.vrm`：22,693,548 字节，SHA-256 `68d45e31d4537fab19872629b2363b9971a7461e77d6a0c432fda4a5ea2a2f0c`（保持不变，可在 Git 历史中核对）。
- 上游 PR #1 后 `model.vrm`（本次基线）：22,693,548 字节，SHA-256 `93044b6e4a2562b9aad8f8d9ccfb7395a27b81f3c50e853ee873f4a25e01e25b`。
- 本 PR 新 `model.vrm`：**22,705,056 字节**（增加 11,508 字节，来自 JSON 新增节点/humanBones/映射与 BIN 末尾 52 关节新 IBM），SHA-256 **`7cbbbf787258bca516a3781b95242b19e5e7cddc74ba44a0ac272785f6321476`**。
- 根目录 `catalog.json` 中 Claude（`02_Claude_V3`）条目的 `size` 与 `sha256` 已同步更新为上述新值，其余条目和其它字段一字未动。

## 6. 许可、署名与改动声明（CC BY-NC-SA 4.0）

- 本模型沿用 `assets/models/ai-girls/LICENSE.md` 的 **CC BY-NC-SA 4.0**：非商业性使用、须保留署名与来源、公开分享衍生版本须采用相同许可并注明改动（[中文许可摘要](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans)）。
- 原角色设计：**ZipZipPipe**《大 AI 与小 AI 们》；3D 模型：**ApprenTice**「AI 娘全家桶」；VRM 动作版转制：**VA 项目贡献者**（将模型转换为 VRM 1.0、调整站姿和朝向、加入基础表情与五种口型；其中 PR #1 的蒙皮权重修复由 `wobenshiwomu` 提交并已合并入本基线）。
- 本次改动（**2026-12-31**，由 **wobenshiwomu** 完成）：仅按上文所述为 `02_Claude_V3` 新增 30 根手指人形骨节点与 `humanBones` 映射、扩展 `skin.joints` 与 52 关节 `inverseBindMatrices`，并原位更新 1,118 个纯手指区域顶点的 `JOINTS_0`/`WEIGHTS_0`；未添加裙摆骨、未改裙摆权重、未改网格几何与材质贴图。修改后的模型以相同的 **CC BY-NC-SA 4.0** 许可提供；原文件保留在 Git 历史中，可按原 SHA-256 校验。
