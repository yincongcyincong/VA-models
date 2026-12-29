# 啦咘啦哆警长与杜兵警员

![两位警员在 VA 中的模型预览](Preview.png)

| 角色 | 模型 | 普通话参考音频 | 音色配置 |
| --- | --- | --- | --- |
| 啦咘啦哆警长 | [Labrador.vrm](Labrador.vrm?raw=true) | [Labrador-Reference.wav](Labrador-Reference.wav?raw=true) | [Labrador.voice.json](Labrador.voice.json?raw=true) |
| 杜兵警员 | [Doberman.vrm](Doberman.vrm?raw=true) | [CosyVoice2 原声](Doberman-Official-Reference.wav?raw=true) · [ZipVoice 备用录音](Doberman-Reference.wav?raw=true) | [Doberman.voice.json](Doberman.voice.json?raw=true) |

把同一角色的 VRM、音色配置和全部 WAV 保存在同一个目录，保留原文件名。VA 会检查配置里的每段录音，杜兵需要同时下载两份 WAV。在 VA 的「模型库 → 预览本机文件」中打开 VRM 并应用。

## 1.1 版口型

移除睁眼和眨眼贴图上的固定笑线。闭嘴时的微笑和说话时的开合由同一张嘴部网格控制，沿用 VRM 的 `aa` 口型。升级时替换对应的 VRM，在 VA 中重新应用即可。参考音频和音色配置保持不变。

![上排为啦咘啦哆警长，下排为杜兵警员。每排从左到右为闭嘴、半张嘴和张嘴](Speech.jpg)

## 模型与音色

两款模型用本机 Hunyuan3D-2mv 重建。啦咘啦哆警长的手掌网格、尾巴蒙皮、鼻梁和闭眼贴图，以及杜兵警员的鼻部、制服、袖口和肩部修正，都保存在 VRM 内。macOS 和 Windows 共用同一份 VRM。

杜兵默认使用 CosyVoice2，参考音频为 6.0 秒的角色原声。啦咘啦哆默认使用 ZipVoice，切换到 CosyVoice2 时使用同一份录音和台词。两人的 ZipVoice 录音均由 Kokoro 合成，采用原创台词。啦咘啦哆使用 `zm_yunyang`，杜兵使用 `zm_yunxi`。[Kokoro 模型与音色许可](https://huggingface.co/mlx-community/Kokoro-82M-8bit/tree/7e173a214392b1e0cb397e71c9745cbd14c06063)

模型是基于宝宝巴士动画《安全警长啦咘啦哆》的同人创作。角色设计与标识归原权利人，模型的使用和署名条件见 VRM 元数据及本仓库署名说明。[宝宝巴士角色页](https://www.babybus.com/global/zh-hant/character) · [模型署名](../ATTRIBUTION.md)

## 官方原声出处

- [《安全警长啦咘啦哆》故事专辑（宝宝巴士）](https://act.babybus.com/share/audioshare?albumid=yr4&pid=NQ)
- [《杜兵拜师记》（宝宝巴士官方频道）](https://www.youtube.com/watch?v=DRu5yHhsiCU)
