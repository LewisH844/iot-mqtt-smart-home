# 下位机固件（5 个 STM32G030 节点）

五个工程来自**同一套 CubeMX 基础工程**，外设初始化与 BSP 完全一致，差异只在 `main.c` 的业务循环
与引脚用途。这样做的代价是代码重复，好处是"一次调通 BSP，五个节点都能跑"。

| 模块 | 采集 / 执行 | 关键外设 | 上行载荷 | 命令 |
| --- | --- | --- | --- | --- |
| [`temp-hum/`](temp-hum/README.md) | DHT11 温湿度 | 单总线 PB8 | `temp,26.30,hum,56.20` | — |
| [`light/`](light/README.md) | 光敏电阻 | ADC1_IN5 (PA5) + DMA | `light,862` | — |
| [`fan/`](fan/README.md) | 风扇继电器 | GPIO PB7 | — | `FANON` / `FANOFF` |
| [`beep/`](beep/README.md) | 无源蜂鸣器 | TIM17_CH1N (PB7) | — | `BEEPON` / `BEEPOFF` |
| [`lock/`](lock/README.md) | 门锁继电器 | GPIO PB7 | — | `LOCKON` / `LOCKOFF` |

五个节点都支持 `LED1ON/OFF`、`LED2ON/OFF`、`LED3ON/OFF`（PB0/PB1/PB2）。

## 公共部分

```text
firmware/<module>/
├── Src/
│   ├── main.c                 # 业务入口（各节点唯一的实质差异）
│   ├── app_system.c           # 设备类型识别、LCD 显示、电池电压
│   ├── esp8266.c              # AT 指令封装：MQTTUSERCFG / MQTTCONN / MQTTSUB / MQTTPUB
│   ├── bsp_esp8266.c          # AT 状态机 + 串口 DMA 收包
│   ├── bsp_lcd.c              # 1.8" ST7735 驱动
│   ├── bsp_font_lcd.h         # 33 KB GBK16 字库（占仓库体积的大头）
│   ├── dht11.c                # 单总线时序
│   ├── fs_protocol.c          # FS-21 二进制帧（预留扩展）
│   ├── fs_crc.c               # CRC-8 / CRC-16-MODBUS
│   ├── adc.c dma.c gpio.c tim.c usart.c   # CubeMX 外设初始化
│   └── stm32g0xx_it.c hal_msp.c system_stm32g0xx.c
├── Inc/                       # 与 Src 对应的头文件
├── STM32G030.ioc              # CubeMX 工程 ← 用它生成 Drivers/
└── MDK-ARM/
    ├── STM32G030.uvprojx      # Keil 工程
    └── startup_stm32g030xx.s
```

`Drivers/`（ST HAL + CMSIS，约 58 MB/工程）**不在仓库里**，用 CubeMX 打开 `.ioc` → GENERATE CODE
即可再生，步骤见 [../docs/build.md](../docs/build.md)。

## 统一的 AT 建链流程

```text
AT+RST → AT → AT+CWMODE=1 → AT+CWJAP="ssid","pwd"
       → AT+MQTTUSERCFG=0,1,"client_id","user","pass",0,0,""
       → AT+MQTTCONN=0,"broker_ip",1883,1
       → AT+MQTTSUB=0,"TopicRecv",1
```

`initEsp8266()` 负责前两步，`ESP8266_STA_MQTTClient_Test()` 负责建 MQTT 会话。
Broker 地址、账号、主题都写在 `Inc/esp8266.h` 的宏里——**烧写前必须改**。

## 编码说明

仓库里的 `.c/.h` 是 **UTF-8（无 BOM）**，而作者本地的原始工程是 GBK/GB2312。
转换只改字节编码，不动逻辑，脚本与结果见 [../docs/build.md#中文编码](../docs/build.md)。
Keil 打开时请确认 `Edit → Configuration → Editor → Encoding = UTF-8`，否则中文注释会是乱码。
