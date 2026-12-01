# 🔐 门锁节点 · `lock`

> 与风扇节点几乎同源：`LOCKON` / `LOCKOFF` 直接拉 PB7 的继电器。区别只在于命令词——以及注释里还留着"FAN"。

| 项目 | 值 |
| --- | --- |
| 主控 | STM32G030C8T6（64 MHz） |
| 执行器 | 门锁继电器（PB7，低电平吸合） |
| 附带 | 板载 LED ×3（PB0 / PB1 / PB2） |
| 下行主题 | `TopicRecv`，QoS 1 |
| 识别命令 | `LOCKON` / `LOCKOFF`，以及 `LED1~3 ON/OFF` |
| 上行主题 | 只收不发 |

## 命令处理

```c
if (strstr((char *)Usart2type.UsartRecBuffer, "LOCKON"))
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_7, GPIO_PIN_RESET);   // 吸合
if (strstr((char *)Usart2type.UsartRecBuffer, "LOCKOFF"))
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_7, GPIO_PIN_SET);
```

源码注释沿用了风扇工程的说法（"风扇开/关"），**这是复制工程留下的痕迹，不是 bug**。
按"不改源码"的原则保留原样，只在此说明，避免下一个读代码的人困惑。

## 为什么它比风扇工程更"危险"

门锁是**失电开锁型**继电器的典型场景：一旦 MCU 复位、WiFi 掉线或供电闪断，
PB7 会回到默认电平，锁的状态就跟着变。当前实现：

- 没有上电状态恢复（不知道上次是开还是关）；
- 没有确认回执（发出命令后无法知道继电器是否动作）；
- 没有本地按键作为冗余控制（`key.c` 的按键只在 `temp-hum` 的菜单逻辑里用）。

真要装到门上，至少需要：掉电保持 / 状态回读 / 本地强制开关。这些都在
[../../docs/roadmap.md](../../docs/roadmap.md) 的 M2 里。

## 关键文件

| 文件 | 作用 |
| --- | --- |
| `Src/main.c` | 初始化 + 命令匹配 + GPIO 动作 |
| `Src/gpio.c` | PB0/PB1/PB2/PB7 的输入输出配置 |
| `Src/esp8266.c` · `Src/bsp_esp8266.c` | AT 指令封装与状态机 |
| `Src/speaker.c` | 继电器板共用的蜂鸣器辅助（未使用） |
| `Inc/esp8266.h` | WiFi / Broker / 主题配置 |
| `STM32G030.ioc` | CubeMX 工程 |

## 编译

```text
Keil 打开 MDK-ARM/STM32G030.uvprojx → 缺 Drivers/ 用 CubeMX 生成 →
改 Inc/esp8266.h → 编译下载
```

## 上电自检

1. 屏幕显示 SSID / ClientID；
2. MQTTX 发 `LOCKON` → 继电器吸合，PB2 收包灯闪一次；
3. 发 `LOCKOFF` → 释放；
4. 断电重启 → 继电器回到未吸合状态（默认电平决定）。
