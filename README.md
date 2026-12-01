<div align="center">

# 🏠 IoT Smart-Home · MQTT 环境监测与设备控制

**Qt 5 上位机 + 5 个 STM32G030 下位机 + 标准 MQTT Broker**
一个可以直接跑起来的物联网小系统：温湿度/光照实时曲线、阈值报警、LED/风扇/蜂鸣器/门锁远程控制。

[![License](https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY--SA%204.0-blue.svg)](LICENSE)
[![Qt](https://img.shields.io/badge/Qt-5.14.2-41CD52?logo=qt&logoColor=white)](host/qt-mqtt-dashboard)
[![MCU](https://img.shields.io/badge/MCU-STM32G030C8T6-03234B?logo=stmicroelectronics&logoColor=white)](firmware)
[![MQTT](https://img.shields.io/badge/protocol-MQTT%203.1.1-660066)](docs/protocol.md)
[![Python](https://img.shields.io/badge/tools-Python%203.8%2B-3776AB?logo=python&logoColor=white)](tools)
[![CI](https://github.com/LewisH844/iot-mqtt-smart-home/actions/workflows/ci.yml/badge.svg)](https://github.com/LewisH844/iot-mqtt-smart-home/actions/workflows/ci.yml)
[![Issues](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

[快速开始](#-快速开始) · [架构](#-系统架构) · [协议](docs/protocol.md) · [构建](docs/build.md) · [路线图](docs/roadmap.md)

</div>

![上位机运行界面（深色主题，未接入数据时的初始状态）](docs/assets/screenshot-dashboard.png)

---

## 📖 项目简介

这是我在学习 STM32 + Qt 时做的一套**完整的物联网闭环 Demo**：下位机用 STM32G030 采集环境数据、
通过 ESP8266 的 AT 固件接入 MQTT；上位机用 Qt 5 绘制实时曲线、做阈值判断，并把控制指令发回下位机。
不含云平台、不含自研 Broker —— **只用标准 MQTT，任何 EMQX/Mosquitto 都能当服务端**。

代码量不大，但把"传感器 → MCU → 无线模组 → 协议 → 桌面端 → 人"这条链路上的每一环都趟了一遍：
ADC/DMA、单总线时序、SPI 屏幕、AT 指令状态机、MQTT 主题设计、QtCharts 双 Y 轴、QSS 换肤。

适合作为：
- 🎓 课程设计 / 毕业设计的起步框架；
- 🔧 STM32 + ESP8266 + MQTT 的接线与指令速查；
- 🖥️ Qt 桌面端做实时曲线的参考实现。

---

## ✨ 功能特性

<table>
<tr><td valign="top" width="50%">

**下位机（5 个节点）**
- 温湿度采集：DHT11，每轮上报 `temp,26.30,hum,56.20`
- 光照采集：光敏电阻 + ADC，上报 `light,862`
- 执行器控制：LED×3、风扇、门锁（继电器）
- 蜂鸣器：TIM17 互补 PWM，可发声而非"咔哒"响
- 板载 1.8" ST7735 屏：显示 SSID / ClientID / 设备类型
- 设备类型**自动识别**：读 ADC 分压值判断插的是哪块底板
- AT 指令状态机：非阻塞轮询 + 超时重试

</td><td valign="top" width="50%">

**上位机（Qt 5）**
- 连接管理：Host / Port / User / Password 可配置
- 订阅遥测，`QString::split` 解析后驱动进度条
- 双 Y 轴实时曲线：温度(0–50 ℃) + 湿度(0–100 %RH)
- 独立光照曲线：0–3000
- 阈值报警：超限写 ErrorLog → 自动下发 `BEEPON`
- 9 个控制按钮，双向切换 ON/OFF
- QSS 深色皮肤 + 自定义图表主题

</td></tr>
</table>

**仓库工程化**
- 📐 三张手绘 SVG 架构图 / 分层图 / 帧格式图
- 📜 完整的协议文档：主题、报文、命令表、CRC 参数、错误码
- 🛠️ Python 工具链：FS-21 帧编解码 / MQTT 节点模拟器 / 开发用迷你 Broker（纯标准库，零依赖）
- ✅ GitHub Actions：88 个单测 + 仓库结构校验 + Markdown 链接检查
- 🔤 GBK→UTF-8 无损转换脚本（只动编码，不动逻辑）

---

## 🏗 系统架构

![系统架构](docs/assets/architecture.svg)

三句话概括：

1. **节点**用 ESP8266 的 AT 指令做 MQTT 客户端，把传感器读数拼成一行字符串发到主题 `topic`；
2. **Broker** 负责转发，谁都不需要知道对方 IP；
3. **上位机**订阅 `topic` 画曲线，把控制命令发到 `TopicRecv`，`strstr` 匹配后操作 GPIO/PWM。

更细的分层、时序与设计取舍见 **[docs/architecture.md](docs/architecture.md)**。

---

## 📁 目录结构

```text
iot-mqtt-smart-home/
├── host/
│   └── qt-mqtt-dashboard/        # Qt 5.14.2 上位机
│       ├── 1110MqttProject.pro
│       ├── mainwindow.cpp/.h/.ui
│       ├── MyStyle.qss           # 深色皮肤
│       ├── QSS.qrc               # 皮肤与图标资源
│       └── images/
├── firmware/                     # 5 个 STM32G030 节点（同一 SDK，不同业务）
│   ├── temp-hum/                 # 温湿度（DHT11）
│   ├── light/                    # 光照（ADC + 光敏电阻）
│   ├── fan/                      # 风扇继电器
│   ├── beep/                     # 蜂鸣器（TIM17 PWM）
│   ├── lock/                     # 门锁继电器
│   └── <module>/
│       ├── Src/  Inc/            # 业务 + BSP + CubeMX 外设初始化
│       ├── STM32G030.ioc         # CubeMX 工程（Drivers/ 由此再生）
│       └── MDK-ARM/              # Keil 工程（uvprojx / 启动文件）
├── tools/                        # Python 工具链（无第三方依赖）
│   ├── fs21.py                   # FS-21 帧编解码 + CRC
│   ├── node_sim.py               # 节点模拟器（发遥测 / 收命令）
│   ├── mini_broker.py            # 开发用迷你 Broker（没有 EMQX 时联调）
│   ├── check_repo.py             # 仓库结构 + 链接校验
│   ├── encoding/gbk2utf8.ps1     # 源码编码转换
│   └── tests/                    # pytest 单测
├── docs/                         # 架构 / 协议 / 构建 / 硬件 / 路线图
│   └── assets/                   # SVG 架构图、界面截图
├── .github/                      # CI、Issue / PR 模板
├── LICENSE  NOTICE.md  SECURITY.md  CHANGELOG.md
└── CONTRIBUTING.md  CODE_OF_CONDUCT.md
```

> **为什么 `Drivers/` 不在仓库里？** 每个 CubeMX 工程的 HAL 驱动约 58 MB，五份就是 290 MB，
> 而且全是 ST 官方副本。仓库只保留业务代码，`Drivers/` 用 CubeMX 打开 `.ioc` 一键生成，
> 具体步骤见 **[docs/build.md](docs/build.md#32-三种恢复-drivers-的方式)**。

---

## 🚀 快速开始

### 0. 准备一个 MQTT Broker

这套系统原本就跑在 **EMQX 5.0.26** 上（默认 `1883` / Dashboard `18083`），任选一种方式起服务端：

```bash
# 方式 A：Docker（版本与验证环境一致）
docker run -d --name emqx -p 1883:1883 -p 18083:18083 emqx/emqx:5.0.26

# 方式 B：下载 EMQX 5.0.26 压缩包，解压后
bin/emqx start           # Windows: bin\emqx.cmd start
# 停止：bin/emqx stop

# 方式 C：什么都不装，用仓库自带的迷你 Broker（仅开发联调用）
python tools/mini_broker.py
```

EMQX 默认允许匿名接入；若开启认证，请在 `esp8266.h` 与上位机里填同一套用户名密码。
用 [MQTTX](https://mqttx.app/) 可以手工收发报文，验证主题是否通。

### 1. 跑上位机

```bash
# 需要 Qt 5.14.2 + QtMqtt + QtCharts 模块
cd host/qt-mqtt-dashboard
qmake 1110MqttProject.pro && make      # Linux/macOS
# Windows(MinGW): qmake.exe 1110MqttProject.pro -spec win32-g++ && mingw32-make.exe -j8
```

运行后：填 Broker 地址 → 点 Connect → 订阅主题 `topic` → 曲线开始动。

### 2. 烧固件

1. 用 Keil 打开 `firmware/temp-hum/MDK-ARM/STM32G030.uvprojx`；
2. 若提示缺少 `Drivers/`，用 CubeMX 打开同目录的 `STM32G030.ioc` → `GENERATE CODE`；
3. 修改 `firmware/temp-hum/Inc/esp8266.h` 里的 WiFi SSID / 密码 / Broker IP；
4. 编译下载，上电后屏幕会显示 SSID 与 ClientID。

详细步骤（含引脚表、时钟、供电注意事项）：**[docs/build.md](docs/build.md)** · **[docs/hardware.md](docs/hardware.md)**

### 3. 没有硬件？用模拟器验证

```bash
python tools/node_sim.py --host 127.0.0.1 --port 1883 --mode temp
# 终端会打印收到的控制命令，并周期性发布 temp,26.3,hum,56.2
```

---

## 📡 通信协议一句话版

| 方向 | Topic | QoS | 载荷示例 |
| --- | --- | --- | --- |
| 上行 | `topic` | 1 | `temp,26.30,hum,56.20` / `light,862` |
| 下行 | `TopicRecv` | 1 | `LED1ON` `FANOFF` `BEEPON` `LOCKOFF` … |

完整契约（字段含义、下标映射、12 条命令、FS-21 二进制帧、CRC 参数、错误码）
见 **[docs/protocol.md](docs/protocol.md)**。

---

## 🔌 硬件清单

| 模块 | 型号 | 关键点 |
| --- | --- | --- |
| MCU | STM32G030C8T6 (LQFP48) | 64 KB Flash / 8 KB RAM，跑 64 MHz |
| WiFi | ESP8266-01S | 需 AT 1.7.x+ 固件（支持 `AT+MQTTxxx`），独立 3.3 V LDO |
| 温湿度 | DHT11 | 单总线，PB8，4.7 kΩ 上拉 |
| 光照 | 光敏电阻 + 分压 | ADC1_IN5 (PA5) |
| 显示 | 1.8" ST7735 | PB3/4/5 SPI + PA15 片选 + PB6 背光 |
| 执行器 | 继电器 ×2、无源蜂鸣器 | PB7 / TIM17_CH1N |

引脚全表与复用说明：**[docs/hardware.md](docs/hardware.md)**

---

## ⚠️ 已知限制

这是一个**学习项目**，以下问题真实存在，已如实记录而不是藏起来：

- `MQTT_SendString()` 永远返回 `true`，不检查 AT 结果，断网无感知；
- 主循环用 `HAL_Delay` 串行阻塞，实际上报周期 ≈1.5 s（而非注释里的 500 ms）；
- 上位机按数组下标解析报文，缺字段时会越界；
- 曲线时间轴格式串是 `"hh::mm:ss"`（双冒号，外观问题，未改源码）；
- 源码内硬编码了 WiFi 账号与 Broker 密码，**仅限内网实验**，见 [SECURITY.md](SECURITY.md)。

改进计划见 **[docs/roadmap.md](docs/roadmap.md)**。

---

## 🤝 参与贡献

欢迎 Issue / PR。提交前请读 [CONTRIBUTING.md](CONTRIBUTING.md)，提交信息建议使用
`feat:` / `fix:` / `docs:` / `chore:` 前缀。

## 📄 许可证

- 业务代码：[MIT](LICENSE)
- `esp8266.c` / `bsp_esp8266.c` 等 ESP8266 AT 驱动衍生自 CSDN 博主「木有3」的文章（CC BY-SA 4.0），
  该部分以 **CC BY-SA 4.0** 提供，详见 [NOTICE.md](NOTICE.md)。

## 🙏 致谢

感谢 ST 的 HAL 库、安信可的 AT 固件、Qt 社区的示例，以及所有在 CSDN/博客上分享踩坑经验的作者。
