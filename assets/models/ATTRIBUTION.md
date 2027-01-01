# VA 可选模型与署名

## AI 娘动作版

[`ai-girls/`](ai-girls/) 收录十款源自同一模型包的动作版 VRM。DeepSeek 复用原骨骼，其余九款由 VA 添加人形骨骼和蒙皮。十款均适配基础表情和口型，并沿用原包的 CC BY-NC-SA 4.0 授权。[动作版授权与改动说明](ai-girls/LICENSE.md) · [原模型包](https://www.aplaybox.com/details/model/3uR3BbUTlkUW)

腿部初始姿态、鞋底与衣物蒙皮权重、DeepSeek 的脸部贴图及口腔材质修正都保存在各自的 VRM 中。

## 超级飞侠

### 包警长（Paul）

包警长的角色原型来自《超级飞侠》，角色设计及相关标识的权利归原权利人。VA 使用本机 Hunyuan3D-2mv 重建三维网格，制作内嵌贴图，并加入人形骨骼、机械关节蒙皮和眨眼表情。这是同人模型，角色素材的权利独立于 VA 源码的 Apache-2.0 许可。[官方角色介绍](https://www.superwings.es/personaje/paul) · [VRM](paul/Paul.vrm) · [模型预览](paul/Preview.png)

### 乐迪、小爱、多多、小青与金小子

[五款角色模型](super-wings/) 使用本机 Hunyuan3D-2mv 重建，贴图内嵌在模型中。VRM 版沿用静态 GLB 网格，按各自的肩、肘、腕和腿部位置绑定 21 根骨骼，机身与机翼整体运动，眨眼通过切换贴图实现。没有口型同步。[查看动作预览](super-wings/Actions.jpg) 四视图参考商品照片绘制，侧面和背面的遮挡细节由模型推测补全。角色设计及相关标识的权利归原权利人。[查看六角度预览](super-wings/Preview.jpg)

造型参考 · [乐迪](https://alphatoys.com/products/super-wings-transforming-jett) · [小爱](https://alphatoys.com/products/super-wings-transforming-dizzy) · [多多](https://www.rueducommerce.fr/p/r24060027177.html) · [小青](https://toptoyusa.com/product/super-wings-transforming-character-mira-5-figure/) · [金小子](https://alphatoys.com/products/5-transforming-golden-boy)

### 超级飞侠角色的原声参考

乐迪、小爱、多多、小青和金小子各附一段供 VA 音色合成使用的参考录音，取自《超级飞侠》动画或官方声优短片的公开剪辑；配音表演及录音的权利归原权利人，仅供个人非商用参考。包警长使用 [Paul-Reference.wav](paul/Paul-Reference.wav) 和 [Paul.voice.json](paul/Paul.voice.json)。

每段先用 HDemucs（htdemucs）对原混音做两轨分离并取人声轨，再按台词起止裁剪，加 12 ms 淡入淡出、去除直流分量并把 RMS 归一到约 −18 dBFS（峰值上限 0.92），保存为 24 kHz 单声道 16-bit PCM WAV。小爱和小青另做频谱处理，分别减弱重叠人声和持续底噪，保留原台词，小青在句尾增加了短暂留白。处理与质检记录见 [docs/super-wings-voice-references.md](../../docs/super-wings-voice-references.md)。

| 角色 | 参考录音（2.22–5.15 秒） | 原视频与位置 | 台词 |
| --- | --- | --- | --- |
| 乐迪 | [Jett-Reference.wav](super-wings/Jett-Reference.wav) · [Jett.voice.json](super-wings/Jett.voice.json) | [BV1u3EtzsE9e](https://www.bilibili.com/video/BV1u3EtzsE9e) 约 0:04–0:07 | 我是乐迪，每时每刻，准时送达！ |
| 小爱 | [Dizzy-Reference.wav](super-wings/Dizzy-Reference.wav) · [Dizzy.voice.json](super-wings/Dizzy.voice.json) | [BV1Cj43zsEXY](https://www.bilibili.com/video/BV1Cj43zsEXY) 约 0:00–0:03 | 我是小爱，我就是救援飞侠！ |
| 多多 | [Donnie-Reference.wav](super-wings/Donnie-Reference.wav) · [Donnie.voice.json](super-wings/Donnie.voice.json) | [BV1yc411s7Dj](https://www.bilibili.com/video/BV1yc411s7Dj) 约 0:07–0:10 | 以最好准备，迎接无限可能！ |
| 小青 | [Mira-Reference.wav](super-wings/Mira-Reference.wav) · [Mira.voice.json](super-wings/Mira.voice.json) | [BV1VF411m75L](https://www.bilibili.com/video/BV1VF411m75L) 约 0:06–0:09 | 你们呼叫的潜水天才来喽！ |
| 金小子 | [Golden-Boy-Reference.wav](super-wings/Golden-Boy-Reference.wav) · [Golden-Boy.voice.json](super-wings/Golden-Boy.voice.json) | [BV1cYsAzREBp](https://www.bilibili.com/video/BV1cYsAzREBp) 约 0:31–0:36 | 我叫金小子，我要把你们超级飞侠都比下去！ |

表中角色的 ZipVoice 和 CosyVoice2 配置共用同一段录音和台词。


## 宇宙护卫队

[风暴、闪电、彩虹、流星、霹雳与晴天](../../README.md#universe-guardians) 依据用户提供的角色图制作。用 imagegen 补齐四视图后，使用本机 Hunyuan3D-2mv 分别重建身体和头部，再拼接网格、烘焙贴图并绑定骨骼。背面和遮挡处的细节含推测。角色设计与标识归原权利人所有。

[六面预览](universe-guardians/Preview.jpg) · [动作预览](universe-guardians/Actions.jpg) · [晴天与飞行器](universe-guardians/Qingtian-Cruiser.glb)

### 彩虹护卫队

[寒露、晨曦、白云和危月](../../README.md#universe-guardians) 为同人模型，角色设计和标识归原权利人所有。以用户提供的四张动画截图为依据，使用 imagegen 补全同尺度四视图，再通过本机 Hunyuan3D-2mv 分别重建头部和身体，合并网格、投影烘焙贴图并绑定 21 根骨骼。侧背面和受遮挡的服饰细节为推测。翅膀、法杖及能量球由脚本单独建模。VRM 内置眨眼和说话口型，并附一段原声参考录音。

[六面预览](universe-guardians/Rainbow-Preview.jpg) · [动作预览](universe-guardians/Rainbow-Actions.jpg)

### 宇宙护卫队角色的原声参考

风暴、闪电、彩虹、流星、霹雳和晴天各附一段供 VA 音色合成使用的参考录音，取自《宇宙护卫队》官方预告和宣传片的公开剪辑；配音表演及录音的权利归原权利人，仅供个人非商用参考。

每段先用 HDemucs（htdemucs）对原混音做两轨分离并取人声轨，再按台词起止裁剪，加 12 ms 淡入淡出、去除直流分量并把 RMS 归一到约 −18 dBFS（峰值上限 0.92），保存为 24 kHz 单声道 16-bit PCM WAV。对初次分离后的 WAV 再做一次 HDemucs 分离作检查，被分出的伴奏轨电平比人声低约 38–49 dB。处理与质检记录见 [docs/universe-guardians-voice-references.md](../../docs/universe-guardians-voice-references.md)。

| 角色 | 参考录音（2.05–6.60 秒） | 原视频与位置 | 台词 |
| --- | --- | --- | --- |
| 风暴 | [Fengbao-Reference.wav](universe-guardians/Fengbao-Reference.wav) · [Fengbao.voice.json](universe-guardians/Fengbao.voice.json) | [BV1jJ4m1a7CN](https://www.bilibili.com/video/BV1jJ4m1a7CN) 约 0:54–0:57 | 宇宙护卫队，出发！ |
| 闪电 | [Shandian-Reference.wav](universe-guardians/Shandian-Reference.wav) · [Shandian.voice.json](universe-guardians/Shandian.voice.json) | [BV1jJ4m1a7CN](https://www.bilibili.com/video/BV1jJ4m1a7CN) 约 0:04–0:11 | 我的梦想是成为宇宙摇滚歌王，需要坚持三万六千五百天。 |
| 彩虹 | [Caihong-Reference.wav](universe-guardians/Caihong-Reference.wav) · [Caihong.voice.json](universe-guardians/Caihong.voice.json) | [BV1jJ4m1a7CN](https://www.bilibili.com/video/BV1jJ4m1a7CN) 约 0:17–0:22 | 学无止境，我还有很多不了解的东西呢，这不科学啊！ |
| 流星 | [Liuxing-Reference.wav](universe-guardians/Liuxing-Reference.wav) · [Liuxing.voice.json](universe-guardians/Liuxing.voice.json) | [BV1b5rMBgEmf](https://www.bilibili.com/video/BV1b5rMBgEmf) 约 0:35–0:38 | 这次，我一定会抓住你的！ |
| 霹雳 | [Pili-Reference.wav](universe-guardians/Pili-Reference.wav) · [Pili.voice.json](universe-guardians/Pili.voice.json) | [BV1i6421c7HA](https://www.bilibili.com/video/BV1i6421c7HA) 约 0:43–0:47 | 霹雳生气了，你们要倒霉了！ |
| 晴天 | [Qingtian-Reference.wav](universe-guardians/Qingtian-Reference.wav) · [Qingtian.voice.json](universe-guardians/Qingtian.voice.json) | [BV1i6421c7HA](https://www.bilibili.com/video/BV1i6421c7HA) 约 0:03–0:06 | 终于完成了，我的最新发明！ |

表中角色的 ZipVoice 和 CosyVoice2 配置共用同一段录音和台词。


### 彩虹护卫队角色的原声参考

寒露、晨曦、白云和危月各附一段供 VA 音色合成使用的参考录音，取自《彩虹护卫队》官方短片、预告和第一集的公开剪辑；配音表演及录音的权利归原权利人，仅供个人非商用参考。彩虹沿用 [Caihong-Reference.wav](universe-guardians/Caihong-Reference.wav)。

先用 HDemucs 分离人声，再用 DNS64 降噪，按台词裁剪并减弱背景歌声和串音。四段录音均为 24 kHz 单声道、16 位 PCM WAV，均方根电平约为 −18 dBFS。处理与质检记录见 [docs/rainbow-guard-voice-references.md](../../docs/rainbow-guard-voice-references.md)。

| 角色 | 参考录音（2.16–3.71 秒） | 原视频与位置 | 台词 |
| --- | --- | --- | --- |
| 寒露 | [Hanlu-Reference.wav](universe-guardians/Hanlu-Reference.wav) · [Hanlu.voice.json](universe-guardians/Hanlu.voice.json) | [BV1xmKn6pEv2](https://www.bilibili.com/video/BV1xmKn6pEv2) 约 0:19–0:22 | 哇，好先进的设备！ |
| 晨曦 | [Chenxi-Reference.wav](universe-guardians/Chenxi-Reference.wav) · [Chenxi.voice.json](universe-guardians/Chenxi.voice.json) | [BV1byxsegET2](https://www.bilibili.com/video/BV1byxsegET2) 约 0:00–0:02 | 欢迎光临，晨曦为您服务。 |
| 白云 | [Baiyun-Reference.wav](universe-guardians/Baiyun-Reference.wav) · [Baiyun.voice.json](universe-guardians/Baiyun.voice.json) | [BV18oxa6yEDY](https://www.bilibili.com/video/BV18oxa6yEDY) 约 0:15–0:18 | 在我心里，你是天底下最好的爸爸。 |
| 危月 | [Weiyue-Reference.wav](universe-guardians/Weiyue-Reference.wav) · [Weiyue.voice.json](universe-guardians/Weiyue.voice.json) | [BV14L1pYcEUx](https://www.bilibili.com/video/BV14L1pYcEUx) 约 3:30–3:34 | 恭喜你，获得了控制黑暗能量的能力。 |

每个 `.voice.json` 的 ZipVoice 和 CosyVoice2 两项都使用同一段录音，参考文本为表中的台词。


## 安全警长啦咘啦哆

### 啦咘啦哆警长与杜兵警员

角色设计及相关标识来自宝宝巴士动画《安全警长啦咘啦哆》，相关权利归原权利人。两款同人模型由 VA 使用本机 Hunyuan3D-2mv 重建。网格、贴图、骨骼、蒙皮、眨眼和口型随 VRM 提供。两人的 ZipVoice 参考录音用 Kokoro 配合原创台词合成。杜兵的 CosyVoice2 参考录音为 6.0 秒的角色原声，配音表演与录音的权利归原权利人。[宝宝巴士角色页](https://www.babybus.com/global/zh-hant/character) · [模型与参考音频](sheriff-team/)

### 小蝶警员与羚羚羊

[小蝶警员](xiaodie/)与[羚羚羊](linglingyang/)是基于[宝宝巴士角色](https://www.babybus.com/global/zh-hant/character)的同人模型，使用本机 Hunyuan3D-2mv 制作。角色设计、原片、配音表演及录音的权利归原权利人。小蝶 VRM 元数据限定仅作者使用、个人非营利、要求署名、禁止再分发。请遵守原文件的使用限制。

- 小蝶警员为带骨骼、表情和口型的 VRM。参考录音取自[《小蝶的发明》](https://www.youtube.com/watch?v=pQV5CqIDecs&t=27s)约第 27 至 31 秒。
- 羚羚羊为静态 GLB，无骨骼和口型。CosyVoice2 与 ZipVoice 共用 2.89 秒的参考录音「世界上就没有我打不开的锁」。原片段长 3.6 秒，使用 HDemucs 分离人声并剪去句首残留音节。该片段的原视频与时间点尚未核实。

本地使用时，请把对应角色的模型、全部参考 WAV 和同名 `.voice.json` 放在同一目录，保留文件名。

## 南宫婉与慕沛灵

角色原型来自[《凡人修仙传》动画](https://www.bilibili.com/bangumi/media/md28223043/)，角色设计及原作权利归原权利人。两款同人模型依据提供的正背面设定图制作，用本机 Hunyuan3D-2mv 分别重建头部和身体。双手沿用本地混元分指网格，分别调整掌指比例、腕部蒙皮和袖口。使用范围以各自 VRM 的内嵌条款为准。

- 南宫婉 · [VRM](nangong-wan/Nangong-Wan.vrm) · [预览](nangong-wan/Preview.jpg)
- 慕沛灵 · [VRM](mu-peiling/Mu-Peiling.vrm) · [预览](mu-peiling/Preview.jpg)

## 梅凝、南宫阙、凤冰与白凝

这四款同人模型依据提供的角色设定图制作，角色原型来自[《凡人修仙传》动画](https://www.bilibili.com/bangumi/media/md28223043/)，原作及角色设计权利归原权利人。头部和身体分别用本机 Hunyuan3D-2mv 重建，双手采用混元生成的分指网格。预览图由 VA 直接渲染。使用范围以各模型内嵌的 VRM 条款为准。

- 梅凝 · [VRM](mei-ning/Mei-Ning.vrm) · [预览](mei-ning/Preview.jpg)
- 南宫阙 · [VRM](nangong-que/Nangong-Que.vrm) · [预览](nangong-que/Preview.jpg)
- 凤冰 · [VRM](feng-bing/Feng-Bing.vrm) · [预览](feng-bing/Preview.jpg)
- 白凝 · [VRM](bai-ning/Bai-Ning.vrm) · [预览](bai-ning/Preview.jpg)

## 陆夫人

角色原型来自[《凡人修仙传》动画](https://www.bilibili.com/bangumi/media/md28223043/)，原作及角色设计权利归原权利人。此同人模型依据提供的正面和背面设定图，用本机 Hunyuan3D-2mv 分别重建头部和身体。手部沿用凤冰的分指网格，腿和脚分别取自紫灵泳装版和白衣版，并按陆夫人的身形重新适配。预览图由 VA 渲染。使用范围以模型内嵌的 VRM 条款为准。

- 陆夫人 · [VRM](lu-furen/Lu-Furen.vrm) · [预览](lu-furen/Preview.jpg)
- [泳装 · 碧海鎏金](../optional-models/swimwear/Lu-Furen-Swim.vrm) · [预览](../optional-models/swimwear/Lu-Furen-Swim.jpg) · [来源与许可](../optional-models/swimwear/README.md#署名与来源)
- [珍珠蕾丝 · 曜黑](../optional-models/pearl-lace/Lu-Furen-Pearl.vrm) · [预览](../optional-models/pearl-lace/Lu-Furen-Pearl.jpg) · [来源与许可](../optional-models/pearl-lace/README.md#署名与来源)

## 白衣紫灵

角色原型来自[《凡人修仙传》动画](https://www.bilibili.com/bangumi/media/md28223043/)，原作权利归原权利人。VA 使用本机 Hunyuan3D-2mv 重建头部，保留白衣版身体和骨骼。使用范围以 VRM 内嵌条款为准，限作者使用，个人非营利，须署名，禁止再分发。[模型](zi-ling-white/Ziling-White.vrm) · [头部预览](zi-ling-white/Preview.jpg)

## 紫灵（发束版）

角色原型来自《凡人修仙传》，角色设计及原作权利归原权利人。此 VRM 是 VA 使用本机 Hunyuan3D-2mv 制作的同人模型。根据建模参考图检查了肤色和紫色服装，并校正了背部发束高光、发根过渡和耳侧串色。VRM 内置人形骨骼、眨眼和口型。模型按内嵌的个人非营利、署名和再分发条款使用。 [《凡人修仙传》动画](https://www.bilibili.com/bangumi/media/md28223043/) · [VRM](zi-ling/Ziling.vrm) · [模型预览](zi-ling/Preview.jpg)

## 银月与宋玉（白凤仙子）

角色原型来自[《凡人修仙传》动画](https://www.bilibili.com/bangumi/media/md28223043/)，角色设计及原作权利归原权利人。两款同人模型使用本机 Hunyuan3D-2mv 重建，VRM 内嵌贴图、人形骨骼、眨眼和口型。预览图由 VA 渲染。

- 银月 · [VRM](yin-yue/Yin-Yue.vrm) · [预览](yin-yue/Preview.jpg) · [造型参考一](https://www.sohu.com/a/910947884_504412) · [造型参考二](https://www.sohu.com/a/911020562_100235981)
- 宋玉 · [VRM](song-yu/Song-Yu.vrm) · [预览](song-yu/Preview.jpg) · [造型参考](https://www.sina.cn/news/detail/5192250297942510.html) · [动画参考](https://www.bilibili.com/bangumi/play/ep1231553)

两份 VRM 均保留原有的使用限制。化身使用权限限作者，商业使用字段为个人非营利，要求署名，允许修改，禁止再分发。具体条款见各文件内嵌的 VRM 元数据。

## 凡人修仙传角色的原声参考

十位角色各附一段供 VA 音色合成使用的参考录音。录音是《凡人修仙传》动画原声的公开剪辑，不是配音演员新录制的素材；配音表演与录音的权利归原权利人，仅供个人非商用参考。紫灵的白衣版复用紫灵同一段录音，另存于 [zi-ling-white](zi-ling-white/)。

每段录音先用 HDemucs（htdemucs）对原混音做两轨分离并取人声轨，再按台词起止裁剪，加 12 ms 淡入淡出、去除直流分量并把 RMS 归一到约 −18 dBFS（峰值不超过 0.92），保存为 24 kHz 单声道 16-bit PCM WAV。作为检查，对初次分离后的 WAV 再次做 HDemucs 分离，被分出的伴奏轨电平比人声低约 26–49 dB。

| 角色 | 参考录音（4.50–9.03 秒） | 原视频与位置 | 台词 |
| --- | --- | --- | --- |
| 紫灵 | [Ziling-Reference.wav](zi-ling/Ziling-Reference.wav) · [Ziling.voice.json](zi-ling/Ziling.voice.json) | [BV1VBWC6zExE](https://www.bilibili.com/video/BV1VBWC6zExE) 约 2:03–2:09 | 还要多谢韩兄助我稳固道心，紫灵自有分寸，请韩兄放心吧。 |
| 银月 | [Yin-Yue-Reference.wav](yin-yue/Yin-Yue-Reference.wav) · [Yin-Yue.voice.json](yin-yue/Yin-Yue.voice.json) | [BV1JYJp6mEkk](https://www.bilibili.com/video/BV1JYJp6mEkk) 约 0:46–0:52 | 这掩月宗欺人太甚！主人，我们去砸场子救人吧！ |
| 宋玉 | [Song-Yu-Reference.wav](song-yu/Song-Yu-Reference.wav) · [Song-Yu.voice.json](song-yu/Song-Yu.voice.json) | [BV1Jk756QEHj](https://www.bilibili.com/video/BV1Jk756QEHj) 约 1:31–1:36 | 有任何修行上的不解之处，都可以来问我。 |
| 南宫婉 | [Nangong-Wan-Reference.wav](nangong-wan/Nangong-Wan-Reference.wav) · [Nangong-Wan.voice.json](nangong-wan/Nangong-Wan.voice.json) | [BV1qrHN6KEQD](https://www.bilibili.com/video/BV1qrHN6KEQD) 约 0:42–0:50 | 其实，当时你去掩月宗找我，我心中有欢喜，也有陌生和忐忑。 |
| 慕沛灵 | [Mu-Peiling-Reference.wav](mu-peiling/Mu-Peiling-Reference.wav) · [Mu-Peiling.voice.json](mu-peiling/Mu-Peiling.voice.json) | [BV1Pc2szkEKG](https://www.bilibili.com/video/BV1Pc2szkEKG) 约 0:51–1:00 | 道侣之事，即便是冯长老出面，我也会恳请他收回成命。师兄还是莫要纠缠。 |
| 梅凝 | [Mei-Ning-Reference.wav](mei-ning/Mei-Ning-Reference.wav) · [Mei-Ning.voice.json](mei-ning/Mei-Ning.voice.json) | [BV1nmp76CE2H](https://www.bilibili.com/video/BV1nmp76CE2H) 约 1:14–1:19 | 我想好了，韩兄。你若是要离开这里，可否带上我一起？ |
| 南宫阙 | [Nangong-Que-Reference.wav](nangong-que/Nangong-Que-Reference.wav) · [Nangong-Que.voice.json](nangong-que/Nangong-Que.voice.json) | [BV1e6Ks6CE8Q](https://www.bilibili.com/video/BV1e6Ks6CE8Q) 约 1:36–1:44 | 吴鹏，你可知自己在说什么？本宗主岂是那种、那种可随意交易的女子！ |
| 凤冰 | [Feng-Bing-Reference.wav](feng-bing/Feng-Bing-Reference.wav) · [Feng-Bing.voice.json](feng-bing/Feng-Bing.voice.json) | [BV1Wtxr6xETQ](https://www.bilibili.com/video/BV1Wtxr6xETQ) 约 0:26–0:32 | 想必这位就是声名鹊起的韩道友吧？ |
| 白凝 | [Bai-Ning-Reference.wav](bai-ning/Bai-Ning-Reference.wav) · [Bai-Ning.voice.json](bai-ning/Bai-Ning.voice.json) | [BV1zASEzoE72](https://www.bilibili.com/video/BV1zASEzoE72) 约 1:12–1:19 | 我还真以为至阳师兄是个榆木疙瘩，没想到还是能解风情。 |
| 陆夫人 | [Lu-Furen-Reference.wav](lu-furen/Lu-Furen-Reference.wav) · [Lu-Furen.voice.json](lu-furen/Lu-Furen.voice.json) | [BV1waxr6XEbn](https://www.bilibili.com/video/BV1waxr6XEbn) 约 2:08–2:17 | 只是天哭长老身死，这笔账，我宗总是要讨个说法的。 |

表中角色的 ZipVoice 和 CosyVoice2 配置共用同一段录音和台词。

## 电锯人

[电次](chainsaw-man/denji/)、[雷塞](chainsaw-man/reze/)和[玛奇玛](chainsaw-man/makima/)是《电锯人》的同人模型，角色原型来自藤本树的原作。三款 VRM 均署名为 `VA local adaptation`，保留文件内的使用限制。

## 原包署名说明

## 作者：

[ApprenTice](<https://space.bilibili.com/634972797>)

## images

`images` 中的内容为纯粹的粉丝二次创作，所有角色形象均为虚构的拟人化创作，与各 AI 产品官方立场、运营主体及相关公司无任何关联，不代表对任何 AI 产品的商业评价或技术评测。

`images` 中由本人基于原作创作的角色改编图像，依 CC BY-NC-SA 4.0 授权；转载请保留署名、来源及许可证信息，二次创作须遵循相同许可证。

原作为 [ZipZipPipe](<https://space.bilibili.com/4168597>) 的[《大 AI 与小 AI 们》](<https://www.bilibili.com/video/BV1tE9XBbErS/>)，其版权声明为「依CC BY-NC-SA 4.0非商业使用，二创同协议授权」，使用的素材已原样存放于 `references`。

DeepSeek 鲸鱼娘：上善无形原创角色，ZipZipPipe 二次设计；本目录作品基于 ZipZipPipe 图像再创作。

提示词和制作流程见 [Prompt](<./Prompt.md>)。

本次改编：正面 A 姿态立绘由内置 imagegen 生成，Tripo P2 生成静态模型，Blender 制作预览；沿用上述署名及 CC BY-NC-SA 4.0。

V2: same design reference, regenerated with Tripo H3.1.
