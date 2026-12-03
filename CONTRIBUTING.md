# 贡献指南

感谢你愿意花时间改进这个项目。下面是让改动能顺利合入的最短路径。

---

## 1. 先对齐方向

- 想加功能？先看 [docs/roadmap.md](docs/roadmap.md) 里有没有对应条目，没有就开个 Issue 说清楚**使用场景**。
- 想改协议（主题名、报文字段、命令词）？**必须先开 Issue 讨论**，因为已经烧写到设备里的固件不认新格式。
- 纯文档、注释、图表的修正，直接提 PR 即可。

## 2. 开发环境

| 目标 | 需要 |
| --- | --- |
| 只改工具/文档 | Python 3.8+，无需第三方库（测试需要 `pytest`） |
| 改上位机 | Qt 5.14.2 + QtMqtt + QtCharts（MinGW 7.3 64-bit 已验证） |
| 改固件 | Keil MDK-ARM + STM32CubeMX（`Drivers/` 用 `.ioc` 重新生成） |

环境搭建细节见 [docs/build.md](docs/build.md)。

## 3. 本地自检（提交前必跑）

```bash
# 单元测试（88 个用例）
python -m pytest tools/tests -q

# 仓库结构与 Markdown 链接检查（CI 也跑这个）
python tools/check_repo.py

# 帧编解码自检
python tools/fs21.py selftest
```

三条命令全绿再提 PR，能省掉一轮 review 往返。

## 4. 分支与提交信息

分支名：

```
feat/reconnect        fix/parse-guard        docs/pinout-table
chore/ci-cache        refactor/chart-widget
```

提交信息用 [Conventional Commits](https://www.conventionalcommits.org/zh-hans/)：

```
<type>(<scope>): <subject>

feat(firmware): 增加 MQTT 断线重连
fix(host): 修正 payload 缺少字段时的越界读取
docs(protocol): 补充 CRC-8 参数与示例帧
chore(tools): 升级 pytest 约束
```

- `type`：`feat` / `fix` / `docs` / `chore` / `refactor` / `test` / `ci`
- `scope` 建议用：`firmware/<module>` 的模块名、`host`、`tools`、`docs`
- subject 用中文或英文都行，**不要**写成"修改代码"这种无信息量的描述

## 5. 代码风格

| 语言 | 约定 |
| --- | --- |
| C | 保持 Keil 默认风格（2 空格缩进、UTF-8、CRLF）；**不要**用 clang-format 全量重排，会产生巨大 diff |
| C++ | 4 空格缩进；类名 `PascalCase`，成员 `camelCase`；沿用现有 `ui->` 访问方式 |
| Python | PEP 8，4 空格，类型注解尽量加；只允许标准库 |
| Markdown | 一行一句、表格对齐、相对链接（`docs/protocol.md` 而不是绝对 URL） |

**关于固件源码的额外要求**：仓库里的 `firmware/*/Src`、`Inc` 与作者本地工程保持字节级一致
（仅编码为 UTF-8）。如果你的 PR 只是想"格式化"这些文件，请不要提——那会让后续对比原始工程变得困难。

## 6. PR 检查清单

复制到 PR 描述里逐条勾选：

```markdown
- [ ] 我已阅读 docs/roadmap.md 与相关文档
- [ ] `python -m pytest tools/tests -q` 通过
- [ ] `python tools/check_repo.py` 通过
- [ ] 改固件：已在真实硬件上验证（附串口日志/视频）
- [ ] 改上位机：已截图说明改动前后差异
- [ ] 改协议：已同步更新 docs/protocol.md 与 tools/fs21.py / node_sim.py
- [ ] 没有提交生成物（Drivers/、MDK-ARM 编译产物、.pro.user、__pycache__）
```

## 7. 行为准则

参与本项目即表示同意遵守 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。

## 8. 许可

提交 PR 即表示你同意以本仓库的许可方式发布你的贡献：
主体代码 [MIT](LICENSE)，`esp8266.c` 等衍生自 CC BY-SA 4.0 文章的部分沿用 **CC BY-SA 4.0**（见 [NOTICE.md](NOTICE.md)）。
