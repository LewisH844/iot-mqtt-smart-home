# 🖥 上位机 · Qt MQTT Dashboard

> Qt 5.14.2 桌面端：连 Broker、订阅遥测、画双 Y 轴曲线、按阈值报警、下发控制命令。

![界面截图](../../docs/assets/screenshot-dashboard.png)

## 环境

| 依赖 | 版本 | 说明 |
| --- | --- | --- |
| Qt | 5.14.2 | 需要 `core gui mqtt charts` 四个模块 |
| QtMqtt | 随 Qt 安装 | `libQt5Mqtt.a` / `Qt5Mqtt.dll`，若缺失需自行编译 |
| 编译器 | MinGW 7.3 64-bit 或 MSVC | 已验证 MinGW 7.3 64-bit |
| qmake | 随 Qt | `.pro` 工程，Qt Creator 可直接打开 |

## 编译

```bash
# Linux / macOS
qmake 1110MqttProject.pro -spec <linux-g++ | macx-clang> "CONFIG+=release"
make -j8

# Windows (MinGW)，务必用影子构建，别污染源码目录
mkdir build && cd build
D:/Qt/Qt5.14.2/5.14.2/mingw73_64/bin/qmake.exe ../1110MqttProject.pro -spec win32-g++ "CONFIG+=release"
D:/Qt/Qt5.14.2/Tools/mingw730_64/bin/mingw32-make.exe -j8
```

产物：`release/1110MqttProject.exe`（约 82 KB，未打包 windeployqt）。

> 构建时 uic 会警告 `The name 'layoutWidget' (QWidget) is already in use, defaulting to 'layoutWidget1'`。
> 这是 `.ui` 里两个容器重名，Qt 会自动改名，**不影响运行**；源码按"不改原工程"的原则保留。

## 运行

1. Host / Port / User / Password 填 Broker 信息（默认 `127.0.0.1:1883`、`admin` / `123456`）；
2. 点 **Connect** → 连接成功后输入框变灰；
3. 订阅框填 `topic` → 点 **Subscribe**；
4. 曲线与进度条开始更新，超阈值时 ErrorLog 出现带时间戳的报警，并自动下发 `BEEPON`。

没有硬件时用模拟器喂数据：

```bash
python ../../tools/node_sim.py --host 127.0.0.1 --mode all
```

## 代码结构

| 文件 | 行数 | 作用 |
| --- | --- | --- |
| `main.cpp` | 8 | `QApplication` + 显示主窗口 |
| `mainwindow.h` | 60 | 类声明、槽函数、`timerEvent` 覆写 |
| `mainwindow.cpp` | 408 | 全部交互逻辑：连接、订阅、解析、画图、报警 |
| `mainwindow.ui` | — | Qt Designer 布局（含 QMenuBar / QStatusBar） |
| `MyStyle.qss` | 14 KB | 深色皮肤，经 `QSS.qrc` 编译进 exe |

### 关键实现点

- **订阅与解析**：`updateMessage(const QMqttMessage&)` 把 payload 按 `,` 切成 `QStringList`，
  `list[0] == "temp"` → 更新温度进度条；`list[2] == "hum"` → 湿度；`list[0] == "light"` → 光照。
  下标是**硬编码**的，字段顺序一变就会错位（见下方已知问题）。
- **双 Y 轴**：温度 `0–50` 走左轴，湿度 `0–100` 走右轴，共用一个 `QDateTimeAxis`（`now-60s ~ now+240s`）。
- **两个定时器**：`startTimer(1000)` 只滚动时间轴；`startTimer(1500)` 才从进度条取值追加数据点。
  所以曲线是"采样 + 渲染"分离的，改采样率只动后者。
- **皮肤**：启动时读 `:/MyStyle.qss` 并 `qApp->setStyleSheet()`，图表背景 `setBackgroundVisible(false)`。

## 已知问题

| 现象 | 原因 | 影响 |
| --- | --- | --- |
| 时间轴显示 `13::05::09`（双冒号） | `setFormat("hh::mm:ss")` | 外观问题，**未改源码** |
| payload 少字段时程序可能崩溃 | 用 `list[2]`、`list[3]` 前没检查 `size()` | 收到畸形报文会越界 |
| 断线后 UI 仍显示"已连接" | 未处理 `QMqttClient::disconnected` 信号 | 需要手动重连 |
| 关掉 Broker 后曲线不再动但按钮仍可点 | 没有发送失败提示 | 指令静默丢弃 |

修复计划见 [../../docs/roadmap.md](../../docs/roadmap.md)。

## 与固件的对应关系

| 上位机动作 | 发出的报文 | 固件反应 |
| --- | --- | --- |
| 灯一ON / OFF | `LED1ON` / `LED1OFF` | PB0 拉低 / 拉高 |
| 灯二、灯三 | `LED2ON`、`LED3ON` … | PB1、PB2 |
| 风扇 ON / OFF | `FANON` / `FANOFF` | 风扇节点 PB7 继电器 |
| 蜂鸣器 ON / OFF | `BEEPON` / `BEEPOFF` | 蜂鸣器节点 TIM17 PWM 启停 |
| 门锁 ON / OFF | `LOCKON` / `LOCKOFF` | 门锁节点 PB7 继电器 |
| 温度/湿度超阈值 | 自动发 `BEEPON` | 蜂鸣器响（**不会**自动恢复，需手动 OFF） |

协议细节：[../../docs/protocol.md](../../docs/protocol.md)。
