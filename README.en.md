<div align="center">

# 🏠 IoT Smart-Home · MQTT Environment Monitor

**Qt 5 desktop dashboard + five STM32G030 sensor nodes + any standard MQTT broker**

[![License](https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY--SA%204.0-blue.svg)](LICENSE)
[![Qt](https://img.shields.io/badge/Qt-5.14.2-41CD52?logo=qt&logoColor=white)](host/qt-mqtt-dashboard)
[![MCU](https://img.shields.io/badge/MCU-STM32G030C8T6-03234B?logo=stmicroelectronics&logoColor=white)](firmware)
[![MQTT](https://img.shields.io/badge/protocol-MQTT%203.1.1-660066)](docs/protocol.md)

[中文说明](README.md) · [Protocol](docs/protocol.md) · [Build](docs/build.md) · [Hardware](docs/hardware.md)

</div>

![Dashboard](docs/assets/screenshot-dashboard.png)

## What it is

A small but complete IoT loop, built while learning STM32 and Qt:

- **Firmware** — five STM32G030C8T6 boards. A DHT11 node and a photoresistor node publish telemetry;
  fan / beeper / lock nodes execute commands. WiFi + MQTT is delegated to an ESP8266 running
  stock AT firmware (`AT+MQTTUSERCFG` / `MQTTCONN` / `MQTTSUB` / `MQTTPUB`), so no TCP/IP stack
  lives on the 8 KB-RAM MCU.
- **Host** — Qt 5.14.2 widgets app: subscribes to telemetry, draws a twin-axis temperature/humidity
  chart and a light chart with `QtCharts`, raises threshold alarms and pushes control commands back.
- **Broker** — not included. Any EMQX / Mosquitto on port 1883 works.

```
node ──AT+MQTTPUB "topic"──▶ broker ──▶ Qt dashboard   (uplink: temp,26.30,hum,56.20)
Qt   ──PUBLISH "TopicRecv"──▶ broker ──▶ nodes         (downlink: FANON / BEEPON / ...)
```

## Highlights

- 📐 Hand-drawn SVG diagrams: system architecture, firmware layering, 21-byte frame layout
- 📜 Real protocol docs — topics, payload grammar, 12 commands, CRC-8 parameters, error codes
- 🧪 Python tooling with **no third-party deps**: FS-21 frame codec, MQTT node simulator, dev broker
- ✅ GitHub Actions: 88 unit tests + repository structure and link checks
- 🖥️ Device-type auto-detection on the firmware side (ADC divider identifies the plugged-in board)

## Quick start

```bash
# 1. broker — the reference setup runs EMQX 5.0.26
docker run -d -p 1883:1883 -p 18083:18083 emqx/emqx:5.0.26
#    or, with nothing installed at all:
python tools/mini_broker.py

# 2. host (needs Qt 5.14.2 + QtMqtt + QtCharts)
cd host/qt-mqtt-dashboard && qmake 1110MqttProject.pro && make

# 3. no hardware? simulate a node
python tools/node_sim.py --host 127.0.0.1 --port 1883 --mode temp
```

Firmware: open `firmware/<module>/MDK-ARM/STM32G030.uvprojx` in Keil;
if `Drivers/` is missing, open the `.ioc` in STM32CubeMX and hit **GENERATE CODE**.
Then edit `firmware/<module>/Inc/esp8266.h` (WiFi SSID, password, broker IP).

## Repository layout

| Path | Contents |
| --- | --- |
| `host/qt-mqtt-dashboard/` | Qt 5 desktop application (`.pro`, sources, `.ui`, QSS theme) |
| `firmware/{temp-hum,light,fan,beep,lock}/` | Five CubeMX projects: `Src/`, `Inc/`, `.ioc`, `MDK-ARM/` |
| `tools/` | FS-21 codec, MQTT node simulator, GBK→UTF-8 converter, tests |
| `docs/` | Architecture, protocol, build, hardware, roadmap + SVG assets |

`Drivers/` (ST HAL + CMSIS, ~58 MB per project) is intentionally **not** committed — regenerate it
from the `.ioc` file.

## Known limitations (honest list)

- `MQTT_SendString()` always returns `true`; AT failures are never checked → no reconnect.
- The main loop blocks with `HAL_Delay`, so the real publish period is ≈1.5 s, not 500 ms.
- The dashboard parses payloads by array index without length checks.
- Credentials are hard-coded in `esp8266.h` — **lab use only**, see [SECURITY.md](SECURITY.md).
- Chart time axis uses `"hh::mm:ss"` (double colon) — cosmetic bug, source left untouched.

## License

Business code is [MIT](LICENSE). Files derived from a CSDN article (CC BY-SA 4.0) —
i.e. the ESP8266 AT driver — remain **CC BY-SA 4.0**. See [NOTICE.md](NOTICE.md).
