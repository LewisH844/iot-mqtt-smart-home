# 系统架构

> 这份文档描述**仓库里真实存在的代码**是怎么组织、怎么跑的，而不是一张理想化的设计图。
> 所有路径都可以在仓库里直接打开；文中提到的"现状缺陷"也是真实存在的，没有美化。

---

## 1. 一张图看懂

![系统架构](assets/architecture.svg)

整个系统只有三种角色，中间靠一个标准 MQTT Broker 解耦：**谁都不用知道对方的存在**，只要主题和报文格式对上。

| 角色 | 代码位置 | 职责 |
| --- | --- | --- |
| 上位机（人机界面） | [`host/qt-mqtt-dashboard/`](../host/qt-mqtt-dashboard/) | 连接 Broker、订阅遥测、画实时曲线、阈值判断与报警、下发控制指令 |
| 消息代理 | 第三方组件（参考环境：**EMQX 5.0.26**，Mosquitto 亦可） | 主题路由、QoS 1 投递、会话保持。**本仓库不含 Broker** |
| 下位机 ×5 | [`firmware/`](../firmware/) | STM32G030C8T6 采集/执行；ESP8266 跑 AT 固件充当 MQTT 客户端 |

---

## 2. 数据通路

### 2.1 上行：遥测数据

```
传感器 ──▶ STM32 (sprintf 拼字符串) ──AT+MQTTPUB──▶ ESP8266 ──TCP──▶ Broker ──▶ 上位机订阅回调
```

温湿度节点的主循环（[`firmware/temp-hum/Src/main.c`](../firmware/temp-hum/Src/main.c)）：

```c
DHT11_Read_Data();
temp = ucharT_data_H + (float)ucharT_data_L / 100;
hum  = ucharRH_data_H + (float)ucharRH_data_L / 100;
sprintf(buf, "temp\\,%.2f\\,hum\\,%.2f", temp, hum);
MQTT_SendString("topic", buf);      // 内部 HAL_Delay(1000)
HAL_Delay(500);
```

光照节点（[`firmware/light/Src/main.c`](../firmware/light/Src/main.c)）：

```c
lightvalue = AdSensor();
lightvalue = 3300 - lightvalue;      // 光敏电阻分压，反向换算
sprintf(buf, "light\\,%d", lightvalue);
MQTT_SendString("topic", buf);
HAL_Delay(500);
```

> **关于 `\,`**：AT 固件把双引号内的逗号当分隔符，所以发送前必须用 `\,` 转义。
> 空口（Broker 侧看到的）报文就是普通逗号：`temp,26.30,hum,56.20`。
> 上位机因此可以直接 `QString::split(",")`，不需要处理转义。

### 2.2 下行：控制指令

```
上位机按钮 ──publish "TopicRecv"──▶ Broker ──▶ ESP8266 (AT+MQTTSUB 已订阅) ──UART2──▶ STM32 主循环 strstr()
```

节点把 ESP8266 吐出来的 payload 当作**纯字符串**，用 `strstr` 做子串匹配，然后直接操作 GPIO 或 PWM
（[`firmware/fan/Src/main.c`](../firmware/fan/Src/main.c)）：

```c
if (Usart2type.UsartRecFlag) {
    if      (strstr(Usart2type.UsartRecBuffer, "LED1ON"))  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_RESET);
    else if (strstr(Usart2type.UsartRecBuffer, "LED1OFF")) HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_SET);
    /* ... LED2 / LED3 ... */
    else if (strstr(Usart2type.UsartRecBuffer, "FANON"))   HAL_GPIO_WritePin(GPIOB, GPIO_PIN_7, GPIO_PIN_RESET);
    else if (strstr(Usart2type.UsartRecBuffer, "FANOFF"))  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_7, GPIO_PIN_SET);

    Usart2type.UsartRecLen = 0;
    memset(Usart2type.UsartRecBuffer, 0, sizeof(Usart2type.UsartRecBuffer));
}
HAL_Delay(100);
```

蜂鸣器节点用 TIM17 的互补通道输出 PWM，而不是 GPIO 电平：

```c
else if (strstr(Usart2type.UsartRecBuffer, "BEEPON"))  HAL_TIMEx_PWMN_Start(&htim17, TIM_CHANNEL_1);
else if (strstr(Usart2type.UsartRecBuffer, "BEEPOFF")) HAL_TIMEx_PWMN_Stop (&htim17, TIM_CHANNEL_1);
```

### 2.3 端到端时序

```mermaid
sequenceDiagram
    autonumber
    participant PC as 上位机 (Qt 5)
    participant B  as MQTT Broker
    participant N  as STM32 + ESP8266

    PC->>B: CONNECT (admin / ******, port 1883)
    B-->>PC: CONNACK
    PC->>B: SUBSCRIBE "topic" QoS 1

    Note over N: 上电初始化<br/>AT+RESTORE → AT+CWMODE=1 → AT+CWJAP<br/>→ AT+MQTTUSERCFG → AT+MQTTCONN<br/>→ AT+MQTTSUB "TopicRecv"
    N->>B: AT+MQTTPUB "topic" "temp,26.30,hum,56.20" (QoS 1)
    B-->>PC: PUBLISH
    PC->>PC: updateMessage(): split(",") → 进度条 + 曲线 + 阈值比较

    alt 温度 ≥ 阈值
        PC->>B: PUBLISH "TopicRecv" "BEEPON"
        B-->>N: PUBLISH "TopicRecv"
        N->>N: strstr("BEEPON") → HAL_TIMEx_PWMN_Start(&htim17, TIM_CHANNEL_1)
        PC->>PC: ErrorLog 追加一条带时间戳的报警
    else 温度 < 阈值
        PC->>B: PUBLISH "TopicRecv" "BEEPOFF"
        B-->>N: 关闭 PWM，按钮文案复位为"蜂鸣器ON"
    end

    Note over N: 每轮数据上报约 1.5 s<br/>(采样 500 ms + AT 发送阻塞 1000 ms)
```

---

## 3. 固件分层

![固件分层](assets/firmware-layers.svg)

| 层 | 代表文件 | 职责 | 是否可复用 |
| --- | --- | --- | --- |
| 应用层 | `Src/main.c`、`Src/app_system.c`、`Src/key.c` | 初始化序列、主循环、设备类型自动识别、LCD 刷新 | 五个工程各自有一份，只有主循环不同 |
| 协议层 | `Src/esp8266.c`、`Src/bsp_esp8266.c`、`Src/fs_protocol.c`、`Src/fs_crc.c` | AT 状态机、MQTT 会话、FS-21 组包/解包、CRC-8 / CRC-16 | 五个工程**完全一致** |
| BSP 层 | `bsp_lcd.c`(+`bsp_font_lcd.h`)、`dht11.c`、`bsp_P9813.c`、`bsp_beep.c`、`bsp_ultrasonic.c`、`bsp_delay.c`、`bsp_softwareTimer.c` | 屏幕、传感器、灯珠等板级驱动 | 一致 |
| HAL 层 | `Src/adc.c`、`tim.c`、`usart.c`、`gpio.c`、`dma.c`、`stm32g0xx_hal_msp.c` | CubeMX 生成的外设初始化 | 一致，但 `gpio.c` 在控制类节点多了 PB7 输出 |
| 驱动包 | `Drivers/`（**未入库**） | STM32G0 HAL + CMSIS | 由 `.ioc` 重新生成，见 [build.md](build.md) |

**复用方式**：这五个工程是同一套固件的五个"变体"，不是五个独立项目。如果以后要做公共库，
协议层 + BSP 层（约 17 个文件）可以直接抽成 `libmqtt_node`，只保留各自的 `main.c`。
当前选择"每个工程一份完整副本"，是因为 Keil 的工程文件与目录结构强绑定，复制比维护 include 路径更省事。

---

## 4. ESP8266 AT 会话

MQTT 会话的建立完全依赖 AT 指令，`Src/esp8266.c` 里按顺序发送：

| 步骤 | AT 指令 | 作用 |
| --- | --- | --- |
| 1 | `AT+RESTORE` | 恢复出厂，清掉上一次的 WiFi/MQTT 残留配置 |
| 2 | `AT+CWMODE=1` | 设为 STA 模式 |
| 3 | `AT+CWJAP="ssid","pwd"` | 连热点，失败会 `while` 重试（阻塞） |
| 4 | `AT+MQTTUSERCFG=0,1,"<client_id>","<user>","<pass>",0,0,""` | 配置 MQTT 客户端身份 |
| 5 | `AT+MQTTCONN=0,"<ip>",1883,1` | 连接 Broker |
| 6 | `AT+MQTTSUB=0,"TopicRecv",1` | 订阅控制主题（QoS 1） |
| 7 | `AT+MQTTPUB=0,"topic","<payload>",1,0` | 每次上报发一条（QoS 1，不 retain） |

AT 指令的收发由 `Src/bsp_esp8266.c` 的状态机驱动：

```
ESP_IDIE ──有指令──▶ ESP_SEND ──▶ ESP_WAIT ──收到期望应答──▶ ESP_ACCESS ──▶ ESP_IDIE
                                      └──超时 RtyNum 次──▶ 重发 / 放弃
```

串口层用 `HAL_UART_Receive_DMA` + `UART_IT_IDLE` 空闲中断收不定长数据，把 ESP8266 的返回整包丢进
`Usart2type.UsartRecBuffer`，所以主循环里能直接 `strstr`。

---

## 5. 上位机内部结构

| 组件 | 实现 | 说明 |
| --- | --- | --- |
| MQTT 客户端 | `QMqttClient`（QtMqtt 模块） | 无线程，靠 Qt 事件循环异步收发 |
| 连接管理 | `on_pushButton_Connect_clicked()` | 同一按钮切换 connect / disconnect，连接时禁用四个输入框 |
| 遥测解析 | `updateMessage(const QMqttMessage &)` | `split(",")` 后按 `list[0]` 分派：`temp` / `light` |
| 曲线 | `QtCharts`：`QChartView + QLineSeries + QValueAxis + QDateTimeAxis` | 温湿度双 Y 轴（左 0–50 ℃，右 0–100 %RH），光照 0–3000 lx |
| 时间轴滚动 | `timerEvent()` + `startTimer(1000)` | 每 1 s 把可视区间重设为 `[now-60s, now+240s]` |
| 打点 | `startTimer(1500)` | 每 1.5 s 把当前进度条的值 append 到对应曲线上 |
| 皮肤 | `MyStyle.qss` → 编译进 `QSS.qrc` | `qApp->setStyleSheet()` 全局生效，深色 + 青色描边 |
| 报警 | 阈值 `QSpinBox` 与遥测值比较 | 超限写 `lWidget_ErrorLog`，温度超限还会自动 `BEEPON` |

> **为什么是两个定时器而不是收到数据就打点？**
> 因为节点上报频率（≈1.5 s/条）与 UI 刷新频率（1.5 s/点）本来就不稳定对齐，
> 固定节拍打点可以避免曲线被"突发报文"拉成锯齿；代价是画面最多滞后一个点。
> 这是一个"视觉优先"的取舍，写在这里免得后来人以为是 bug。

---

## 6. 关键设计决策与代价

| 决策 | 理由 | 代价 |
| --- | --- | --- |
| 用 ESP8266 的 **AT 固件**做 MQTT，而不是在 MCU 上跑 LwIP/MQTT 协议栈 | 无需移植 TCP/IP 栈，AT 固件自带 MQTT 客户端；G030 只有 8 KB RAM，跑不动 | 只能同步阻塞式调用，`MQTT_SendString()` 每次要 `HAL_Delay(1000)` 等 OK |
| 报文用**人类可读的 CSV 字符串**（`temp,26.30,hum,56.20`） | 串口助手、MQTTX 里肉眼可读，调试成本接近 0 | 没有任何校验，逗号本身不能出现在数据里；上位机靠下标解析，格式一变就崩 |
| 另备一套 **FS-21 二进制帧**（21 字节 + CRC-8） | 给多设备、多字段场景留扩展位（设备地址、电量、类型） | 目前只在 `app_system.c` 的采集通路里用到，前端还看不懂，属于"预留能力" |
| 控制指令一律用**固定 ASCII 大写命令**（`LED1ON`） | 与 `strstr` 匹配天然契合，也方便用 MQTTX 手工验证 | 命令表硬编码在 `main.c` 里，新增设备要改代码重新烧写 |
| 单 Broker、QoS 1、不 retain | 教学场景追求"发出去就一定到" | 断线期间的消息不会补发；节点重连后没有离线命令 |
| 一套源码五个副本 | 与 Keil 工程目录强绑定，复制最省事 | 修改协议层要同步改五处（本仓库按现状保留，见 [roadmap](roadmap.md)） |

---

## 7. 已知限制（如实记录）

1. **`MQTT_SendString()` 永远返回 `true`**：不检查 `cmdAT()` 的结果，断网时上层完全无感知。
2. **主循环全阻塞**：没有 RTOS，`HAL_Delay` 串起采样与发送，实际上报周期约 1.5 s 而不是注释里的 500 ms。
3. **上位机下标越界风险**：`updateMessage()` 直接访问 `list[1]`、`list[2]`、`list[3]`；若对端发来不含逗号的 payload，行为未定义。
   另外 `list[2] == "hum"` 的判断被嵌在 `list[0] == "temp"` 分支内部，属于"能跑但结构可疑"的写法。
4. **时间轴格式串是 `"hh::mm:ss"`**（双冒号），曲线底部会看到异常分隔符——外观问题，源码未改动。
5. **没有重连与退避**：`ESP8266_STA_MQTTClient_Test()` 里 `while(!ESP8266_JoinAP(...))` 会死等，Broker 掉线后节点不会自愈。
6. **无 TLS**：明文 1883 + 源码内硬编码账号密码，仅可用于内网实验（见 [../SECURITY.md](../SECURITY.md)）。
7. **无时间同步**：报警时间戳来自上位机 PC 本地时间，节点本身没有 RTC。
8. **`Drivers/` 未入库**：HAL 与 CMSIS 需用 CubeMX 重新生成，否则 Keil 打不开链接（见 [build.md](build.md)）。

---

## 8. 原始工程 → 仓库目录 映射

| 原始目录 | 仓库路径 | 角色 |
| --- | --- | --- |
| `1110MqttProject/` | `host/qt-mqtt-dashboard/` | 上位机（Qt 5.14.2 / MinGW 7.3 64-bit） |
| `TmepHumProject/` | `firmware/temp-hum/` | 温湿度采集节点（DHT11） |
| `CtlFanproject/` | `firmware/fan/` | 风扇控制节点（PB7） |
| `CtlBeepproject/` | `firmware/beep/` | 蜂鸣器节点（TIM17 PWM） |
| `CtlLOCKproject/` | `firmware/lock/` | 门锁控制节点（PB7） |
| `LightProject/` | `firmware/light/` | 光照采集节点（ADC） |

目录名被重命名成小写短横线风格，**文件内容与文件名未做任何改动**（仅编码由 GBK 转为 UTF-8，见 [build.md](build.md#中文编码)）。
