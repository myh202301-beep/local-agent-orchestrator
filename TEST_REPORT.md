# 测试和演示结果

## 第二阶段

执行 `python -m unittest -v test_scheduler test_real_pipeline`：13/13 通过。新增统一真实适配器合同、实际 Python 代码测试/验收、外部请求最多一次、结果未知不重发、默认额度未确认不调用、产物恢复及不安全代码拒绝。所有新增端到端用测试适配器完成，未冒充真实 AI。

`real_demo.py` 未带额度确认实际执行后进入 awaiting_quota_confirmation，未启动 CLI 推理。Codex login status 分类为 ChatGPT，无法确认额外额度设置，因此真实 AI 生成仍未实测。具体限制与启动说明见 PHASE2.md。

7 项测试：真实文件开发/测试/验收，阶段断点恢复且不重写已完成代码，角色重试 3 次上限，模拟运行中崩溃恢复，未授权外部模型调用拒绝，Tk 窗口创建，以及 Tk 界面入队执行真实 Mock 工作流。

运行 scheduler.py demo：任务 a16fbb99f6664337ad5dacf8d10a654d 完成全部五角色，每角色各执行 1 次。runs/该ID 下保存分析、计划、solution.py、实际单元测试输出和 acceptance.json。生成代码测试覆盖正常列表、空列表、负数小数、非法输入。

真实工具连接只执行 Codex --version / exec --help；未执行模型调用。DSH 无可验证 CLI，真实 Harness-Codex 多模型协作未完成，详细原因见 README.md。Mock 不是在冒充真实 AI。
