# 硬件说明

> 引脚表来自各工程的 `STM32G030.ioc`（CubeMX 配置），不是猜测。
> 五个节点共用同一块底板的**同一套引脚定义**，只有少数引脚在不同模块里承担不同角色（见第 4 节）。

---

## 1. 核心器件

| 类别 | 型号 | 说明 |
| --- | --- | --- |
| MCU | **STM32G030C8T6** | LQFP48，Cortex-M0+，64 KB Flash / 8 KB RAM，最高 64 MHz |
| WiFi | **ESP8266-01S**（ESP-01 封装） | 必须烧 **支持 `AT+MQTTxxx` 的 AT 固件**（安信可 AT 1.7.x 及以上） |
| 温湿度 | **DHT11** | 单总线，精度 ±2 ℃ / ±5 %RH，1 s 采样间隔 |
| 光照 | 光敏电阻 + 分压 | 接 ADC1_IN5，值越大越暗（代码里做了 `3300 - mV` 反向换算） |
| 显示 | **1.8" TFT，ST7735 驱动** | SPI 四线，128×160，板载 GBK16 字库（`bsp_font_lcd.h`） |
| 指示灯 | LED ×3 | PB0 / PB1 / PB2，低电平点亮 |
| 蜂鸣器 | 无源蜂鸣器 | 由 TIM17 互补通道输出 PWM，**不是** GPIO 电平驱动 |
| 执行器 | 继电器模块 | 风扇 / 门锁节点用 PB7 输出控制 |
| RGB（可选） | P9813 | 数据 PB7、时钟 PB8，仅彩灯底板使用 |
| 调试 | USART1 + SWD | PA9/PA10 打印日志，PA13/PA14 下载调试 |

---

## 2. 时钟

```
HSE (PF0/PF1) ──▶ PLL: PLLM = DIV1, PLLN = 16, PLLP = DIV2 ──▶ SYSCLK = 64 MHz
                                                                  ├── AHB  DIV1
                                                                  ├── APB1 DIV1
                                                                  └── ADC  ← SYSCLK
```

依据：`Src/main.c` 中 `delay_init(64)`（该参数是 us 延时的倍乘数，等于 SYSCLK 的 MHz 数），
以及 `SystemClock_Config()` 里 `PLLN = 16`、`PLLP = RCC_PLLP_DIV2`、`FLASH_LATENCY_2`。
若更换晶振，必须同步修改 `delay_init()` 的参数，否则所有 `delay_us()` 都会失准——DHT11 的时序会直接读失败。

---

## 3. 引脚分配

| 引脚 | 信号 | 方向 | 用途 | 备注 |
| --- | --- | --- | --- | --- |
| PA0 | ADC1_IN0 | A | 备用模拟输入 | 未使用 |
| PA1 | ADC1_IN1 | A | 备用模拟输入 | 未使用 |
| PA2 | USART2_TX | O | **→ ESP8266 RX** | AT 指令发送 |
| PA3 | USART2_RX | I | **← ESP8266 TX** | 接收 AT 应答 / MQTT payload |
| PA4 | ADC1_IN4 | A | 备用模拟输入 | 未使用 |
| PA5 | ADC1_IN5 | A | **光敏电阻分压** | `AdSensor()` 读这里 |
| PA8 | GPIO_Input | I | 板载按键输入 | `key.c` 使用 |
| PA9 | USART1_TX | O | 调试串口 TX | `printf` 重定向到这里（`fputc`） |
| PA10 | USART1_RX | I | 调试串口 RX | 115200 8N1 |
| PA13 | SYS_SWDIO | I/O | SWD 数据 | 下载/调试 |
| PA14 | BOOT0 | I | 启动模式 | 正常运行时接地 |
| PA15 | GPIO_Output | O | **LCD_CSS** | 屏幕片选 |
| PB0 | GPIO_Output | O | **LED_NET** | 低电平点亮 |
| PB1 | GPIO_Output | O | **LED_SEND** | 低电平点亮 |
| PB2 | GPIO_Output | O | **LED_RECV** | 低电平点亮 |
| PB3 | GPIO_Output | O | **LCD_SCLK** | SPI 时钟（软件/硬件 SPI） |
| PB4 | GPIO_Output | O | **LCD_MISO** | 屏幕数据回读（通常不接） |
| PB5 | GPIO_Output | O | **LCD_MOSI** | SPI 数据 |
| PB6 | GPIO_Output | O | **LCD_LED** | 背光控制 |
| PB7 | TIM17_CH1N | O | **蜂鸣器 PWM** | 蜂鸣器节点用 PWM；风扇/门锁节点把它当普通 GPIO 输出 |
| PB8 | GPIO_Output | O | **DHT11 数据** | `dht11.c: #define DHT11_GPIO_PIN GPIO_PIN_8`；彩灯底板把它当 P9813 时钟 |

---

## 4. 引脚复用：为什么同一引脚有三种含义

五块底板共用同一张原理图的 MCU 部分，区别只在"接了什么外围"，所以同一个物理引脚在不同固件里是不同角色：

| 引脚 | 温湿度节点 | 风扇节点 | 蜂鸣器节点 | 门锁节点 | 光照节点 |
| --- | --- | --- | --- | --- | --- |
| PB7 | 未使用 | 风扇继电器（GPIO 输出） | 蜂鸣器 PWM（TIM17_CH1N） | 门锁继电器（GPIO 输出） | 未使用 |
| PB8 | **DHT11 数据** | 未使用 | 未使用 | 未使用 | 未使用 |

这也是为什么仓库里保留五份 `gpio.c`（`4620` 与 `4631` 字节两个版本）：CubeMX 按每块底板的
实际连接生成了不同的初始化代码。**不要**把某一份 `gpio.c` 直接覆盖到别的模块。

---

## 5. 接线要点

1. **电平**：ESP8266 与 STM32 都是 3.3 V，可直连；ESP8266 的 `CH_PD/EN` 必须上拉到 3.3 V，否则不启动。
2. **供电**：ESP8266 发射瞬间电流可达 ~300 mA，务必用独立 3.3 V LDO（≥500 mA）并就近放 100 µF + 0.1 µF，
   否则会出现"WiFi 一连接单片机就复位"的经典问题。
3. **共地**：ESP8266、屏幕、传感器、继电器必须共地。
4. **DHT11**：数据线需要 4.7 kΩ 上拉到 3.3 V；线长超过 1 m 时建议降低采样频率。
5. **蜂鸣器**：无源蜂鸣器 + TIM17 PWM 才能发出不同频率；换成有源蜂鸣器只需 GPIO 电平，但代码要改。
6. **继电器**：线圈侧加续流二极管，触点侧与 MCU 供电分开走线，避免复位。
7. **屏幕**：SPI 走线尽量短；背光 `LCD_LED` 串限流电阻，别直接拉满。

---

## 6. 功耗与供电

| 状态 | 电流（估算） | 说明 |
| --- | --- | --- |
| 空闲（WiFi 已连，无发送） | ~80 mA | ESP8266 保持连接约 70 mA |
| 发送瞬间 | 峰值 ~350 mA | 与 MCU、屏幕同时工作时更高 |
| 屏幕背光 | 10–20 mA | 可由 `LCD_LED` 关断 |

建议电源：5 V / 1 A 适配器 → 3.3 V LDO（≥500 mA）。**不要**用 ST-Link 的 3.3 V 直接带 ESP8266，
下载器限流会导致反复重启。

---

## 7. 硬件版本说明

- 本仓库的固件按"传感器底板 + 通用 MCU 板"的两板结构组织，`BSP_Init()` 通过 ADC 分压值
  **自动识别**当前插的是哪块底板（`DEVICE_TYPE_FAN / LIGHT / TEMPHUMI / GAS / ...`）。
- 因此烧同一份固件到不同底板上通常也能跑，但**引脚动作会按识别结果不同**，
  调试时请先看串口打印的 `DeviceType` 与屏幕首页显示的类型是否与实物一致。
- 原理图/PCB 未包含在本仓库（`D:\PCB` 等本地目录），如需硬件源文件请单独联系作者。
