# 🌀 风扇节点 · `fan`

> 订阅 `TopicRecv`，用 `strstr` 匹配命令字符串，直接驱动 GPIO 上的继电器。

| 项目 | 值 |
| --- | --- |
| 主控 | STM32G030C8T6（64 MHz） |
| 执行器 | 风扇继电器（PB7，低电平吸合） |
| 附带 | 板载 LED ×3（PB0 / PB1 / PB2） |
| 下行主题 | `TopicRecv`，QoS 1 |
| 识别命令 | `FANON` / `FANOFF`，以及 `LED1~3 ON/OFF` |
| 上行主题 | 本节点不发遥测（只收） |

## 命令处理

`Src/main.c` 的主循环是一个**最朴素的字符串匹配器**：

```c
if (Usart2type.UsartRecFlag) {
    if (strstr((char *)Usart2type.UsartRecBuffer, "LED1ON"))
        HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_RESET);
    /* … LED1OFF / LED2ON / LED2OFF / LED3ON / LED3OFF … */
    if (strstr((char *)Usart2type.UsartRecBuffer, "FANON"))
        HAL_GPIO_WritePin(GPIOB, GPIO_PIN_7, GPIO_PIN_RESET);   // 低电平吸合
    if (strstr((char *)Usart2type.UsartRecBuffer, "FANOFF"))
        HAL_GPIO_WritePin(GPIOB, GPIO_PIN_7, GPIO_PIN_SET);

    Usart2type.UsartRecLen = 0;
    memset(Usart2type.UsartRecBuffer, 0, sizeof(Usart2type.UsartRecBuffer));
    HAL_Delay(100);
}
```

三个后果，值得记住：

1. **命令不能互为子串**：`FANON` 是 `FANOFF` 的前缀，所以判断顺序与命名都必须小心。
   新增命令时请用互不包含的词（这也是 [../../docs/protocol.md](../../docs/protocol.md#扩展约定) 里的约定）。
2. **一次收包可以命中多条命令**：所有 `if` 都会被求值，不是 `else if`。
3. **`HAL_Delay(100)` 在循环里**：屏幕刷新与 AT 保活都会被拖慢。

## 关键文件

| 文件 | 作用 |
| --- | --- |
| `Src/main.c` | 初始化 + 命令匹配 + GPIO 动作 |
| `Src/usart.c` | USART2（接 ESP8266）IDLE 空闲中断 + DMA 收不定长数据 |
| `Src/esp8266.c` · `Src/bsp_esp8266.c` | AT 指令封装、MQTT 会话建立 |
| `Src/speaker.c` | 继电器板共用的蜂鸣器辅助（本节点未使用） |
| `Inc/esp8266.h` | WiFi / Broker / 主题配置 |
| `STM32G030.ioc` | CubeMX 工程 |

## 编译

```text
Keil 打开 MDK-ARM/STM32G030.uvprojx → 缺 Drivers/ 用 CubeMX 生成 →
改 Inc/esp8266.h → 编译下载
```

> `Src/main.c` 里有一处历史笔误：`#include "speaker.h""`（多了一个引号）。
> 它能编译通过，为了与原始工程保持一致**没有修改**。

## 上电自检

1. 屏幕显示 SSID 与 ClientID → WiFi 与 MQTT 已连上；
2. 用 MQTTX 向 `TopicRecv` 发 `FANON` → 继电器"嗒"一声，PB2 上的收包指示灯闪；
3. 发 `FANOFF` → 继电器释放。

没反应时按顺序查：串口 2 接线（交叉 TX/RX）→ `TopicRecv` 是否订阅成功 → 命令里是否混入了
多余字符（`strstr` 只要求子串匹配，但大小写必须一致）。
