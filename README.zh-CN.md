# Local Agent Orchestrator — 本地多角色 AI 智能体调度器

[English README](README.md)

基于 Python 标准库（`sqlite3`、`tkinter`、`subprocess`、`unittest`）开发的零依赖、支持崩溃恢复的**本地多角色任务编排与调度引擎**。每个任务按五阶段流水线顺序执行（**需求分析 → 任务拆分 → 开发实现 → 自动化测试 → 产物验收**），全程持久化至 SQLite，内置默认拒绝外部调用的安全适配器（`CodexCLIAdapter`）与 Tkinter 桌面管理界面。

## 核心功能

- **SQLite 持久化队列与断点续跑（`scheduler.py`）**：记录任务状态、角色阶段、尝试次数与事件日志，进程崩溃后自动释放文件锁并从断点恢复，不重复执行已完成阶段。
- **确定性离线闭环**：默认离线运行，开发阶段真实生成 `solution.py`，测试阶段真实拉起 Python `unittest` 子进程，验收阶段校验真实退出码并输出 `runs/<job_id>/acceptance.json`。
- **安全护栏与外部 CLI 适配（`adapters.py`、`agent_api.py`）**：已对接 Codex CLI 官方参数，默认拒绝真实模型调用；显式授权后强制执行输入长度上限（4000 字符）、超时控制、只读沙箱与结构化输出校验（见 [PHASE2.md](PHASE2.md)）。
- **Tkinter 桌面管理端（`app.py`）**：支持添加任务、切换 `mock`/`codex` 模式、执行与恢复队列。

## 运行与测试

仅需 **Python 3.10+**，无需安装任何第三方依赖。

### 运行单元测试（实测 7/7 全部通过）
```bash
python -m unittest -v test_scheduler
```

### 运行演示或图形界面
```bash
python real_demo.py
python app.py
```

## 已知局限

- 内置 `mock` 处理器为确定性本地演示逻辑（仅支持求和类任务），未支持需求会明确报错。
- 真实模型调用需本机已安装并登录 Codex CLI 且显式开启授权；进程超时无法保证云端停止计费。
- 尚未集成 Ollama / LM Studio 本地模型适配器。

## 许可证

本项目采用 **MIT License**，详见 [LICENSE](LICENSE)。
