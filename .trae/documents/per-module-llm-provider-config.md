# 按模块配置不同厂商的大模型（前端可视化切换）

## Context

目前 `config/llm_config.py` 中厂商（volcano/bailian/zhipu…）是全局单选（`ACTIVE_LLM_PROVIDER`），所有模块共用一家。用户希望**每个功能模块（AI诊疗、画像生成、学期评价、定时提醒、通用问答）可以各自选择不同厂商+模型**，并直接在前端「大模型配置」页面修改。

现状基础：
- `ai_model_config` 表已按模块存 `current_model`，前端 [AiModelConfig.vue](file:///Users/yoin/bdsync/program/honghuanghou/frontend/src/views/moral/config/AiModelConfig.vue) 已有按厂商分组的级联选择器。
- 后端 [ai_model_config.py](file:///Users/yoin/bdsync/program/honghuanghou/lesson/models/datas_api/moral/ai_model_config.py) 已有 `get_current_model(module_name)`。
- [llm_config.py](file:///Users/yoin/bdsync/program/honghuanghou/lesson/config/llm_config.py) 有 `get_llm_client()`。

## 方案

核心思路：`ai_model_config` 表增加 `provider` 列；可用模型列表中每个厂商组声明其 provider；前端选择模型后，后端自动把所选厂商组对应的 provider 写入该模块；各业务调用点通过新函数 `get_module_llm_client(module_name)` 获取"该模块专属"的客户端。

### 1. config/llm_config.py — 支持按调用指定 provider

- `get_llm_client(timeout=None, provider=None, **kwargs)`：`provider` 为空时用 `ACTIVE_LLM_PROVIDER`。
- `get_llm_api_key()` / `get_llm_base_url()` 增加可选 `provider` 参数。

### 2. models/datas_api/moral/ai_model_config.py — 主体改动

- **表结构迁移**：模块加载时安全地为 `ai_model_config` 增加 `provider TEXT` 列（参照 [warning_config_api.py#L28](file:///Users/yoin/bdsync/program/honghuanghou/lesson/models/datas_api/moral/warning_config_api.py#L28) 的模式，用 PRAGMA/try-except 防重复执行）。
- **AVAILABLE_MODELS 结构调整**：每个厂商组声明 provider（`{"volcano": {"provider": "volcano", "models": [...]}, "千问(百炼)": {"provider": "bailian", ...}, "智谱": {"provider": "zhipu", ...}, "DeepSeek": {"provider": "deepseek", ...}}`）。千问/Kimi/MiniMax 模型托管在百炼 → provider 均为 `bailian`。
- **新增 `get_current_provider(module_name)`**：读 provider 列，空/异常时回退 `ACTIVE_LLM_PROVIDER`。
- **新增 `get_module_llm_client(module_name, timeout=None)`**：组合 `get_current_provider` + `get_llm_client`，业务调用点只需一行。
- **PUT /{module_name}**：从所选模型所属的厂商组自动解析 provider（校验模型在该组中），一并 UPDATE；`ModelConfigUpdate` 保持只收 `current_model`（前端无需改协议）。
- **GET /list**：SELECT 增加 provider 字段。
- `/init` 初始化语句不变（provider 默认空 → 走全局 ACTIVE 厂商）。

### 3. 业务调用点（5 处）— 改用 get_module_llm_client

- [profile.py](file:///Users/yoin/bdsync/program/honghuanghou/lesson/models/datas_api/moral/profile.py)：`get_module_llm_client('profile_generate', timeout=20)`
- [consultation_ai.py](file:///Users/yoin/bdsync/program/honghuanghou/lesson/models/datas_api/moral/consultation_ai.py)：`'ai_diagnosis'`, timeout=90
- [semester_evaluation.py](file:///Users/yoin/bdsync/program/honghuanghou/lesson/models/datas_api/moral/semester_evaluation.py)：`'semester_evaluation'`, timeout=60
- [api.py ZPAI.ai_remind_text](file:///Users/yoin/bdsync/program/honghuanghou/lesson/models/api.py)：`'remind_ai'`, timeout=60
- [api.py bailian_req](file:///Users/yoin/bdsync/program/honghuanghou/lesson/models/api.py)：`'bailian_general'`, timeout=120

### 4. 前端 AiModelConfig.vue

- 适配 `/models` 新结构（厂商组 → `{provider, models}`），级联选择器行为不变。
- 表格增加「当前厂商」列（provider → 中文名映射：volcano=火山/豆包 等）。
- 修改对话框：显示所选模型所属厂商；提交仍只传 `current_model`（provider 由后端解析）。

## 注意事项

- 现有 5 行配置的 provider 列初始为空 → 默认走 `ACTIVE_LLM_PROVIDER`（volcano）。各模块在前端改过一次模型后即写入各自 provider。
- 数据库为 SQLite，无需手工迁移脚本（模块加载时自动加列）。
- 新增 API 变更需按仓库约定确认 `api_permission_config` 中权限配置是否需要同步（本次仅扩展已有接口的响应字段与入参可选字段，路径/方法不变，预计无需新增权限项）。

## 验证

1. `python3 -m py_compile` 所有改动的后端文件。
2. 冒烟：启动后调用 `get_module_llm_client('ai_diagnosis')`，确认 base_url 随该模块 provider 变化；把某模块 provider 设为 bailian/zhipu 分别验证 base_url 与 api_key 切换正确。
3. 直接操作 SQLite 把某模块 provider 更新为 `bailian`，调用 `get_current_provider` 确认读取正确、空值回退 ACTIVE。
4. 前端：`npm run dev` 打开大模型配置页面，修改某模块模型 → 确认厂商列与数据库 provider 均更新。
