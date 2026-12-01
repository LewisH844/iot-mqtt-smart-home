# 更新日志

本项目的所有重要变更都会记录在此文件。

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

---

## [Unreleased]

### 计划中

- 节点断线重连（检查 `AT+MQTTCONN` 返回值 + 指数退避）
- 主循环去阻塞化（`HAL_GetTick()` 调度的软定时）
- 上位机对 payload 做字段数与类型校验
- 按设备拆分控制主题（`cmd/fan`、`cmd/lock`）

详见 [docs/roadmap.md](docs/roadmap.md)。

---

## [0.1.0] - 2026-12-01

首个公开版本：把原本分散在本地的上位机与五个下位机工程整理成一个可读、可构建、
可持续维护的开源仓库。

### 新增 · 固件

- 五个 STM32G030C8T6 节点工程：`temp-hum`（DHT11）、`light`（光敏电阻 + ADC）、
  `fan`、`beep`（TIM17 PWM）、`lock`（继电器）
- ESP8266 AT 固件接入 MQTT：`AT+MQTTUSERCFG` / `AT+MQTTCONN` / `AT+MQTTSUB` / `AT+MQTTPUB`
- AT 指令状态机（`bsp_esp8266.c`）+ 串口 DMA + IDLE 空闲中断收不定长数据
- 设备类型自动识别：读取 ADC 分压窗口判断底板型号
- FS-21 二进制帧组包/解包（`fs_protocol.c`）与 CRC-8 / CRC-16 实现（`fs_crc.c`）
- 板载 ST7735 屏幕：显示 SSID、ClientID、运行数据（含 33 KB GBK16 字库）

### 新增 · 上位机

- Qt 5.14.2 桌面端：`QMqttClient` 连接管理、订阅遥测、发布控制命令
- QtCharts 双 Y 轴温湿度曲线 + 独立光照曲线，时间轴自动滚动
- 阈值判断与报警日志（温度超限自动下发 `BEEPON`）
- 9 个控制按钮（LED×3 / 风扇 / 蜂鸣器 / 门锁）与深色 QSS 皮肤

### 新增 · 工程化

- 三张手绘 SVG 图表：系统架构、固件分层、FS-21 帧格式
- 文档：架构、协议、构建与烧写、硬件、路线图
- Python 工具链（零第三方依赖）：`fs21.py` 帧编解码、`node_sim.py` MQTT 节点模拟器
- `tools/encoding/gbk2utf8.ps1`：源码 GBK → UTF-8 无损转换（116 个文件，0 失败）
- `tools/check_repo.py`：仓库结构 + Markdown 相对链接校验
- 56 个 pytest 单元测试
- GitHub Actions CI：Python 3.9/3.11 测试 + 仓库结构检查
- 模板：Issue（Bug / 功能请求）、Pull Request

### 变更

- 源码编码由 GBK(GB2312) 统一转为 UTF-8（无 BOM），**换行符与内容未改动**
- 目录重命名：`TmepHumProject` → `firmware/temp-hum`、`CtlFanproject` → `firmware/fan`、
  `CtlBeepproject` → `firmware/beep`、`CtlLOCKproject` → `firmware/lock`、
  `LightProject` → `firmware/light`、`1110MqttProject` → `host/qt-mqtt-dashboard`

### 已知问题

- `MQTT_SendString()` 永远返回 `true`，不检查 AT 指令结果
- 主循环阻塞，实际上报周期约 1.5 s
- 上位机按数组下标解析 payload，缺少字段时存在越界风险
- 曲线时间轴格式串为 `"hh::mm:ss"`（双冒号）——外观问题，按"不改源码"原则保留
- 源码内硬编码 WiFi 与 Broker 凭据，仅限内网实验（见 [SECURITY.md](SECURITY.md)）

### 移除

- 未纳入版本控制：`Drivers/`（ST HAL + CMSIS，约 58 MB/工程）、`MDK-ARM/` 编译产物、
  `*.pro.user`、Qt 构建目录

---

## 版本说明

- `0.x` 阶段：协议与目录结构仍可能调整，接口不承诺向后兼容。
- 每次发布请在 GitHub Releases 中同时打 tag（`v0.1.0`），与本文件对应。
