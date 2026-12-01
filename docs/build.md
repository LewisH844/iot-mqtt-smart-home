# 构建与烧写

本文覆盖三件事：**上位机怎么编译**、**固件怎么恢复**、**中文编码怎么处理**。

---

## 1. 工具链

| 目标 | 工具 | 版本（本仓库已验证） | 备注 |
| --- | --- | --- | --- |
| 上位机 | Qt | 5.14.2（MinGW 7.3.0 64-bit） | 需要额外安装 **QtMqtt** 模块（`libQt5Mqtt.a` + `qmqttclient.h`） |
| 上位机 | Qt Charts | 5.14.2 自带 | `.pro` 里 `QT += charts` |
| 上位机 | 编译器 | MinGW 7.3.0 64-bit（随 Qt 安装） | MSVC 也可，但未验证 |
| 固件 | Keil MDK-ARM | 5.2x（`MDK-ARM/STM32G030.uvprojx`） | 需要 STM32G0xx DFP 器件包 |
| 固件 | STM32CubeMX | 6.x | 用来重新生成 `Drivers/`（见第 3 节） |
| 固件 | STM32CubeG0 固件包 | 与 `.ioc` 记录的版本一致 | 由 CubeMX 自动下载 |
| 工具 | Python | 3.8+ | 仅 `tools/` 使用，标准库即可（无第三方依赖） |

---

## 2. 上位机（Qt）

### 2.1 Qt Creator

1. 打开 `host/qt-mqtt-dashboard/1110MqttProject.pro`；
2. Kit 选 **Desktop Qt 5.14.2 MinGW 64-bit**；
3. 直接 Build & Run。

> 如果 Kit 里没有 MQTT 模块，`qmake` 会报 `Unknown module(s) in QT: mqtt`。
> Qt 5.14 的 QtMqtt 需要单独编译安装（Qt 5.15+ 才随安装器提供），
> 编译方法见 Qt 官方 `qmqtt` 仓库；安装后确认
> `<Qt>/5.14.2/mingw73_64/lib/libQt5Mqtt.a` 与 `include/QtMqtt/` 存在。

### 2.2 命令行（已验证）

```powershell
# 建议影子构建，不要把中间产物丢进源码目录
New-Item -ItemType Directory -Force build-host | Out-Null
Set-Location build-host

$env:Path = "D:\Qt\Qt5.14.2\Tools\mingw730_64\bin;D:\Qt\Qt5.14.2\5.14.2\mingw73_64\bin;" + $env:Path
qmake.exe ..\host\qt-mqtt-dashboard\1110MqttProject.pro -spec win32-g++ "CONFIG+=release"
mingw32-make.exe -j8
```

本仓库提交前的验证结果：

```
生成 build-host/release/1110MqttProject.exe   82,432 字节
唯一告警：QWidget 重名 'layoutWidget' → 自动改用 'layoutWidget1'（uic 的已知提示，不影响运行）
```

### 2.3 运行

双击 exe，或在 Qt Creator 里 Run。启动后：

1. 在 Connect 面板填 Broker 的 IP / 端口 / 用户名 / 密码，点 `PushButton`（按钮文案是源码里的默认值，未改成 Connect）；
2. 在 Publish/Subscribe 面板把订阅主题填成 `topic`，点 `PushButton` 订阅；
3. 温度/湿度/光照三条进度条与两张曲线开始刷新。

> 上位机需要能直接访问 Broker。Demo 里 Broker 地址是 `10.231.173.152`，请换成你自己的。

---

## 3. 固件（Keil + CubeMX）

### 3.1 为什么仓库里没有 `Drivers/`

每个 CubeMX 工程的 `Drivers/`（CMSIS + STM32G0 HAL）约 **58 MB**，五个工程就是 290 MB，
而且完全是 ST 官方代码的副本。所以仓库只保留**业务源码 + 工程文件**，`Drivers/` 由 CubeMX 一键再生。

仓库内每个模块保留的内容：

```
firmware/<module>/
├── Src/                          # 22~23 个 .c，业务 + BSP + CubeMX 外设初始化
├── Inc/                          # 23~24 个 .h（含 33 KB 的 bsp_font_lcd.h 字库）
├── STM32G030.ioc                 # CubeMX 工程配置（引脚、时钟、外设都在这里）
├── .mxproject                    # CubeMX 内部缓存
└── MDK-ARM/
    ├── STM32G030.uvprojx         # Keil 工程（源文件列表、宏定义、优化选项）
    ├── STM32G030.uvoptx          # Keil 调试/烧写配置
    ├── startup_stm32g030xx.s     # 启动文件
    ├── EventRecorderStub.scvd
    ├── DebugConfig/*.dbgconf
    └── RTE/_STM32G030/RTE_Components.h
```

### 3.2 三种恢复 `Drivers/` 的方式

**方式 A：CubeMX 重新生成（推荐）**

1. 用 STM32CubeMX 打开 `firmware/<module>/STM32G030.ioc`；
2. 确认 `Project Manager → Project` 里的 Toolchain 为 `MDK-ARM`、版本与本地 Keil 匹配；
3. 点 `GENERATE CODE`。CubeMX 会补齐 `Drivers/`、`MDK-ARM/` 下的启动文件与工程文件。

> ⚠️ CubeMX 会**重写 `MDK-ARM/STM32G030.uvprojx`**。如果你改过 Keil 里的宏或包含路径，
> 重新生成后需要复查；业务代码在 `Src/`、`Inc/` 里，不会被覆盖（用户代码都在 `USER CODE` 段内）。

**方式 B：从任意一个同系列工程复制**

`Drivers/` 在五个工程里完全相同，从别的 G030 CubeMX 工程整目录拷贝即可。

**方式 C：只拷 HAL 最小集**

`Drivers/STM32G0xx_HAL_Driver/` + `Drivers/CMSIS/Device/ST/STM32G0xx/` + `Drivers/CMSIS/Include/`
就够编译；`Drivers/DSP/`、`Drivers/NN/` 在 CubeMX 里属于 AI 中间件，本项目没用到，可以不拷。

### 3.3 Keil 编译与烧写

1. 打开 `firmware/<module>/MDK-ARM/STM32G030.uvprojx`；
2. `Options for Target → Debug` 选择 ST-Link / J-Link，`Utilities → Settings` 勾选 `Reset and Run`；
3. `F7` 编译，`F8` 下载。

编译前请确认 `Options for Target → C/C++ → Include Paths` 仍包含 `../Inc`、`../Drivers/...` 等目录；
如果 `Drivers/` 是刚生成的，路径通常已经正确。

### 3.4 上电前必须改的配置

所有节点共用的配置集中在 `firmware/<module>/Inc/esp8266.h`：

```c
#define User_ESP8266_SSID            "jmy"               // ← 你的 WiFi 名称
#define User_ESP8266_PWD             "jmy200465"         // ← 你的 WiFi 密码
#define User_ESP8266_MQTTServer_IP   "10.231.173.152"    // ← Broker IP
#define User_ESP8266_MQTTServer_PORT "1883"
#define User_ESP8266_client_id       "JMYSTM32G035TEMPHUM"
#define User_ESP8266_username        "admin"
#define User_ESP8266_password        "123456"
#define User_ESP8266_MQTTServer_Topic "TopicRecv"
```

每个节点建议改成**不同的 `client_id`**（例如 `NODE-FAN-01`），否则同时上线会互相顶掉连接。

### 3.5 上位机 + 节点一起跑的最小流程

```text
1. 起一个 Broker（本项目在 EMQX 5.0.26 上验证），端口 1883
   没有 Broker 时可用仓库自带的 python tools/mini_broker.py
2. 改 esp8266.h 里的 WiFi / Broker IP → 编译 → 烧写节点
3. 节点上电：LCD 显示 SSID 与 client_id，串口1（115200）打印初始化日志
4. 上位机填同一个 Broker 地址 → Connect → 订阅 topic
5. 观察曲线刷新；点按钮验证 LED/风扇/蜂鸣器/门锁动作
```

**Broker 参考配置**（EMQX 5.0.26）：

| 项 | 值 |
| --- | --- |
| MQTT 端口 | `1883`（明文；生产请用 8883 + TLS） |
| Dashboard | `http://<host>:18083`，首次登录 `admin` / `public` |
| 匿名接入 | 5.0 默认允许；若开启认证，需与 `esp8266.h` 的账号一致 |
| 常用命令 | `bin/emqx start` / `bin/emqx stop` / `bin/emqx ctl status` |

用 Dashboard 的 **WebSocket 客户端**可以直接向 `topic` / `TopicRecv` 发报文，比装 MQTTX 更快。

---

## 中文编码

### 现状

原始工程的 `.c/.h` 文件是 **GBK(GB2312)** 编码（Keil + 中文 Windows 的默认组合）。
直接推到 GitHub 会出现两类问题：网页上中文注释乱码、GitHub 的 diff 把整行判成变更。

本仓库的处理方式：**仓库内的副本统一转成 UTF-8（无 BOM），换行符保持 CRLF，内容一个字节都不改逻辑**。

### 转换方式（可复现）

仓库自带脚本 [`tools/encoding/gbk2utf8.ps1`](../tools/encoding/gbk2utf8.ps1)：

```powershell
# 预演：只列出会被转换的文件，不写盘
pwsh tools/encoding/gbk2utf8.ps1 -Path ./firmware

# 实际转换 + 内容一致性校验
pwsh tools/encoding/gbk2utf8.ps1 -Path ./firmware -Apply -Verify
```

脚本规则：

| 情况 | 行为 |
| --- | --- |
| 纯 ASCII 文件 | 跳过（转换前后字节完全相同） |
| 已是合法 UTF-8（含带 BOM） | 跳过，不重写 |
| GBK/GB18030 | 解码 → 以 UTF-8（无 BOM）写回，保留原换行符 |
| `-Verify` | 转换后重新读取，校验"UTF-8 解码结果 == 源编码解码结果" |

本仓库的实际转换结果：**116 个文件由 GBK 转为 UTF-8，0 个失败**；
其余 155 个文件（纯 ASCII 或已是 UTF-8）未做任何写入。

### Keil 里看到乱码怎么办

Keil MDK 默认按 ANSI(GBK) 打开文件。仓库内文件已是 UTF-8，需要在 Keil 里设置一次：

```
Edit → Configuration → Editor → Encoding: UTF-8
```

设置后重新打开文件即可正常显示中文注释。

---

## 5. 常见问题

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `Unknown module(s) in QT: mqtt` | 没装 QtMqtt 模块 | 编译安装 QtMqtt，或换 Qt 5.15+ 安装器勾选 QtMqtt |
| Keil 报找不到 `stm32g0xx_hal.h` | `Drivers/` 缺失 | 按 3.2 节重新生成 |
| Keil 报找不到 `RTE_Components.h` | 只拷了 `Src/Inc` | 一并保留 `MDK-ARM/RTE/_STM32G030/RTE_Components.h`，或用 CubeMX 重生成 |
| 节点串口一直打印 `WiFi连接不上` | SSID/密码错，或路由器是 5 GHz | 8266 只支持 2.4 GHz；确认 `User_ESP8266_SSID` |
| 节点连上 WiFi 但 Broker 连不上 | IP/端口/账号错，或 Broker 未启动 | 用 MQTTX 从 PC 先验证一次 |
| 上位机曲线不动 | 没点 Connect，或订阅主题不是 `topic` | 检查标题栏下方的进度条是否在变 |
| 上位机收到报文但界面报错/崩溃 | payload 不含逗号，`list[1]` 越界 | 按 [protocol.md](protocol.md) 的格式发送 |
| 曲线时间轴出现 `hh::mm:ss` 怪异分隔 | 源码格式串是双冒号（已知外观问题） | 未改动源码，见 [architecture.md](architecture.md#7-已知限制如实记录) |
| `uic` 提示 `layoutWidget 已存在` | `.ui` 里两个控件同名 | 已知提示，不影响运行 |

---

## 6. 已验证环境

| 项目 | 结果 |
| --- | --- |
| 上位机编译 | ✅ Qt 5.14.2 + MinGW 7.3.0 64-bit，release 构建通过，产物 82,432 字节 |
| 上位机运行 | ✅ 界面正常加载 QSS 深色皮肤与两张图表（截图见 README） |
| 固件编译 | ⚠️ 需要 `Drivers/` + Keil 授权，未在 CI 中验证；源码结构由 CI 做静态检查 |
| 工具脚本 | ✅ `pytest tools/tests` 全部通过（GitHub Actions 每次 push 自动跑） |
