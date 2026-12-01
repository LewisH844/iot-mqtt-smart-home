# 路线图

> 这是一份**可执行**的清单，不是许愿池。带 ✅ 的已经在当前代码里实现，其余按优先级排列。

## M1 · 当前版本（v0.1.0）

- [x] 5 个 STM32G030 节点：温湿度、光照、风扇、蜂鸣器、门锁
- [x] ESP8266 AT 固件接入 MQTT（`AT+MQTTUSERCFG` / `MQTTCONN` / `MQTTSUB` / `MQTTPUB`）
- [x] 上位机：连接管理、订阅遥测、双 Y 轴曲线、阈值报警、9 个控制按钮
- [x] 深色 QSS 皮肤 + 中文字库显示
- [x] FS-21 二进制帧的组包/解包（固件侧）
- [x] 仓库工程化：CI、协议文档、构建文档、编码转换脚本、Python 工具链

## M2 · 可靠性（下一个版本重点）

- [ ] **断线重连**：`MQTT_SendString()` 检查 `cmdAT()` 返回值；失败时重新 `MQTTCONN`，并做指数退避
- [ ] **去掉主循环阻塞**：把采样周期改成 `HAL_GetTick()` 非阻塞调度，把 `HAL_Delay(1000)` 降为事件等待
- [ ] **上位机解析加固**：`updateMessage()` 增加字段数与类型校验，非法报文写日志而不是越界
- [ ] 节点侧增加 LWT（遗嘱消息），Broker 侧感知离线
- [ ] 上位机断线自动重连 + 状态栏显示链路状态

## M3 · 协议演进

- [ ] 控制主题按设备拆分：`cmd/fan`、`cmd/lock`，避免全量广播
- [ ] 把 FS-21 帧真正接到 MQTT 载荷上（替换 CSV），上位机增加二进制解析分支
- [ ] 报文加时间戳/序号，便于丢包统计
- [ ] 上位机支持 MQTT over TLS（8883）+ 口令从配置文件读取，不再硬编码

## M4 · 工程化

- [ ] 把协议层 + BSP 层抽成公共静态库 `libmqtt_node`，五个工程只保留 `main.c`
- [ ] 用 `arm-none-eabi-gcc` + CMake 提供**第二套可 CI 编译的构建**（摆脱 Keil 授权依赖）
- [ ] 在 GitHub Actions 里跑固件的交叉编译与 `cppcheck`
- [ ] 提供 Docker Compose（EMQX + 模拟节点），一条命令拉起演示环境

## M5 · 体验

- [ ] 上位机拆出 `MqttService` / `ChartWidget` / `AlarmRule` 三个类，`MainWindow` 只做组装
- [ ] 曲线数据落盘（SQLite），支持历史回放
- [ ] 节点屏幕做首页/详情两级菜单
- [ ] 增加英文界面

---

## 如何参与

1. 想改哪一条，先在 Issue 里开一条对应任务（模板已提供）；
2. Fork → 新建分支 `feat/reconnect` / `fix/parse-guard`；
3. 提交信息用 `feat:` / `fix:` / `docs:` / `chore:` 前缀；
4. 提 PR 时说明"改了哪个模块 + 怎么验证的"。固件改动请附上串口日志或视频。
