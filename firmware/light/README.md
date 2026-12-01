# 💡 光照节点 · `light`

> 光敏电阻分压 → ADC1_IN5 → 换算成相对光强，经 ESP8266 发到 `topic`。

| 项目 | 值 |
| --- | --- |
| 主控 | STM32G030C8T6（64 MHz） |
| 传感器 | 光敏电阻 + 分压电阻，接 PA5 / ADC1_IN5 |
| 采样 | ADC + DMA 循环搬运（`ADC_DMA_Value_Buff`） |
| 上行主题 | `topic`，QoS 1 |
| 上行载荷 | `light,862`（0–3300 的相对值） |
| 上报周期 | 名义 500 ms，实际 ≈1.5 s |
| 板载显示 | 1.8" ST7735 |

## 数值含义（重要）

源码里这一步是：

```c
lightvalue = AdSensor();        // ADC 原始值换算出的 mV
lightvalue = 3300 - lightvalue; // 分压方向：越暗电压越高，取反后越亮数值越大
sprintf(buf, "light\,%d", lightvalue);
```

所以 `light` 是 **0–3300 的 ADC 相对值，不是 lux**，也没有做标定曲线。
上位机的光照进度条和曲线按 `0–3000` 设满量程，只用来观察趋势。

想换成人眼感知的照度：先做一条 `mV → lux` 标定表（或换成 BH1750 这类数字光照芯片）。

## 关键文件

| 文件 | 作用 |
| --- | --- |
| `Src/main.c` | 初始化 + 主循环（采样、组包、发布） |
| `Src/adc.c` | `MX_ADC1_Init`，通道 5，DMA 循环模式 |
| `Src/app_system.c` | `Read_ADC_CoreType()` / `get_SensorData()`，电池百分比 |
| `Src/esp8266.c` · `Src/bsp_esp8266.c` | AT 指令封装与状态机 |
| `Inc/esp8266.h` | WiFi / Broker / 主题配置 |
| `STM32G030.ioc` | CubeMX 工程 |

## 编译与配置

```text
Keil 打开 MDK-ARM/STM32G030.uvprojx → 缺 Drivers/ 就用 CubeMX 生成 →
改 Inc/esp8266.h 的 SSID/PWD/Broker IP → 编译下载
```

## 上手前必改

```c
#define User_ESP8266_SSID          "jmy"
#define User_ESP8266_PWD           "jmy200465"
#define User_ESP8266_MQTTServer_IP "10.231.173.152"
```

## 已知问题

- 没有光照标定，不同批次光敏电阻数值不可比；
- 上报用 `%d`，湿度那台用 `%.2f`，两台节点的载荷精度不一致；
- 同样的 AT 链路缺陷：`MQTT_SendString()` 不检查返回值，断线不重连。

上位机侧如何消费这个值见 [../../docs/protocol.md](../../docs/protocol.md#上行载荷)。
