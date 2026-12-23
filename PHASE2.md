# 真实适配器接入（第二阶段）

统一 AgentAdapter 协议定义在 agent_api.py。CodexCLIAdapter 已接入 SQLite 五角色调度器，不再只是孤立示例。一次 Codex 结构化请求产出分析、计划和 Python 代码；本地分阶段应用、真实测试、验收。工作目录固定为 runs/任务ID，CLI 使用只读沙箱；模型返回的代码经 AST 纯函数约束验证后，由调度器只写 solution.py，不让 CLI 任意写其他项目。当前真实演示合同限定列表求和，不声称通用软件开发平台。

真实入口：现有 Python 运行 `real_demo.py --confirm-existing-quota`；或在管理界面选择 codex 并确认已有额度。也可 `real_demo.py --resume 任务ID --confirm-existing-quota` 恢复。未确认默认保存 awaiting_quota_confirmation，不启动模型。已有待确认示例任务见 queue.db。

external_calls 事务预留每任务唯一一次外部请求。超时、结果未知或失败不会自动重发。恢复优先读取 response.json / agent-bundle.json；无结果则 blocked_external。日志仅保存事件类型和数字用量，不存认证信息。输入上限4000字符、代码输出上限20000字符、进程最长120秒（默认90秒），每任务最多一次请求；这些限制不是服务端 token 硬上限。

真实情况：Codex 已安装，`login status` 仅分类检测为 ChatGPT 登录（未输出凭据）。但无法确认账户额外额度/自动付费设置，也没有可验证的单任务服务端 token 硬上限。因此遵循本次“不能确认不擅自调用”的要求，未运行真实推理。本轮13项测试全部通过，其中新增6项测试使用明确标注的测试适配器，不是真实模型 E2E；真正模型验收仍待上述额度确认。

进一步从开始菜单快捷方式找到实际安装：D:/Users/myth/AppData/Local/Programs/DeepSeek Harness/DeepSeek Harness.exe，版本0.2.1-rc.3。其 resources/runtime/cli/bin/dsh.cmd 已实际运行 --help，官方帮助明确有 `dsh headless "task"` 单任务退出入口。DeepSeekHarnessAdapter 因此补上按官方启动器调用 headless 的可插拔实现（仍未加入默认队列选项），要求显式额度确认并限制一次/90秒，严格解析 JSON 失败即停。未调用 headless 模型任务，未验证其输出协议或费用；不能声称已完成 DeepSeek 协作。没有安装全局 dsh 或修改 PATH。

最终测试计数为14项（原7+新增7），全部通过；另运行官方 Harness --help 成功，不消耗模型额度。每批真实请求上限进一步限定为1，跨任务请求预留与上限测试已通过。

官方依据：https://learn.chatgpt.com/docs/non-interactive-mode ，并实读本机 codex exec --help；使用 --json、--output-schema、-o、--sandbox read-only、--ephemeral、--ignore-user-config。

数据库仅做新增 backend 列与 external_calls 表的向前兼容迁移，不清空已有队列。原 Mock 保留。没有模型调用、API 费用、系统配置修改、管理员权限或删除数据。
