# 通信协议

系统里同时存在两套报文格式，各管一段：

| 层 | 格式 | 谁在用 | 说明 |
| --- | --- | --- | --- |
| MQTT 载荷（当前主用） | 逗号分隔的 ASCII 字符串 | 上位机 ⇄ 全部节点 | 人眼可读，串口助手/MQTTX 可直接构造 |
| FS-21 二进制帧（预留） | 21 字节定长帧 + CRC-8 | `Src/fs_protocol.c`（固件内部） | 带设备地址、电量、类型，便于多设备扩展 |

---

## 1. MQTT 连接参数

| 参数 | 默认值 | 定义位置 |
| --- | --- | --- |
| Broker 地址 | `10.231.173.152` | `firmware/*/Inc/esp8266.h` → `User_ESP8266_MQTTServer_IP` |
| Broker 端口 | `1883` | 同上 → `User_ESP8266_MQTTServer_PORT` |
| 用户名 / 密码 | `admin` / `123456` | `User_ESP8266_username` / `User_ESP8266_password` |
| Client ID | `JMYSTM32G035TEMPHUM`（各节点可自行区分） | `User_ESP8266_client_id` |
| WiFi SSID / 密码 | `jmy` / `jmy200465` | `User_ESP8266_SSID` / `User_ESP8266_PWD` |
| 上位机默认 | `127.0.0.1:1883`，`admin` / `123456` | `host/qt-mqtt-dashboard/mainwindow.cpp` |

> ⚠️ 以上都是**源码里硬编码的实验值**，公开仓库保留原值以便对照，实际部署前必须自行修改，见 [../SECURITY.md](../SECURITY.md)。

---

## 2. 主题（Topic）

| 方向 | Topic | QoS | Retain | 发布者 | 订阅者 |
| --- | --- | --- | --- | --- | --- |
| 上行遥测 | `topic` | 1 | false | 温湿度节点、光照节点 | 上位机 |
| 下行控制 | `TopicRecv` | 1 | false | 上位机 | 全部节点 |

- 主题名在固件里是**字符串字面量**，直接写在主循环（`MQTT_SendString("topic", buf)`）和
  `ESP8266_STA_MQTTClient_Test()`（`ESP8266_MQTTSUB(User_ESP8266_MQTTServer_Topic)`）里。
  想改主题请同时改这两处，或统一改 `esp8266.h` 里的宏。
- 上位机发布的主题固定为 `TopicRecv`，订阅主题由界面输入框决定（Demo 里填 `topic`）。
- 不支持通配符订阅、不支持保留消息、不支持遗嘱消息（LWT）——受 ESP8266 AT 固件能力限制。

---

## 3. 上行载荷格式

### 3.1 温湿度节点

```
temp,<温度℃>,hum,<湿度%RH>
```

示例（Broker 侧看到的内容）：

```
temp,26.30,hum,56.20
```

- 温度、湿度各保留两位小数，由 `sprintf("temp\\,%.2f\\,hum\\,%.2f", ...)` 生成；
- 源码中的 `\,` 是**AT 指令的逗号转义**，空口报文里就是普通逗号；
- 湿度值被编码成 `整数部分 + 小数部分/100`（`ucharRH_data_H + ucharRH_data_L/100.0`），
  因为 DHT11 的 `_L` 字节表示小数位。

### 3.2 光照节点

```
light,<换算后的光照值>
```

示例：

```
light,862
```

- `AdSensor()` 读 ADC 得到 mV，节点再做 `3300 - mV` 的**反向换算**（光敏电阻与分压方向相反）；
- 数值范围约 0 ~ 3300，单位在界面上被标注为 lx，但实际是**未经标定的 ADC 相对值**，
  不要当作标准照度计读数使用。

### 3.3 上位机的解析规则

`MainWindow::updateMessage()` 收到 payload 后：

```cpp
QStringList list = s.split(",");
if (list[0] == "temp") {
    ui->progressBar_temp->setValue(list[1].toDouble());      // 温度
    if (list[1].toDouble() >= ui->spinBox_TMPYZ->value()) {
        /* 超限：publish "BEEPON"，写 ErrorLog */
    } else {
        /* 正常：publish "BEEPOFF" */
    }
    if (list[2] == "hum") {                                   // 注意：嵌在 temp 分支里
        ui->progressBar_hum->setValue(list[3].toDouble());     // 湿度
        /* 湿度超限只写 ErrorLog，不联动硬件 */
    }
}
if (list[0] == "light")
    ui->progressBar_light->setValue(list[1].toDouble());
```

| `list` 下标 | `temp` 报文含义 | `light` 报文含义 |
| --- | --- | --- |
| 0 | `"temp"` | `"light"` |
| 1 | 温度值 | 光照值 |
| 2 | `"hum"` | — |
| 3 | 湿度值 | — |

**因此扩展新报文时必须遵守**：要么保持"首字段是类型、后续按下标取值"的结构，
要么同步修改 `updateMessage()`（它没有做长度校验，`list[1]` 在空 payload 上会越界）。

---

## 4. 下行命令表

所有命令都是大写 ASCII 纯文本，节点用 `strstr` 做**子串包含**匹配。

| 命令 | 目标节点 | 动作 | 实现 |
| --- | --- | --- | --- |
| `LED1ON` / `LED1OFF` | 全部 | 板载 LED1（PB0）开/关 | `HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, RESET/SET)` |
| `LED2ON` / `LED2OFF` | 全部 | LED2（PB1） | `GPIO_PIN_1` |
| `LED3ON` / `LED3OFF` | 全部 | LED3（PB2） | `GPIO_PIN_2` |
| `FANON` / `FANOFF` | `fan` | 风扇继电器（PB7） | `GPIO_PIN_7` |
| `LOCKON` / `LOCKOFF` | `lock` | 门锁继电器（PB7） | `GPIO_PIN_7`（注释里仍写着 FAN） |
| `BEEPON` / `BEEPOFF` | `beep` | 蜂鸣器 PWM（TIM17_CH1N） | `HAL_TIMEx_PWMN_Start/Stop(&htim17, TIM_CHANNEL_1)` |

命令与主题的关系：

```
上位机按钮 ──▶ publish(topic="TopicRecv", payload="FANON", qos=0/1) ──▶ 所有节点都收到
                                                                    └─▶ 只有 fan 节点匹配 FANON，其余忽略
```

也就是说：**所有节点订阅同一个主题，靠命令字符串自行过滤**。这是最省事的方案，
代价是每条命令都会广播给所有节点（小规模网络无所谓，几十个节点以上就应改成每设备独立主题）。

### 上位机会自动发送的命令

| 触发条件 | 命令 | 说明 |
| --- | --- | --- |
| 温度 ≥ `spinBox_TMPYZ`（温度阈值） | `BEEPON` | 同时把按钮文案改成"蜂鸣器OFF" |
| 温度 < 阈值 | `BEEPOFF` | 按钮文案复位"蜂鸣器ON" |
| 用户点击左列 9 个按钮 | 对应的 12 条命令之一 | 按钮文案在 ON/OFF 之间翻转 |

> 湿度超限**不会**触发蜂鸣器，只写 ErrorLog——这是当前的业务规则，不是遗漏。

---

## 5. FS-21 二进制帧（预留通道）

![FS-21 帧格式](assets/protocol-frame.svg)

### 5.1 字段表

| 偏移 | 字段 | 长度 | 取值 | 说明 |
| --- | --- | --- | --- | --- |
| 0 | `HEAD` | 1 | `0x21` | 固定帧头，`'!'` |
| 1 | `DATA_LEN` | 1 | N | 有效数据长度 |
| 2 | `DATA_OFFSET` | 1 | `9` | 数据域起始偏移（`FSP_DATA_OFFSET_BYTES`） |
| 3 | `DATA_TYPE` | 1 | `0x00` / `0x01` | `0x00` 上报，`0x01` 控制 |
| 4 | `NETWORK_TYPE` | 1 | `'W'` = `0x57` | WiFi 网络 |
| 5 | `SENSOR_ID_H` | 1 | — | 设备地址高字节（大端） |
| 6 | `SENSOR_ID_L` | 1 | — | 设备地址低字节 |
| 7 | `SENSOR_TYPE` | 1 | 见下表 | 设备/传感器类型 |
| 8 | `BATTERY_PERCENT` | 1 | 0–100 | 电量百分比 |
| 9 … 9+N-1 | `VALID_DATA` | N | — | 有效数据，见 5.3 |
| 9+N | `CRC` | 1 | — | CRC-8，覆盖前 9+N 字节 |

帧总长 = `9 + N + 1`。当 N = 11 时正好 21 字节，这就是"21 协议"名字的由来。

### 5.2 设备类型与地址

| 设备 | `SENSOR_TYPE` | 默认地址 | 设备 | `SENSOR_TYPE` | 默认地址 |
| --- | --- | --- | --- | --- | --- |
| 风扇 | `0x66` (`'f'`) | `0x402C` | 彩灯 | `0x6C` (`'l'`) | `0x402D` |
| 光照 | `0x4C` (`'L'`) | `0x002A` | 继电器 | `0x72` (`'r'`) | `0x402E` |
| 温湿度 | `0x54` (`'T'`) | `0x002B` | 蜂鸣器 | `0x62` (`'b'`) | `0x402F` |
| 气体 | `0x47` (`'G'`) | `0x002D` | 红外 | `0x49` (`'I'`) | `0x0032` |
| 人体/光电 | `0x50` (`'P'`) | `0x002F` | 超声波 | `0x55` (`'U'`) | `0x0033` |
| 火焰 | `0x26` (`'&'`) | `0x002E` | 触摸 | `0x34` (`'4'`) | `0x0034` |

固件启动时由 `BSP_Init()` 读 ADC 分压值，落在哪个窗口就判定为哪块底板
（`ADCCOMP(val, DEVICE_ADC_x ± ADC_ERRORS)`），所以同一份固件可以烧到不同底板上。

### 5.3 校验

| 校验 | 算法 | 参数 | 用途 |
| --- | --- | --- | --- |
| `crc8()` | CRC-8/ATM（x⁸+x²+x+1） | poly `0x07`，init `0x00`，refin/refout=false，xorout `0x00` | FS-21 帧尾 |
| `usMBCRC16()` | CRC-16/MODBUS | poly `0xA001`（查表），init `0xFFFF` | 串口/其他协议备用 |

### 5.4 示例帧

温湿度上报，数据域为 ASCII `T26.3H56.20`（N = 11）：

```
21 0B 09 00 57 00 2B 54 63 | 54 32 36 2E 33 48 35 36 2E 32 30 | 8E
└──────── 9 字节帧头 ───────┘ └──────── 11 字节数据域 ─────────┘ └ CRC
```

- `0x0B` = 11（数据长度）
- `0x002B` = 温湿度设备地址
- `0x54` = `'T'`（温湿度类型）
- `0x63` = 99（电量 99 %）
- `0x8E` = CRC-8(前 20 字节)

这个例子可以直接用仓库里的工具复现：

```bash
python tools/fs21.py encode --addr 0x002B --type 0x54 --battery 99 --payload "T26.3H56.20"
# 21 0B 09 00 57 00 2B 54 63 54 32 36 2E 33 48 35 36 2E 32 30 8E

python tools/fs21.py decode "21 0B 09 00 57 00 2B 54 63 54 32 36 2E 33 48 35 36 2E 32 30 8E"
# head=0x21 type=upload net=W addr=0x002B sensor=0x54 battery=99%
# payload(11) = "T26.3H56.20"
# crc=0x8E OK
```

### 5.5 解包返回值

`analysis_Packet()` 用负数表示失败原因，便于上层分支处理：

| 返回值 | 含义 |
| --- | --- |
| `0` | 校验通过（可能是控制指令并已执行） |
| `-1` | 空指针 |
| `-2` | 帧头错误 |
| `-3` | 网络类型不是 `'W'` |
| `-4` | 设备地址高字节与本机不符 |
| `-5` | 设备地址低字节与本机不符 |
| `-6` | 设备类型与本机不符 |
| `-7` | CRC-8 校验失败 |

---

## 6. 扩展新设备时的约定

1. **文本通道**：新增上报类型时，首字段用一个新的短标识（如 `gas`），并同步扩展
   `updateMessage()` 的分支；不要打乱既有字段顺序，否则旧版上位机会解析错位。
2. **二进制通道**：在 `Inc/fs_protocol.h` 里新增 `DEVICE_TYPE_xxx` 与地址宏，
   在两个 `switch`（组包侧、解包侧）里补齐分支；CRC 与帧结构不要改。
3. **命令通道**：命令名保持"大写 + 动作 + ON/OFF"风格，且**不要互相包含**
   （`FANON` 不能是另一个命令的子串，否则 `strstr` 会误匹配）。
4. **新节点接入**：建议给每个节点分配独立 `client_id`，并考虑把控制主题拆成
   `cmd/<device>`，避免全量广播。
