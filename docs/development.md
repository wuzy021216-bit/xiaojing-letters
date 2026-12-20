# 开发说明

## 项目结构

| 路径 | 用途 |
| --- | --- |
| `game/life.py`、`days.py` | 作息、收入、房租、礼物和时间推进 |
| `game/journey.py`、`chapters.py`、`friendship.py` | 长期经历、职业章节、朋友关系与纪念日 |
| `game/weekbook.py`、`storage.py` | 信匣周索引、存档、阅读状态和记忆 |
| `game/story*.py`、`model_prompt.py` | 构造请求、校验回复和应用剧情 |
| `desktop.py`、`desktop_audio.py` | Tk、像素画布和可选音频 |
| `content/chats.tsv` | 可编辑的离线对白，每行第一个制表符前是话题标记 |
| `art/packed`、`sounds` | 电脑试玩的画面、音频及数据 |
| `tools/usb_update.py` | Windows 电脑端，通过兼容串口协议发送游戏更新 |

## 离线测试

在已安装依赖的虚拟环境里执行下列命令。回归测试使用临时存档、模拟网络和模拟串口。Windows 上会用虚构值测试系统加密接口。在其他系统上该接口仅用测试替身代替。

```sh
python tools/test_all.py
```

修改对白后执行 `python tools/build_chats.py`。保留每行的主题和对话字段结构。修改人物、障碍物或场景后执行 `python tools/build_motion.py` 再运行测试。它会更新碰撞表和局部特效文件。重新生成字库可执行 `python tools/build_font.py /path/to/NotoSansCJK-Regular.ttc`，需要含简体中文和等宽简体中文的完整 TTC 集合。

## USB 同步

电脑端在 Windows 用户目录用 DPAPI 保存凭据和待发包。同步要求设备提供稳定的 USB 序列号及兼容的 XJGINFO 响应。仅连接自己信任的设备。检测到多个候选串口时会暂停选择，可在 PowerShell 设置 `$env:XJ_PORT = "COM5"`，将示例改为实际端口。握手和编号用于区分设备，不能验证设备真伪。

运行 `python launch.py clock` 可单独校时，无需密钥。配置好联网密钥后，`python launch.py sync` 更新一次。`python launch.py watch` 在窗口打开期间持续检查，跨时段可能产生多次请求。重新生成失败的请求前请先核对费用。普通重连优先使用本地加密缓存。请勿在多台设备之间频繁切换同一个缓存目录。

## 挂件构建与回读

参考 [FoloToy AI Passport MicroPython](https://github.com/FoloToy/ai-passport-micropython)。硬件为 ESP32-C3、8 MiB Flash，使用固件内置的 ST7789 和 ES8311 驱动。编译环境采用 Python 3.13、mpy-cross 1.29.0.post2、littlefs-python 0.19.2 和 Pillow 12.3.0。Windows 的虚拟环境请先激活，也可将以下命令中的 python 换为虚拟环境的解释器路径。

1. 获取项目 [Releases](https://github.com/wuzy021216-bit/xiaojing-letters/releases) 中的完整镜像，另存到源码目录之外。也可使用下方指纹完全匹配的 FoloToy 官方合并运行时。
2. 在仓库根目录运行下列命令，将最后两行中的输入文件路径按需调整。构建器只复用通过校验的官方运行时前缀，重新从公开源码和素材生成整个文件系统。不要从玩家设备读取闪存镜像。

```sh
python -m pip install -r requirements-firmware.txt
python tools/test_all.py
python tools/build_firmware.py --runtime ../FoloToy-AI-Passport-full.bin
python tools/build_firmware.py --verify build/FoloToy-AI-Passport-full.bin
```

运行时前缀共 2,490,608 字节，SHA-256 为 `2b09a9ee8d1595af244f50699363377517960f38fd146d56d5de98a0cf58e68f`。可用 `--mpy-cross` 指定匹配版本的编译器路径。脚本生成完整 8 MiB 镜像和 SHA-256 文件，并将挂件上的每个文件与打包输入逐字节核对。校验使用本项目的分区配置，布局见下表。

| 起点 | 字节数 | 内容 |
| --- | ---: | --- |
| 0x000000 | 32,768 | ESP32-C3 引导程序及填充 |
| 0x008000 | 4,096 | 分区表 |
| 0x009000 | 24,576 | 空 NVS |
| 0x00F000 | 4,096 | 空 PHY 初始化区 |
| 0x010000 | 3,080,192 | 官方 MicroPython 应用及填充 |
| 0x300000 | 5,242,880 | LittleFS v2，含 main.py、编译模块、空 save 和资源 |

挂件从 `device/main.py` 启动。首次未校时只保留临时状态，校时后才开始计算离家天数。已有存档断电后可重新校时。公开版本没有个人设备的签名密钥和专用手机更新通道，保留扫码配置 Wi-Fi。通过 USB 使用 GPT 时，电脑处理请求和计费密钥，只把游戏内容发给挂件。请勿提交玩家的存档、Wi-Fi 和 API 配置。

测试建议包括首次开机、校时、翻页读信、扫码配网、重启、双击上键唤醒以及两类小游戏。使用备用设备验证升级路径。不要在有未导出进度的挂件上进行覆盖测试。
