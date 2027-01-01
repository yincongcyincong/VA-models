# Gemini（`04_Gemini_V2`）新增 30 根手指人形骨与蒙皮权重说明

- 修改日期：**2027-01-01**
- 修改者：**wobenshiwomu**
- 修改对象：**仅** `assets/models/ai-girls/04_Gemini_V2/model.vrm`（Gemini 猫猫娘；未改动小克 `02_Claude_V3` 或任何其他模型）
- 上游基线：`yincongcyincong/VA-models` `main`（基线提交 `6e07d3cef78f767bc6d60f72700c7f43bc4ba752`），原 `model.vrm` 大小 `59,798,384` B，SHA-256 `c3ad47c001fb1e0b4dfcad4549ef85a8dabe010510e208922e2587264bf6fccf`（git blob `64110e1d40b8a87ce2a9c5d5dd41b92579cdb133`）
- 修改后 `model.vrm`：大小 **`59,807,492` B**（`+9,108` B），SHA-256 **`c2bf8206902a7b9ec08d654b2aa531ea2947f66ad4567f310ea107c35089904b`**（git blob `2a4c41ae8bcf0470ed0e26520dac5581fa591d51`）

---

## 1. 做了什么

原模型只有 22 个 `mixamorig:*` 人形骨（`LeftHand`/`RightHand` 下没有任何子骨），VRM 1.0 `humanBones` 也只有这 22 个键。VA 的 `desktop/avatar.js` 中 VRM 分支通过：

```js
const findFinger = (side, finger, segment = 'Proximal') =>
  vrm?.humanoid?.getNormalizedBoneNode(side + finger[0].toUpperCase() + finger.slice(1) + segment);
```

查找指骨，缺失时 `createHandRig` 中 4 个 `Intermediate` 指节全部为 `null`，`curl` 循环直接跳过，手指只能当刚性“平板”。

本次**纯增量**新增 **30 根标准 VRM 1.0 手指人形骨**（左手 15 + 右手 15）并编写自然平滑的指部蒙皮权重：

- 拇指三节（VRM 1.0 键）：`leftThumbMetacarpal` / `leftThumbProximal` / `leftThumbDistal`（右侧 `right*` 同理）；
- 食/中/无/小指三节（每指 4 组）：`{side}{Index|Middle|Ring|Little}{Proximal|Intermediate|Distal}`；
- `vrm.humanoid.humanBones`（GLB `extensions.VRMC_vrm.humanoid.humanBones`）同步增加上述 **30 个标准键**的 `{ node }` 映射，`humanBones` 从 **22 → 52**；
- 节点命名沿用模型原有的 `mixamorig:` 前缀风格：`mixamorig:LeftThumbMetacarpal` 等（GLTFLoader 加载后在 three.js 中名字里的 `:` 由 loader 清理为 `mixamorigLeftThumbMetacarpal`，`humanoid.getRawBoneNode` / `getNormalizedBoneNode` 均按 humanBone 键正常命中）；
- 骨骼局部轴约定：局部 **+Y** 沿骨长方向（与原 22 根 Mixamo 骨一致），局部 **+Z** 指向掌侧屈曲方向（正交化后），局部 **+X** 为屈曲铰链轴（`bone.quaternion = restQ * qx(θ)` 正向局部 X 旋转即为向掌心屈曲，30 根骨局部 X 单骨旋转测试均驱动对应指节皮肤）。

### 新增 30 指骨层级

- 左手（`mixamorig:LeftHand`，原 node `8`）新增 5 个根子节点：`LeftThumbMetacarpal`、`LeftIndexProximal`、`LeftMiddleProximal`、`LeftRingProximal`、`LeftLittleProximal`；
- 右手（`mixamorig:RightHand`，原 node `14`）新增对应 5 个根子节点；
- 链式父子关系与 three-vrm 3.7 的 `VRMHumanBoneParentMap` 完全一致：
  - 拇指：`Hand → ThumbMetacarpal → ThumbProximal → ThumbDistal`；
  - 其余四指：`Hand → Proximal → Intermediate → Distal`。

---

## 2. 骨点位置：从网格几何测量，不拍脑袋排直线

Gemini 的双手在 T-pose 下**并非简单的左右镜像等距直线**：

1. 掌心朝向：左右手手掌均大致朝 `-Y`（朝下），手背朝 `+Y`（朝上），拇指朝 `+Z`（身体正前方），四指整体沿 `±X` 平伸。手腕骨 `LeftHand` 原点约 `[0.34117, 0.26320, -0.01885]`，`RightHand` 原点约 `[-0.34126, 0.26320, -0.01890]`。
2. **手指在 Y（背掌方向）与 Z（横列方向）上都有扇形展开与错层**：
   - 以左手中段 `x = 0.415` 处垂直于轴线的截面为例（皮肤三角形与截面平面求交后按贴图粉色像素筛选皮肤环、鞋带公式求多边形质心）：
     - 食指截面中心约 `y = 0.2784, z = +0.0067`；
     - 中指截面中心约 `y = 0.2735, z = -0.0075`；
     - 无名指截面中心约 `y = 0.2644, z = -0.0193`；
     - 小指截面中心约 `y = 0.2538, z = -0.0293`。
     也就是说食指比小指在 `+Y` 方向高出约 **25 mm**，四指并非处于同一水平面！
   - 食、中指轴线还向拇指侧（`+Z`）与背侧轻微扇形倾斜，小指略向尺侧偏斜；若按 `y = 0.2632` 一条水平线等距摆骨点，食指骨会偏出食指指管中心约 **15–17 mm**（食指管直径仅约 8 mm），直接掉到指外或邻指上。
3. **左右手几何不严格镜像**：左右手分别独立拟合。例如食指轴线单位方向左手约 `[0.941, 0.206, 0.269]`（以 `x` 外伸方向计），右手对应轴 `z` 方向倾角略大（`[-0.923, 0.217, 0.319]`）；小指长度左手 MCP→指尖约 `22.6 mm`、右手约 `25.6 mm`，均按各自网格实测截面几何放置。

### 测量与校核方法

1. 读取主网格 `tripo_mesh_422f7a02`（141,258 顶点，182,076 三角形）的 `POSITION`、`TEXCOORD_0` 与三角形索引，并从 4096×4096 贴图（材质以 `emissiveTexture` 承载颜色）双线性采样各点底色，区分**粉色皮肤**与白色蕾丝袖口/深紫袖摆；
2. 对四指先沿 X 每 0.5 mm 做皮肤截面连通环分割与多边形质心跟踪，得到各指已分离段的中心点列（线性拟合残差 RMS 仅 `0.02–0.10 mm`，说明指杆段接近直线），对拇指沿其中心轴 `D_T` 做垂直截面面积加权 PCA 求中心轴；
3. 关节位置按指杆段中心轴放置：MCP 位于指蹼皮肤分叉（实测指蹼分叉约在 `|x| ≈ 0.406–0.408 m`）近侧约 `6–9 mm` 的掌骨头内，PIP/DIP 按近/中/远指节解剖比例分配，远端末节骨点位于 DIP，末节末端到实测指尖；拇指三节为 CMC（腕掌关节，位于鱼际肌内）→ MCP（拇指掌指关节）→ IP（拇指指间关节）；
4. **关节内截面自动校验**：对每个关节原点作垂直于对应骨段的截面，求皮肤多边形环并做点在多边形内测试与到边界的最小距离计算——**30/30 关节头全部严格位于皮肤截面内部（`inside: true`）**，到截面边界的最小间距（clearance）范围 **1.80 mm – 5.67 mm**（详见 `finger-fix/joint-design.json` 与 `finger-verification.json`）。

### 实测指节分段长度（左 / 右手，单位 mm）

| 手指 | 第 1 段（`Metacarpal` 或 `Proximal`） | 第 2 段（`Proximal` 或 `Intermediate`） | 第 3 段（`Distal`） |
| --- | --- | --- | --- |
| 拇指（CMC→MCP / MCP→IP / IP→Tip） | 16.00 / 左，16.00 / 右 | 10.45 / 左，10.71 / 右 | 9.65 / 左，9.89 / 右 |
| 食指（MCP→PIP / PIP→DIP / DIP→Tip） | 16.54 / 左，16.10 / 右 | 11.28 / 左，10.98 / 右 | 9.78 / 左，9.52 / 右 |
| 中指 | 18.52 / 左，17.86 / 右 | 12.63 / 左，12.18 / 右 | 10.95 / 左，10.56 / 右 |
| 无名指 | 17.42 / 左，16.98 / 右 | 11.88 / 左，11.58 / 右 | 10.30 / 左，10.04 / 右 |
| 小指 | 10.06 / 左，11.39 / 右 | 6.78 / 左，7.68 / 右 | 5.76 / 左，6.53 / 右 |

---

## 3. 蒙皮权重：平滑场 + 袖口保护 + UV 缝焊接图平滑

本模型是连续 Tripo 烘焙壳体（单一材质，含 `UV` 岛切缝导致的**同位置重复顶点**），双手外覆宽大深蓝袖摆与白色蕾丝内衬。为防止“袖刺”“连指蹼撕裂”“跨指串动”，权重生成流程如下（`finger-fix/compute_finger_weights.py`）：

1. **同位置顶点焊接**：先将三维坐标相差 `< 0.02 mm` 的 UV/法线切缝分裂顶点焊接为同一图节点（避免 UV 岛边界把手指表面图切断成孤岛），三角形边构成图邻接；Laplacian 平滑完成后，同组同位置的所有原始顶点索引写入**完全相同**的权重（防止 UV 缝两侧裂开）。
2. **皮肤域构建与袖口硬隔离**：在手部候选区域内筛选粉肤色贴图且上游权重为同侧 `Hand + ForeArm ≥ 0.98`（非手/前臂骨权重 `< 0.02`，且不含对侧骨骼权重）的顶点，取最大连通分量并对内部小孔做邻域多数填充，得到覆盖完整双手皮肤的连通图 `H`。此外在 `finger-rig-data.json` 中记录了 `protectedNonSkinOrIneligibleIndices`（非粉肤色袖口/袖摆与不符合上游权重条件的保护区顶点全集），纯标准库校验脚本逐字节断言其与本 PR 修改顶点集合的**交集为 0**。
3. **无 Voronoi 缝的平滑 partition-of-unity 包络**：
   - 对每根手指 `f` 定义包络 `A_f(p) = (1 - smoothstep(R_IN, R_OUT, d_poly_f)) * smoothstep(B0_f, B1_f, s_al_f)`，其中 `d_poly_f` 为到手指数心折线距离（`R_IN = 5.4 mm` 平台内全权重、`R_OUT = 9.2 mm` 处精确衰减到 0），`s_al_f` 为沿指中心线的弧长坐标（`s_al` 为连续坐标，在相邻指段分界处两段弧长值相等，无跳变）；轴向 `Hand → 指骨` 过渡带在四指取 MCP 前后 `[-3.5 mm, +9.5 mm]`、拇指取 CMC 前后 `[-5 mm, +12 mm]`（使掌骨干与指蹼底部保持主要 `Hand` 权重，靠近 PIP 前平滑过渡到纯指骨权重）；
   - 指骨份额为 `min(1, Σ A_f)`，相邻手指之间按 `A_f / Σ A_g` 平滑分摊，**没有任何 `argmin` 最近指硬切边界**，掌侧过渡区平滑共享相邻近节 `Proximal` 权重（指间蹼皮肤自然不会撕裂）；
   - 每根手指内部三节权重 `u0/u1/u2` **只由轴向弧长 `s_al` 决定**（绕 PIP/DIP 关节带的 smoothstep 半带宽为段长的 `21%`），同一截面位置不受离骨轴径向距离影响——保证指背与指侧/指蹼侧皮肤作为整体截面一起弯曲，不产生截面剪切；
4. **图 Laplacian 平滑 + 固定边界**：在焊接后的皮肤图 `H` 上做 `14` 次 Jacobi Laplacian 平滑（`λ = 0.5`），在距所有指折线 `≥ 16 mm` 处及非合格上游权重顶点处固定为上游原权重（Dirichlet 边界条件），使权重场在网格表面平滑过渡到未改动区；
5. **写入与归一化**：只写入非固定且相对上游 L1 权重变化 `> 0.004` 的顶点；软阈值 `0.0008` 清理微尘权重后取前 4，重归一化到 1（误差 `< 1e-7`）。`JOINTS_0` 为 `UNSIGNED_BYTE`（槽位 `0..51` 均在 `0..255` 内，格式无需变更），`WEIGHTS_0` 为 `float32`。

### 权重改动统计与保护边界

| 项目 | 结果 |
| --- | --- |
| 主网格顶点总数 | `141,258` |
| 权重改动顶点数 | **`3,160`**（对应 `1,747` 个焊接后手皮肤图节点，含其 UV 缝同位置重复顶点） |
| 未改动主网格顶点数 | **`138,098`**，`JOINTS_0` / `WEIGHTS_0` **100% 逐字节等于上游** |
| `Mouth interior`（72 顶点）权重 | **100% 逐字节不变** |
| 袖口 / 非肤色保护区重叠顶点数 | **`0`**（修改顶点最小 `y = 0.24929 m`、最小 `|x| = 0.35805 m`，远离下挂到 `y ≈ 0.16 m` 的袖摆垂布） |
| 修改顶点上游非 Hand/ForeArm 权重最大残余 | `< 0.02`（被 `w_hand_share` 平滑缩放衰减到 0，无硬切换） |
| 全部 141,258 顶点权重和最大误差 | **`5.22e-8`**（要求 `< 1e-5`）；NaN/Inf = `0`；越界或负关节索引 = `0`；正权重重复槽位 = `0` |

---

## 4. 结构与字节边界（逐字节核验）

校验脚本 `finger-fix/verify_glb_bytes.py`（纯 Python 标准库，无第三方依赖）结果：`all_byte_level_checks_passed = true`。

| 边界项 | 断言结果 |
| --- | --- |
| 原节点数组 `nodes[0..23]` 索引与 TRS/scale/名称 | **100% 不变**；除 `leftHand`（node `8`）与 `rightHand`（node `14`）仅在 `children` 末尾追加 5 个指根外，其余 22 个原节点 JSON **完全相等**（手节点原无子节点，其余字段逐字相等） |
| 30 个新指骨节点位置 | 全部追加在 **`nodes[24..53]`**，不插中间、不引起任何原节点索引位移；父子树无环、每个新节点仅一个父节点、全部从场景根可达 |
| `skins[0].joints` | 前 22 项与上游完全一致；长度 `22 → 52`，新关节槽位追加在尾部 `22..51`；`JOINTS_0` 存的是 `skin.joints` 槽位下标 |
| 逆绑定矩阵 IBM | 追加新 accessor / bufferView 在 BIN 尾部；新 IBM 前 `22 × 64` **字节与上游原 IBM 逐字节一致**；后 30 个矩阵满足 `G_rest × IBM = I` 误差最大 **`1.08e-7`** |
| 主网格 BIN 非 J/W 字节 | 上游 BIN 前缀范围内、除主网格 `JOINTS_0`/`WEIGHTS_0` 两段缓冲之外的**所有字节 100% 不变**（覆盖 `POSITION`/`NORMAL`/`TEXCOORD_0`/`COLOR_0`/`COLOR_1`/索引/13 个 morph target/原 IBM/`Mouth interior` 权重/贴图 JPEG 数据） |
| accessors / bufferViews / meshes / 材质 / 贴图 / 顶层 JSON | 原 `accessors` 与 `bufferViews` 条目全部原样保留（各仅在末尾追加 1 项）；`meshes` JSON、材质、贴图、`images`、scenes 根列表完全相等；`VRMC_vrm.meta`、`expressions`（**18 个表情 preset**）、`lookAt` 以及 `humanoid` 内除 `humanBones` 外字段全部不变；原 22 个 `humanBones` 键值不变 |

---

## 5. three-vrm 与 VA 实跑验证

环境：Node `three@0.188.0` + `@pixiv/three-vrm@3.7.0`，Playwright Chromium（SwiftShader WebGL2，启动参数含 `--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader`），在页面内加载 `base.vrm`（上游原版）与 `cand.vrm`（本 PR 新模型）实跑。测试脚本（`run_three_vrm_va_test.mjs`）会自动校验 VA `hand-gestures.js` / `hand-rig.js` / `limb-ik.js` 的 SHA-256 与上游原版一致，确保**未修改 VA 代码**。

### 5.1 three-vrm 加载与人形骨

- 原版 `base.vrm` 与新模型 `cand.vrm` 加载均为 **0 报错、0 警告（含 0 条 unknown human bone 警告）**，页面运行期 `pageErrors = 0`、`consoleErrors = 0`、`consoleWarnings = 0`；
- `vrm.humanoid.humanBones` 非空数量 **22 → 52**；`skin.skeleton.bones` 长度 **22 → 52**；52 个键的 `getNormalizedBoneNode` 与 `getRawBoneNode` 全部非空；
- 加载后 `skeleton.boneInverses` 前 22 个矩阵与上游差 **`0`**，前 22 个 bone 顺序完全一致。

### 5.2 VA `findFinger` 命中

按 VRM 1.0 合法段名遍历 30 个指骨（拇指 `Metacarpal/Proximal/Distal`，其余四指 `Proximal/Intermediate/Distal`，两侧共 30 个合法查询）：

| 指标 | 上游原版 22 骨 | 本 PR 新模型 52 骨 |
| --- | --- | --- |
| VA `findFinger` 合法指骨查询命中 | **0 / 30** | **30 / 30** |
| `createHandRig` 初始化实际发出的 14 次查询命中 | **0 / 14** | **14 / 14** |
| `createHandRig` 内部 `knuckles` 非空数（共 8） | **0 / 8** | **8 / 8** |

### 5.3 VA 未修改 `createHandGestures` 实跑与既有行为说明

按 `avatar.js` 的 `rig` 映射、`findFinger` 实现与 `hand-gestures.js` 调用方式（末尾 `vrm.update(0.016)`）实跑：

| 预设 / 参数 | 原版表现 | 新模型实测（`Intermediate` 原始骨局部转角） | `Proximal` 原始骨局部转角 |
| --- | --- | --- | --- |
| 共享 `action-presets.json` 的 `pose-heart`（`mode: aim`，`curl: [0.73, 0.14]`） | `knuckles` 全空，手指刚性不弯 | **`41.83° / 49.85° / 57.87° / 65.89°`**（左右对称 8 个关节全部转动） | `0.02°–0.05°`（基本不转） |
| 自定义 `aim` + `palm: [0, 1, 0]` + `curl: [0.85, 0.10]` | 手指刚性平直 | **`48.70°–65.89°`**（自然向掌侧卷曲，见证据图 04 第②行） | `0.02°–0.05°` |
| 自定义 `aim`（仅给 `right`）+ `curl: [0.38, 0.045]` | 手指刚性平直 | **右手 `21.77°–29.51°`**，左手未设 `curl` 保持不弯 | `0.02°–0.05°` |
| 内置 `wave`、`kiss`、`dance`（`hand` 未设 `curl`） | 手指平直 | `Intermediate` 不额外弯曲（符合 VA 代码逻辑，`curl` 仅在 `aim.curl` 存在时调用）；`createHandRig` 的 `palmBasis`/`fingerAxis` 改由真实中指骨计算，腕手姿态稳定、0 报错 | — |

**如实说明 VA 当前代码的两个既有行为（本 PR 不修改 VA 代码）：**

1. `desktop/hand-rig.js` 的 `curl` **只旋转 4 个 `Intermediate` 关节**，且旋转轴为模型前向 `front`（世界 `(0,0,1)` 随模型朝向旋转后的轴）。因此当掌心朝向与 `front` 接近平行时（如 `pose-heart` 的 `palm: [0.18, 0, 1]`），`curl` 表现为指节的向心侧向弧弯（证据图 04 第①行）；当掌心朝上（`palm: [0, 1, 0]`）且手指横向时，`front` 与掌铰链轴接近，表现为自然掌侧屈曲（证据图 04 第②行）。拇指、`Proximal` 与 `Distal` 不直接被 VA `curl` 驱动，但可通过 `vrm.humanoid.getNormalizedBoneNode` / `getRawBoneNode`、VRMA 或自定义动画通道完整驱动（证据图 02、03 展示了全部 30 指骨的三段驱动能力）。
2. Gemini 专属动作配置 `config/model-actions/gemini.json` 为 `pose-heart` 配置了 `armBase: "idle"` 与手臂 `timeline` 关键帧。按 VA `avatar.js` 的逻辑（`restingArms = !clip && armBase === 'idle'`，且仅 `if (!clip && !restingArms)` 才调用 `handGestures.apply(...)`），在加载该模型专属配置时，`pose-heart` 会跳过程序手部引导改走 `timeline` 腕臂关键帧，手指随腕骨运动但不会被该预设的 `curl` 弯折。**共享预设、未设 `armBase: "idle"` 的内置动作、自定义 `aim.curl` 动作以及通用 VRM 人形骨通道**均不受此限制，可直接使用本 PR 补齐的指骨。

### 5.4 单指独立性与隔离性量化

- **30 根骨逐根单独旋转测试**：
  - 通过原始骨骼世界铰链旋转 `25°`：**30/30** 根均显著驱动自身指部皮肤（最大顶点移 `1.71 mm` 至 `16+ mm`），**未改动的 `138,098` 个非目标顶点最大位移 = `0.0 m`**，**对侧手最大位移 = `0.0 m`**；
  - 通过通用 `humanoid` 归一化通道（`getNormalizedBoneNode(hb)` 绕世界屈曲轴旋转 `25°` + `vrm.update(0.016)`）：**30/30** 根均驱动自身皮肤，非修改集顶点最大位移 `4.32e-8 m`。
- **单指三段独立弯曲时的跨指干扰（左手指实测）**：

| 独立弯曲的手指 | 三段驱动角度 | 对目标指骨权重 `< 0.01%` 的其他顶点最大位移 | 对目标指骨权重 `< 5%` 的平滑过渡区最大位移 |
| --- | --- | --- | --- |
| 食指 Index | 45° / 60° / 40° | **`0.014 mm`** | `0.433 mm` |
| 中指 Middle | 45° / 60° / 40° | **`0.007 mm`** | `0.513 mm` |
| 无名指 Ring | 45° / 60° / 40° | **`0.017 mm`** | `0.534 mm` |
| 小指 Little | 48° / 62° / 42° | **`0.013 mm`** | `0.430 mm` |
| 拇指 Thumb | CMC / MCP / IP 内收屈曲 | **`0.002 mm`** | `0.299 mm` |

说明：`<0.01%` 权重区域包含其他四指的全部核心指管，其最大位移仅 **1–17 μm**，证明单指弯曲几乎不串到邻指；`<5%` 过渡区仅存在于掌指关节与指蹼平滑混合带（其少量跟随为平滑皮肤过渡而非串指）。

### 5.5 静息与表情回归（含诚实的数值反面）

- **未改动顶点（138,098 个）与 `Mouth interior`（72 个）在静息下的 CPU 蒙皮位移 = `0.0 m`（精确为 0）**；18 个表情的 morph target 与绑定定义 JSON/字节 100% 未动；
- 静息下全网格 141,258 顶点与上游原版最大 CPU 蒙皮坐标差为 **`8.94e-8 m`（约 89 纳米）**，仅出现在新旧骨权重混合的关节过渡顶点：原因是上游原 22 骨自带的 IBM 与其 GLB 节点静止矩阵存在约 `6e-6` 的固有微小偏差（原模型自带，不在我们改动范围），而新增 30 骨的 IBM 是精确 `G_rest^-1`，两者按权重线性合成时产生亚微米级合成差；
- 静息手部特写同机位 A/B 渲染（`1100 × 850`，MSAA 开启）像素级对比：左掌面 `7 / 935,000` 像素有差（最大通道差 `1/255`，完全相同像素比例 `99.9993%`），左手背 `50` 像素（最大差 `7/255`，相同比例 `99.9947%`），右掌 `39` 像素（最大差 `2/255`），右手背 `94` 像素（最大差 `2/255`），差异像素全部位于轮廓边缘抗锯齿采样点，外观目视完全一致（见证据图 01）；
- 表情 `happy`、`surprised`、`aa`、`blink`（强度 `1.0`）在新模型与上游原版同机位渲染下 **RGB 三通道像素差 = `0`（差异像素数 `0 / 935,000`）**（见证据图 04 下排）。

---

## 6. 各姿势蒙皮数值与看图冷读记录

### 6.1 全手姿势数值

| 姿势（三段驱动） | 最大蒙皮位移 | NaN 数 | 修改区原长 ≥1 mm 边的最大伸缩比 | 同批边平均伸缩比 |
| --- | --- | --- | --- | --- |
| 五指张开 `spread` | `19.15 mm` | `0` | `1.65` | `1.029` |
| 半握 `half` | `44.76 mm` | `0` | `2.71` | `1.076` |
| 握拳 `fist`（55°/70°/45° + 拇指压食指） | `57.76 mm` | `0` | `4.23`（少数指蹼根压缩边） | `1.127` |
| 拇指对掌 `opposition` | `30.02 mm` | `0` | `3.40` | `1.029` |

按“每个报喜的数都要有反面”如实补充：在 55°/70°/45° 这种深度握拳姿态下，指间蹼底部少数短边会出现局部压缩（上表最大伸缩比 `4.23` 对应个别 `l0 ≈ 2.5 mm` 的指蹼根边收缩到约 `0.6 mm`，平均伸缩比 `1.13`）；在大图 02 第③行掌心斜视角可见握拳指间有轻微皮肤贴合/小缝隙，属于线性蒙皮在深度蜷曲下的正常褶皱与挤压，没有尖刺、飞点或袖口拉扯。

### 6.2 逐张 `read_image` 冷读与修正记录

所有最终交付 PNG 均经作者用 `read_image` 工具逐张打开冷读（放大检查指节轮廓、折痕内侧、非目标指与袖口）。过程中发现并修掉了以下真实问题：

1. **初版跨指权重在指蹼处有硬切换与局部权重孤岛**：最初纯欧氏距离高斯 `softmax` 把相邻近节 `Proximal` 权重集中给了单一指骨，叠加 UV 切缝把网格图拆成几十个孤岛、部分暗色 AO 像素被硬阈值排除形成“钉死”权重孔洞，单指弯曲时指蹼边最大拉伸达 **16×**。冷读数值与局部放大后立即定位，改为 **UV 缝同位置顶点焊接 + 纯轴向弧长指节权重 + 无 `argmin` 平滑 partition-of-unity + 网格 Laplacian 平滑**，重测单指弯曲最大边伸缩比降至约 `1.6–2.3` 且无孤岛钉点；
2. **拇指屈曲方向与机位透视缩短问题**：最初把拇指统一绕 `cross(d_finger, palmN)` 轴往 `-Y` 弯，在正 `-Y` 掌心机位下拇指正对着镜头弯，严重透视缩短成小钩/小圆包，握拳时拇指直垂像尖牙。改为基于实测局部骨轴（+Y 骨长、+Z 掌侧）做三维局部欧拉 FK 数值求解，为左右手分别求出拇指在 `single_thumb`（内收弯钩）、`half`（半收搭掌）、`fist`（拇指搭压食指背侧）与 `opposition`（拇指三节内收贴近食指掌侧）的自然角度，并选取不遮挡的斜视角展示；
3. **证据拼图裁切与黑边问题**：中间版拼图因裁剪框超边界填充黑色及强行改宽高比压缩高度，出现黑边和手指被上下截断。改为只在图像边界内平移裁剪框、超出时等比 letterbox（背景色与原图底色一致），骨架叠线直接画在面板内部图像上避免越界，并为所有文字加最大宽度自适应。最终 4 张图再次逐张 `read_image` 复核：指节完整、骨点贴指、左右手与袖口干净、无黑边无裁切。

未覆盖范围说明：受子代理深度限制本次未再派生独立复审子代理，全部由主执行代理逐张多轮冷读自查完成；未在 Blender 等第三方 DCC 中做额外导出往返（刻意避免 DCC 重写几何/贴图/材质，所有修改直接在 GLB/VRM 二进制结构上精确增量完成）。

---

## 7. 可复现方法

`finger-fix/` 内所有脚本与数据齐全，**从上游原版 `model.vrm` 一键重跑出完全相同 SHA-256 的 `model.vrm` 只需 Node.js（零第三方 npm 依赖）**。

### 7.1 一键精确重跑 `model.vrm`（必过）

```bash
# 输入：上游原版 assets/models/ai-girls/04_Gemini_V2/model.vrm
#       SHA-256 = c3ad47c001fb1e0b4dfcad4549ef85a8dabe010510e208922e2587264bf6fccf
node finger-fix/build_finger_model.mjs \
  assets/models/ai-girls/04_Gemini_V2/model.vrm \
  finger-fix/finger-rig-data.json \
  /tmp/rebuilt-gemini.vrm

sha256sum /tmp/rebuilt-gemini.vrm
# 期望输出：c2bf8206902a7b9ec08d654b2aa531ea2947f66ad4567f310ea107c35089904b
```

已连续运行两次并加上从上游原始文件全新输出验证，三次输出逐字节 `cmp` 完全一致（`size = 59,807,492` B）。

### 7.2 重算权重生成 `finger-rig-data.json`（确定性）

依赖 Python 3、`numpy`、`Pillow`（Pillow 仅用于采样 baked 贴图以区分皮肤与袖口颜色）：

```bash
python3 finger-fix/compute_finger_weights.py \
  assets/models/ai-girls/04_Gemini_V2/model.vrm \
  /tmp/regen-finger-rig-data.json
cmp /tmp/regen-finger-rig-data.json finger-fix/finger-rig-data.json && echo IDENTICAL
# 期望 SHA-256（两者相同）：dc3b828d4ec9bc47bc879528016736a4f539c3163d1ee30f1d0f8bb05e9cea98
```

骨点自动测量脚本（截面环质心拟合 + 截面 clearance 校验）也一并附上：

```bash
python3 finger-fix/measure_finger_centerlines.py <base-model.vrm> /tmp/measure-out
python3 finger-fix/measure_joint_positions.py   <base-model.vrm> /tmp/measure-out
# 生成 /tmp/measure-out/joint-design.json（骨点测量值、分段长度、截面 clearance 与 inside 标记）
```

### 7.3 纯标准库字节级断言

```bash
python3 finger-fix/verify_glb_bytes.py \
  assets/models/ai-girls/04_Gemini_V2/model.vrm \
  <新 model.vrm 路径> \
  finger-fix/finger-rig-data.json \
  /tmp/byte-report.json
# 期望打印：ALL_BYTE_LEVEL_CHECKS_PASSED = True
```

### 7.4 three-vrm + 未修改 VA 实跑与证据图重生成

需要 Node 依赖 `three`（测试用 `0.188.0`）、`@pixiv/three-vrm`（测试用 `3.7.0`）、`vite`，以及 `playwright` 与 Chromium（支持 SwiftShader WebGL2）：

```bash
# 先准备 VA 的 config/action-presets.json（脚本会自动拉取或从 VA_DESKTOP_DIR 读取并校验 SHA-256 的未修改 hand-gestures.js / hand-rig.js / limb-ik.js）
NODE_MODULES_DIR=<含 three 与 @pixiv/three-vrm 与 vite 的 node_modules 目录> \
PW_ENTRY=<playwright index.js 路径或包名> \
CHROME_BIN=<Chromium 可执行文件路径> \
VITE_PORT=16472 \
node finger-fix/run_three_vrm_va_test.mjs \
  <上游原版 model.vrm> <新 model.vrm> <VA config/action-presets.json>

# 生成机器可读结果（OUT_DIR 默认 ./va-test-out）：
#   va-test-out/runtime-verification.json, va-test-out/manifest.json
# 并生成 4 张证据图到 va-test-out/boards/：
python3 finger-fix/build_evidence_boards.py ./va-test-out ./va-test-out/boards
```

运行环境若只能通过自定义脚本加载 `three`，`run_three_vrm_va_test.mjs` 内部使用 Vite dev server 解析 `three` / `@pixiv/three-vrm`，与上游 PR #3 的测试方式一致；端口默认 `16472`（可通过 `VITE_PORT` 指定），服务与浏览器在 `finally` 中按实例关闭，无 `pkill` 等全局杀进程操作。

`finger-verification.json` 为本 PR 最终提交模型的完整机器可读核验报告（`allChecksPassed: true`）。

---

## 8. 许可、署名与改动声明（CC BY-NC-SA 4.0）

本次修改**沿用原模型许可**，不引入新的许可证，也不改变非商业用途限制。

- **目录许可证**：上游 `assets/models/ai-girls/LICENSE.md`（AI 娘动作版模型授权）明确规定该目录的 `model.vrm` 文件遵循 **CC BY-NC-SA 4.0**（署名、非商业性使用、相同方式共享）：
  - 中文摘要：<https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans>
  - 许可证正文：<https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode>
  - 非商业分享须保留署名、来源和许可链接并注明改动；公开分享衍生版本须沿用相同许可证。
- **VRM `meta` 内嵌署名与权限核对**（`extensions.VRMC_vrm.meta`，本 PR 未改一个字节）：
  - `name`：`Gemini 娘`；
  - `authors`：`["ApprenTice (model source)", "ZipZipPipe (character design)", "VA contributors (VRM adaptation)"]`；
  - `references`：`https://www.aplaybox.com/details/model/3uR3BbUTlkUW`、`https://www.bilibili.com/video/BV1tE9XBbErS/`；
  - `licenseUrl`：`https://vrm.dev/licenses/1.0/`，`otherLicenseUrl`：`https://creativecommons.org/licenses/by-nc-sa/4.0/`；
  - `modification`：`allowModificationRedistribution`，`allowRedistribution`：`true`，`creditNotation`：`required`，`commercialUsage`：`personalNonProfit`。
- **署名链（与上游 `LICENSE.md` 一致，非 Claude 的署名照抄，Gemini 同属本目录同一授权与署名体系）**：
  1. 原角色设计：**ZipZipPipe**《大 AI 与小 AI 们》（原角色设计视频：<https://www.bilibili.com/video/BV1tE9XBbErS/>）；
  2. 3D 模型：**ApprenTice** 发布的「AI 娘全家桶」（原包：<https://www.aplaybox.com/details/model/3uR3BbUTlkUW>，原包说明 3D 改编沿用 CC BY-NC-SA 4.0）；
  3. 动作版 / VRM 转制：**VA 项目贡献者** 转换为 VRM 1.0、调整站姿与朝向并加入基础表情和口型。
- **本次改动声明**：`wobenshiwomu` 于 **2027-01-01** 对 `04_Gemini_V2/model.vrm` 做出如下衍生修改并注明出处：仅增量添加 30 根 VRM 1.0 手指人形骨及其层级、`humanBones` 映射、逆绑定矩阵与指部蒙皮权重，同步更新 `catalog.json` 中 Gemini 条目的 `size`/`sha256`；未改动几何、法线、UV、顶点色、贴图、morph/表情、原 22 骨与袖口权重。修改版继续以 **CC BY-NC-SA 4.0** 发布，署名与来源如上完整保留。
