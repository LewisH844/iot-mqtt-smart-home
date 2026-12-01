# 🌡 温湿度节点 · `temp-hum`

> 把 DHT11 的读数拼成一行字符串，经 ESP8266 发到 MQTT 主题 `topic`。

| 项目 | 值 |
| --- | --- |
| 主控 | STM32G030C8T6（64 MHz，HSE + PLL） |
| 传感器 | DHT11（单总线，PB8） |
| 上行主题 | `topic`，QoS 1 |
| 上行载荷 | `temp,26.30,hum,56.20` |
| 下行主题 | `TopicRecv`（本节点只做保活，不处理命令） |
| 上报周期 | 名义 500 ms，实际 ≈1.5 s（`MQTT_SendString` 内还有 1 s 延时） |
| 板载显示 | 1.8" ST7735：SSID / ClientID / 设备类型 |

## 数据流

```text
DHT11 (PB8 单总线)
   │  DHT11_Read_Data()
   ▼
main.c  while(1)
   │  temp = T_H + T_L / 100
   │  hum  = RH_H + RH_L / 100
   │  sprintf(buf, "temp\,%.2f\,hum\,%.2f", temp, hum)
   ▼
MQTT_SendString("topic", buf)  →  AT+MQTTPUB  →  ESP8266 (USART2)  →  Broker
```

`\,` 是 **ESP-AT 的转义**：逗号在 AT 指令里是参数分隔符，必须转义，否则会被切成多段参数。
上位机收到的是转义后的裸字符串 `temp,26.30,hum,56.20`，按 `,` 切分即可。

## 关键文件

| 文件 | 作用 |
| --- | --- |
| `Src/main.c` | 初始化顺序 + 主循环（读 DHT11、组包、发布） |
| `Src/app_system.c` | 设备类型识别、LCD 显示、ADC 电池电压、软定时 |
| `Src/dht11.c` | DHT11 时序驱动（`DHT11_Read_Data`） |
| `Src/esp8266.c` | AT 指令封装 + `initEsp8266()` / `ESP8266_STA_MQTTClient_Test()` |
| `Src/bsp_esp8266.c` | AT 状态机（`ESP_TASK`/`SEND_TASK`），处理串口 DMA 收包 |
| `Src/fs_protocol.c` | FS-21 二进制帧（预留，本节点走字符串上报） |
| `Src/fs_crc.c` | CRC-8 / CRC-16/MODBUS |
| `Inc/esp8266.h` | **WiFi / Broker / 主题配置都在这里** |
| `STM32G030.ioc` | CubeMX 工程，`Drivers/` 由此生成 |

## 编译

```text
1. Keil 打开 MDK-ARM/STM32G030.uvprojx
2. 缺 Drivers/ → CubeMX 打开 STM32G030.ioc → GENERATE CODE
3. 改 Inc/esp8266.h 的 SSID / PWD / Broker IP
4. Build (F7) → Download (F8)
```

## 上手前必改

```c
// Inc/esp8266.h
#define User_ESP8266_SSID       "jmy"            // ← 你的 WiFi
#define User_ESP8266_PWD        "jmy200465"
#define User_ESP8266_MQTTServer_IP "10.231.173.152"  // ← 你的 Broker
#define User_ESP8266_MQTTServer_PORT "1883"
```

不改也能编译，但上电后会卡在 `while (!ESP8266_JoinAP(...))` 里反复重连。

## 已知问题

- `DHT11_Read_Data()` 在传感器没接好时仍会返回缓冲区里的旧值，不会报错；
- `MQTT_SendString()` 无条件返回 `true`，Broker 掉线后不会重连；
- 温湿度整数位直接相加小数位（`T_H + T_L/100`），湿度分辨率实际只有 1 %RH。

反例与改进方向见 [../../docs/roadmap.md](../../docs/roadmap.md)。
