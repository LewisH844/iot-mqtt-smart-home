# 🔔 蜂鸣器节点 · `beep`

> 唯一一个用 **PWM** 而不是 GPIO 的节点：`TIM17_CH1N` 输出方波，蜂鸣器能发出音高而不是"咔哒"声。

| 项目 | 值 |
| --- | --- |
| 主控 | STM32G030C8T6（64 MHz） |
| 执行器 | 无源蜂鸣器（PB7 / TIM17_CH1N） |
| 附带 | 板载 LED ×3（PB0 / PB1 / PB2） |
| 下行主题 | `TopicRecv`，QoS 1 |
| 识别命令 | `BEEPON` / `BEEPOFF`，以及 `LED1~3 ON/OFF` |
| 识别命令 | 也响应 `LED1ON` … `LED3OFF` |

## 为什么用 PWM

无源蜂鸣器需要方波驱动，频率决定音高。源码用 HAL 的互补通道启动/停止 PWM：

```c
if (strstr((char *)Usart2type.UsartRecBuffer, "BEEPON"))
    HAL_TIMEx_PWMN_Start(&htim17, TIM_CHANNEL_1);
if (strstr((char *)Usart2type.UsartRecBuffer, "BEEPOFF"))
    HAL_TIMEx_PWMN_Stop(&htim17, TIM_CHANNEL_1);
```

- `TIM_CHANNEL_1N` 是**互补输出**，所以 CubeMX 里 TIM17 的 CH1 必须配置为 `PWM Generation CH1N`；
- 启动后频率固定（由 `MX_TIM17_Init()` 里的 prescaler / period 决定），**不支持变频**；
- 与风扇/门锁节点相比，本工程在初始化里多了一次 `MX_TIM17_Init()` 调用。

## 关键文件

| 文件 | 作用 |
| --- | --- |
| `Src/main.c` | 初始化（含 `MX_TIM17_Init`）+ 命令匹配 + PWM 启停 |
| `Src/tim.c` | TIM17 时基与 PWM 配置 |
| `Src/speaker.c` / `Inc/speaker.h` | 蜂鸣器辅助函数（本节点的业务入口在 main.c） |
| `Src/esp8266.c` · `Src/bsp_esp8266.c` | AT 指令封装与状态机 |
| `Inc/esp8266.h` | WiFi / Broker / 主题配置 |
| `STM32G030.ioc` | CubeMX 工程 |

## 编译与试听

```text
Keil 打开 MDK-ARM/STM32G030.uvprojx → 缺 Drivers/ 用 CubeMX 生成 →
改 Inc/esp8266.h → 编译下载

用 MQTTX 向 TopicRecv 发 BEEPON  → 听到持续音
再发 BEEPOFF                      → 静音
```

## 已知问题

- 只有"响/不响"两态，没有频率与时长参数，做不了提示音旋律；
- `HAL_TIMEx_PWMN_Start` 的返回值没有检查，TIM17 配置错的话表现为"没有任何反应"；
- 与其它节点相同：AT 链路断线不重连，`strstr` 匹配对大小写敏感。

上位机的阈值报警正是靠自动下发 `BEEPON` 实现的，见
[../../docs/architecture.md](../../docs/architecture.md)。
