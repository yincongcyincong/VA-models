# 02_Claude_V3 蒙皮权重修复说明（2026-12-31）

本目录的 `model.vrm` 是在原版基础上做**纯蒙皮权重修复**后的版本，用于修正下巴/下唇、内肩发丝与袖口的蒙皮错绑；外观、网格、贴图、骨骼绑定、表情与 VRM 元数据保持不变。

## 1. 问题与根因

原版 `02_Claude_V3/model.vrm`（SHA-256 `68d45e31d4537fab19872629b2363b9971a7461e77d6a0c432fda4a5ea2a2f0c`，22,693,548 字节）存在以下权重错绑：

- **下巴尖锥**：下巴与下唇前下方 85 个顶点混入了 `neck` / `spine2` 权重（该区域 `head` 平均权重仅 0.7417，最低约 0.523）。颈部弯曲或转头时，这部分脸被向下拉，正面/侧脸近景呈现尖锥。
- **发丝拉扯**：部分内肩发丝被绑到手臂骨，抬臂时被拉扯；而外展的 T-pose 侧发锁必须保留原有手臂绑定，否则会被头骨带成横向翼片。
- **袖口拉扯**：上臂/前臂袖口混入少量 `spine` / `neck` / `hips` 权重，手臂和腿部动作会拉扯袖口。

## 2. 修改内容（只改蒙皮权重）

只改写主 `SkinnedMesh`（`tripo_node_ec785dab`，51,924 顶点）的 `JOINTS_0` / `WEIGHTS_0`（即 `skinIndex` / `skinWeight`）：

| 项目 | 修改前 | 修改后 |
| --- | --- | --- |
| 下巴/下唇 85 点 `head` 平均权重 | 0.7417 | 1.0000（最低 0.99958） |
| 表情 morph 面部 1,497 点 `head` 平均权重 | 0.9962 | 0.9998 |
| 内肩发区手臂权重 | 0.0710 | 0.0078 |
| 袖口区域错绑权重 | 含 `spine`/`neck`/`hips` 混入 | 清理并归回前臂链 |

- 共修改 **624 个顶点**；仅 `JOINTS_0` / `WEIGHTS_0` 区间内 **10,418 字节**发生变化，变化范围已逐字节核对。
- **未改动**：GLB header、JSON 块（节点/骨骼/绑定矩阵/材质/贴图/morph 定义/VRM 元数据）、`POSITION`、`NORMAL`、`TEXCOORD_0`、`COLOR_0/1`、全部 morph 目标几何、`boneInverses`、骨骼静止变换、贴图与材质。
- 文件大小保持 22,693,548 字节。
- 原文件 SHA-256：`68d45e31d4537fab19872629b2363b9971a7461e77d6a0c432fda4a5ea2a2f0c`。
- 新文件 SHA-256：`93044b6e4a2562b9aad8f8d9ccfb7395a27b81f3c50e853ee873f4a25e01e25b`（根目录 `catalog.json` 中的 Claude 条目已同步更新）。

## 3. 验证

在真实 SkinnedMesh 上完成（机器可读结果见 `weight-fix/fixed-vrm-verification.json`）：

- 对修复后的文件再次运行同一权重修复：**0 顶点改动**（幂等）。
- 修复后文件与"原文件 + 运行时同一修复"在 `type` / `sit` 坐姿下蒙皮顶点位置最大差 `4.77e-7 m`（仅来自 GLTFLoader 加载时的浮点权重归一化），即二者等效。
- 下巴相对头骨刚性（85 个采样点）：
  - `type` 坐姿平均下垂 **0.210 cm → 0.000 cm**；`sit` **0.057 cm → 0.000 cm**；
  - 头部左右转 ±31°：**0.277 / 0.274 cm → 0.000 cm**（最大 0.518 / 0.517 cm → 0）。
- 坐姿检查（鞋底贴地、指尖落位、`human.update()` 幂等）全部通过；无 50° 折颈、无 PBD、无几何抬升。
- 原始文件在构建前后 SHA-256 不变；`POSITION`/`NORMAL`/`UV`/`COLOR`/morph/`boneInverses` 与原文件逐字节一致。

`weight-fix/` 目录：

- `01-avtype-desk-hair.png`、`02-shoulder-chin-headturn.png`、`03-cuff-face-detail.png`：左=原版权重、右=修复权重（同一骨骼与姿态渲染；右侧效果即本文件权重）。
- `fixed-vrm-verification.json`：机器可读验证结果。
- `fixed-vrm-sha256.txt`：修复后文件 SHA-256。

## 4. 复现 / 方法

修复算法与完整实现位于 `wobenshiwomu/Ancient-office`：

- `src/claude-rig-weights.ts`：纯权重修复核心（只计算 `skinIndex`/`skinWeight`，不读写几何/骨骼）
- `src/claude-fix.ts`：把修复结果写回主 SkinnedMesh（只写这两个属性）
- `tests/claude_weights_only.test.mjs`、`tests/claude_mesh_regression.mjs`：阈值、幂等与真实网格回归测试

本目录的 `model.vrm` 由同一算法应用后，仅把新的 `JOINTS_0`/`WEIGHTS_0` 字节写回 GLB 对应区间得到；JSON 块与其余 BIN 字节逐字节保持原样。

## 5. 许可、署名与改动声明（CC BY-NC-SA 4.0）

- 本模型沿用 `assets/models/ai-girls/LICENSE.md` 的 **CC BY-NC-SA 4.0**：非商业性使用、须保留署名与来源、公开分享衍生版本须采用相同许可并注明改动。
- 原角色设计：**ZipZipPipe**《大 AI 与小 AI 们》；3D 模型：**ApprenTice**「AI 娘全家桶」；VRM 动作版转制：**VA 项目贡献者**。
- 本次改动（2026-12-31，由 **wobenshiwomu** 完成）：仅按上文所述修复 `JOINTS_0`/`WEIGHTS_0` 蒙皮权重，修改后的模型以相同 CC BY-NC-SA 4.0 许可提供；原版文件保留在 Git 历史中，可按原 SHA-256 校验。
