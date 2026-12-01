# tools —— 工程化小工具

这些脚本都是**纯标准库**实现（不需要 `pip install`），目的有两个：

1. 让你在没有硬件、没有 Broker 的情况下也能验证协议与上位机；
2. 把"协议"这份文档变成**可执行、可测试**的代码，避免文档和实现悄悄不一致。

---

## 1. `fs21.py` —— FS-21 帧编解码

对固件 `Src/fs_protocol.c` + `Src/fs_crc.c` 的 Python 复刻：21 字节帧、CRC-8、CRC-16/MODBUS。

```bash
# 组包（与 docs/protocol.md 的例子完全一致）
python tools/fs21.py encode --addr 0x002B --type 0x54 --battery 99 --payload "T26.3H56.20"
# 21 0B 09 00 57 00 2B 54 63 54 32 36 2E 33 48 35 36 2E 32 30 8E

# 解包
python tools/fs21.py decode "21 0B 09 00 57 00 2B 54 63 54 32 36 2E 33 48 35 36 2E 32 30 8E"
# head=0x21 type=upload net=W addr=0x002B sensor=0x54 battery=99%
# payload(11) = "T26.3H56.20"
# crc=0x8E OK

# 用设备名代替魔数
python tools/fs21.py encode --type-name temp-hum --payload "T26.3H56.20"

# 控制帧（DATA_TYPE=0x01）
python tools/fs21.py encode --type-name beep --payload $'\x01' --control

# 自检
python tools/fs21.py selftest
```

| 命令 | 说明 |
| --- | --- |
| `encode` | 组帧并输出大写、空格分隔的十六进制串 |
| `decode` | 校验帧头/网络类型/长度/CRC，校验失败退出码 1 |
| `selftest` | 4 组往返 + 1 组 CRC 破坏用例 |

作为库使用：

```python
from tools import fs21

frame = fs21.build_frame(0x002B, 0x54, b"T26.3H56.20", battery=99)
info = fs21.parse_frame(frame)
print(info["device"], info["payload"])
```

---

## 2. `node_sim.py` —— MQTT 节点模拟器

自己实现了 MQTT 3.1.1 的最小客户端（CONNECT / SUBSCRIBE / PUBLISH / PUBACK / PINGREQ），
所以**不需要 paho-mqtt**。它模拟的是固件行为：定时上报 + 打印收到的控制命令。

```bash
# 假装自己是温湿度节点（每 1.5 s 发一条 temp,...）
python tools/node_sim.py --host 127.0.0.1 --mode temp

# 光照节点
python tools/node_sim.py --mode light

# 只监听命令（相当于一个"只收不发"的节点）
python tools/node_sim.py --mode listen

# 主动发一条控制命令（相当于按了一下上位机的按钮）
python tools/node_sim.py --mode control --command FANON

# 需要账号密码时
python tools/node_sim.py --username admin --password 123456
```

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `--host` / `--port` | `127.0.0.1` / `1883` | Broker 地址 |
| `--mode` | `temp` | `temp` / `light` / `all` / `listen` / `control` |
| `--interval` | `1.5` | 上报周期（秒），对应固件的实际周期 |
| `--uplink-topic` | `topic` | 遥测主题，与固件一致 |
| `--downlink-topic` | `TopicRecv` | 命令主题，与固件一致 |

> ⚠️ 它只有**明文 TCP**，没有 TLS；QoS 1 的入站消息会回 PUBACK，但不会做重发与去重。
> 定位是"联调/演示用的假节点"，不是生产客户端。

---

## 3. `mini_broker.py` —— 开发用迷你 Broker

正式部署用的是 **EMQX 5.0.26**（见 [../docs/build.md](../docs/build.md)），但"只想看一眼曲线"时
不必起一个 150 MB 的 Erlang 发行版。这个脚本实现了本项目用到的 MQTT 子集：

```bash
python tools/mini_broker.py                 # 监听 0.0.0.0:1883，打印每个报文
python tools/mini_broker.py --port 1884 --quiet
```

然后：上位机连 `127.0.0.1:1883` → 订阅 `topic`，另开一个终端 `python tools/node_sim.py --mode all`。

实测输出：

```text
[13:24:07] connect  id=node-sim-17742 user=- MQTT3.1.1 keepalive=60s from 127.0.0.1
[13:24:07] subscribe id=node-sim-17742 TopicRecv
[13:24:08] publish  topic        qos=1  20B -> 1 subscriber(s)  temp,26.41,hum,52.08
```

| 支持 | 不支持（请用 EMQX） |
| --- | --- |
| CONNECT / CONNACK（clean session） | QoS 2、遗嘱消息、保留消息 |
| SUBSCRIBE / SUBACK，`+` 与 `#` 通配 | 会话恢复、离线消息 |
| PUBLISH QoS 0/1 + PUBACK 转发 | 认证、ACL、TLS |
| PINGREQ / PINGRESP、DISCONNECT | 持久化、集群、`$SYS` |

> 它没有鉴权，**只监听本机或内网**，不要暴露到公网。

---

## 4. `encoding/gbk2utf8.ps1` —— 源码编码转换

把 GBK(GB2312) 的 `.c/.h` 无损转成 UTF-8（保留 CRLF、保留全部内容），详见
[../docs/build.md](../docs/build.md#中文编码)。

```powershell
pwsh tools/encoding/gbk2utf8.ps1 -Path ./firmware            # 预演
pwsh tools/encoding/gbk2utf8.ps1 -Path ./firmware -Apply -Verify
```

| 情况 | 行为 |
| --- | --- |
| 纯 ASCII | 跳过（转换前后字节相同） |
| 已是合法 UTF-8 | 跳过，不重写 |
| GBK/GB18030 | 解码 → UTF-8 无 BOM 写回，换行符不动 |
| `-Verify` | 转换后重新读取，校验内容一致 |

---

## 5. 测试

```bash
python -m pytest tools/tests -q
```

CI 会在每次 push 上跑同一套测试（Python 3.9 / 3.11），目前 88 个用例。

> **本机小坑**：某些 Windows + Anaconda 环境中，pytest 启动时加载第三方插件会卡住（无输出、不退出）。
> 加上环境变量跳过插件自动加载即可：
> `set PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`（PowerShell: `$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`）。

依赖只有测试用的 pytest（运行工具本身零依赖）：

```bash
pip install -r tools/requirements.txt
```

---

## 目录

```text
tools/
├── fs21.py                  # FS-21 帧编解码 + CRC（可当库用）
├── node_sim.py              # MQTT 节点模拟器（自带最小 MQTT 客户端）
├── mini_broker.py           # 开发用迷你 Broker（无 EMQX 时联调）
├── check_repo.py            # 仓库结构 + Markdown 相对链接校验（CI 用）
├── requirements.txt         # 仅测试期依赖
├── encoding/
│   └── gbk2utf8.ps1         # GBK → UTF-8 无损转换
└── tests/
    ├── test_fs21.py         # 编解码、CRC 向量、错误码、CLI 输出
    ├── test_node_sim.py     # 报文格式、命令解析、MQTT 长度编码
    └── test_mini_broker.py  # 剩余长度 varint、主题通配、报文类型
```
