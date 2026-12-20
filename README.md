# 小鲸来信 · Letters from Xiaojing

小鲸第一次离家，在北京一家酒吧上夜班。你替她挑一条围巾，几天后，可能会在她寄回家的生活相册里看见它。她有自己的排班、朋友和想做成的事。你可以回信、寄东西，也可以等她自己拿主意。

<p align="center">
  <img src="docs/home.png" width="240" alt="小鲸在书桌前看手机">
  <img src="docs/inbox.png" width="240" alt="独立的信件和消息入口">
</p>

这是为 AI Passport 制作的中文生活模拟游戏。项目包含挂件端、共享游戏逻辑、电脑试玩、USB 同步工具和固件构建脚本。首次启动不需要 API 密钥。

## AI Passport 安装

1. 在 [Releases](https://github.com/wuzy021216-bit/xiaojing-letters/releases) 下载完整镜像 `FoloToy-AI-Passport-full.bin`。本版针对 ESP32-C3、8 MiB 闪存和 240 × 320 屏幕。玩法只用上、下、确认三键。
2. **完整刷写会覆盖已有固件、存档和网络配置。** 如有需要，先用旧应用支持的方式导出进度。在 AI Passport 刷写工具里选择完整镜像，从地址 `0x0` 写入。请勿单独刷写字库、运行时或其他素材文件。
3. 若首次启动显示“校准北京时间”，用上下键选中日期、小时、分钟，按确认进入编辑，再按确认结束。选“保存时间”进入游戏。也可以接入安装了本项目依赖的 Windows 电脑，双击 **USB校时.cmd**。
4. 主界面按上切到小鲸家，确认打开信匣，按下进入菜单。要自动校时或获取北京天气，在“设置”里选择“联网设置”，按挂件提示配网。选择“保时待机”后，连续按两次上键唤醒。

固件版本为 `2026122101`，处于社区测试阶段。完成了构建、分区和文件系统回读、模拟启动和电脑端回归。尚未在空白实体挂件上刷写验证。详见[构建与校验](docs/development.md)。

## 试玩

安装含 Tk 的 Python 3.11 至 3.13。下载并解压整个项目，在项目目录执行以下命令。Windows 示例使用 PowerShell。

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe launch.py demo
```

以后直接双击 **电脑试玩.cmd**。在安装了 Tk 的 macOS 或 Linux 上，可用以下命令启动离线版。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python launch.py demo
```

### 第一封信

1. 在主页按 **↑** 切换到小鲸家，按 **Enter** 打开信匣。用 **↑ ↓** 选信件或消息，按 **Enter** 确认。信件和聊天分开按周查看。空格也可确认。
2. 在主页按 **↓** 打开菜单。去商城挑礼物，看看关系网里的新朋友。小游戏可以赚寄礼物用的零钱。雨巷快跑里，按 **↑** 跳过水坑，按 **↓** 滑过雨棚。
3. 想早点看见后续，可以在电脑的设置中选择“推进一天”。这会改变试玩存档的时间。小鲸的工作、朋友、回信和纪念日会随日子发展，周相册随来信送达。

## 联网与存档

- 默认离线。基础生活模拟、预置对白、回信和小游戏可直接体验。联网生成新剧情需要玩家自己的 OpenAI API 项目，可能产生费用。
- 在 Windows 上运行 **联网配置.cmd** 后，可在游戏设置选“切换联网 / 断网”。打开联网后会按游戏时间自动更新。电脑试玩版与挂件使用各自的存档。天气请求发给 Open-Meteo，采用固定的北京坐标。
- 生成剧情时会把游戏经历、近期互动和部分游戏记忆发送给 OpenAI。预设为 `gpt-6.3-astra` 和 `xhigh`，可用性取决于项目权限。没有其他模型或服务商回退。插图使用本地素材或模型输出的图形指令绘制。
- 电脑数据目录为 Windows 的 `%LOCALAPPDATA%\XiaojingLettersCommunity`，其他系统是 `~/XiaojingLettersCommunity`。备份进度时关闭游戏，只复制 `pc-save`。请勿把存档、密钥目录、私人日志或设备备份提交到 Git。
- 只有已安装兼容小鲸协议的挂件才可使用 USB 工具。**GPT联网.cmd** 执行一次同步，**USB校时.cmd** 只校时。详见[开发说明](docs/development.md)。

## 参与开发

从 [game/life.py](game/life.py) 阅读生活规则，从 [game/player.py](game/player.py) 阅读按键与界面。运行 `python tools/test_all.py` 可在安装好依赖的环境中做离线回归测试。反馈问题时请附操作步骤、系统和 Python 版本，先遮住私人信息。

程序代码采用 [MIT](LICENSE)。角色、对白、剧情、美术、声音和字库的适用范围见[素材说明](ASSETS.md)。

## English

Letters from Xiaojing is a Chinese-language life sim designed for AI Passport. Your grown daughter moves to Beijing to work night shifts. Answer her letters, send gifts, meet her friends through their stories and watch her weekly photo albums take shape. This community test build includes the ESP32-C3 source, firmware packer, desktop player and optional USB client. The merged image overwrites previous firmware and data. Back up anything you want to keep. Hardware installation has not been verified on a blank board. Install Python with Tk and the dependencies above, then run `python launch.py demo`. Press Up to switch to her home, Enter for mail and Down for the menu. Offline play is the default. Optional Windows online features require your own API key. See [asset terms](ASSETS.md) before reusing game content.
