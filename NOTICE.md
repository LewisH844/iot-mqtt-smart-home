# 第三方组件与致谢

本仓库的业务代码（`Src/`、`Inc/` 中除驱动外的部分、`host/`、`tools/`、`docs/`）由项目作者编写，
以 [MIT](LICENSE) 协议发布。以下组件由第三方提供，遵循各自的许可证：

---

## 1. STM32 固件库

| 组件 | 来源 | 许可 |
| --- | --- | --- |
| STM32G0 HAL Driver | STMicroelectronics（`Drivers/STM32G0xx_HAL_Driver/`，**未入库**，由 CubeMX 生成） | BSD-3-Clause（ST 的 SLA0044） |
| CMSIS Core / Device | ARM + STMicroelectronics（`Drivers/CMSIS/`，**未入库**） | Apache-2.0 |
| 启动文件 `startup_stm32g030xx.s` | STMicroelectronics（本仓库保留在 `MDK-ARM/`） | BSD-3-Clause |

HAL 层的每个源文件头部都保留了原始版权声明，请勿删除。

## 2. ESP8266 AT 驱动

`firmware/*/Src/esp8266.c`、`Src/bsp_esp8266.c`、`Inc/esp8266.h`、`Inc/bsp_esp8266.h`
参考并改写了 CSDN 博主「木有3」的公开示例代码。

```
版权声明：本文为CSDN博主「木有3」的原创文章，遵循 CC 4.0 BY-SA 版权协议，
转载请附上原文出处链接及本声明。
原文链接：https://blog.csdn.net/jx5631833/article/details/126371579
```

原文件末尾的这段声明已在源码中保留（位于 `esp8266.c` 末尾）。
按 CC BY-SA 4.0 的要求，本仓库中该部分衍生代码同样以 **CC BY-SA 4.0** 提供，
而不是上文所述的 MIT —— 两者并不冲突，只是这部分内容更严格。

## 3. 上位机依赖

| 组件 | 来源 | 许可 |
| --- | --- | --- |
| Qt 5.14.2（Core / Gui / Widgets / Network） | The Qt Company | LGPL-3.0（动态链接） |
| Qt Charts | The Qt Company | GPL-3.0 / 商业双许可 |
| QtMqtt | The Qt Company | GPL-3.0 / 商业双许可 |

> ⚠️ **Qt Charts 与 QtMqtt 在 Qt 5.14 是 GPL 双许可模块。** 如果你要把本项目用于闭源商业产品，
> 需要购买 Qt 商业许可，或自行替换这两个模块（图表可用 QCustomPlot，MQTT 可用 Paho C）。
> 仅作为学习/开源项目使用则没有这个问题。

## 4. 字体与图形资源

| 资源 | 说明 |
| --- | --- |
| `firmware/*/Inc/bsp_font_lcd.h` | 16×16 GBK 点阵字库，用于 ST7735 屏显示中文；点阵数据本身不构成可版权对象，但请保留文件头说明 |
| `host/qt-mqtt-dashboard/images/*.png` | 界面用的箭头与网格贴图，随仓库以 MIT 发布 |
| `docs/assets/*.svg` | 架构图/帧格式图，由作者手写 SVG，随仓库以 MIT 发布 |

## 5. 参考文献

- MQTT 3.1.1 规范：<https://docs.oasis-open.org/mqtt/mqtt/v3.1.1/os/mqtt-v3.1.1-os.html>
- 安信可 ESP-AT 指令集（MQTT 部分）：<https://docs.espressif.com/projects/esp-at/>
- STM32G030 数据手册 / 参考手册：<https://www.st.com/en/microcontrollers-microprocessors/stm32g030.html>
- CRC-8/ATM 参数表：<https://reveng.sourceforge.io/crc-catalogue/all.htm>

---

如果发现遗漏的第三方代码或署名不当，请开 Issue，我们会尽快补上。
