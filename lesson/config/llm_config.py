# -*- coding: utf-8 -*-
"""
大模型统一接入配置

项目中所有大模型调用（画像生成、AI诊疗、学期评价、定时提醒、通用问答等）
统一通过 get_llm_client() 获取 OpenAI 兼容客户端，不再在业务代码中硬编码
厂商 base_url 和 api_key。

切换厂商只需要三步：
1. 修改下方 ACTIVE_LLM_PROVIDER 为目标厂商
2. 在 config/token.yaml 中填好该厂商的 api_key（键名见 LLM_PROVIDERS 中 token_key）
3. 在前端「大模型配置」页面（或 ai_model_config 表）中把各模块的模型名
   更新为新厂商的可用模型
"""

import logging

from openai import OpenAI
from config.config import Config

logger = logging.getLogger(__name__)


# =============================================================================
# 厂商预设（均为 OpenAI 兼容接口）
# =============================================================================

LLM_PROVIDERS = {
    # 火山引擎方舟（兼容 OpenAI 接口协议；注意不要用 /api/v3，会产生额外费用）
    "volcano": {
        "base_url": "https://ark.cn-beijing.volces.com/api/plan/v3",
        "token_key": "volcano_token",
    },
    # 阿里云百炼
    "bailian": {
        "base_url": "https://coding.dashscope.aliyuncs.com/v1",
        "token_key": "bailian_token",
    },
    # 智谱开放平台（OpenAI 兼容端点）
    "zhipu": {
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "token_key": "zp_token",
    },
    # DeepSeek 官方
    "deepseek": {
        "base_url": "https://api.deepseek.com/v1",
        "token_key": "deepseek_token",
    },
    # Moonshot / Kimi 官方
    "moonshot": {
        "base_url": "https://api.moonshot.cn/v1",
        "token_key": "moonshot_token",
    },
}


# =============================================================================
# 模型预设（前端「大模型配置」下拉列表的候选模型）
# 每个厂商组的 provider 键对应上方 LLM_PROVIDERS 的键；模型名需与厂商平台一致
# =============================================================================

AVAILABLE_MODELS = {
    "火山(豆包)": {
        "provider": "volcano",
        "models": [
            {"name": "glm-5.3-flash", "capabilities": ["文本生成", "深度思考"]},
            {"name": "deepseek-v4.1-flash", "capabilities": ["文本生成", "快速响应", "深度思考"]},
            {"name": "kimi-k2.8-preview", "capabilities": ["文本生成", "深度思考", "视觉理解"]},
            {"name": "glm-5.4", "capabilities": ["文本生成"]},
            {"name": "doubao-seed-2.1-lite", "capabilities": ["文本生成", "深度思考", "视频生成"]},
        ],
    },
    "千问(百炼)": {
        "provider": "bailian",
        "models": [
            {"name": "qwen3.6-plus", "capabilities": ["文本生成", "深度思考", "视觉理解"]},
            {"name": "qwen3.5-plus", "capabilities": ["文本生成", "深度思考", "视觉理解"]},
            {"name": "qwen3-max-2026-01-23", "capabilities": ["文本生成", "深度思考"]},
            {"name": "qwen3-coder-next", "capabilities": ["文本生成"]},
            {"name": "qwen3-coder-plus", "capabilities": ["文本生成"]},
            {"name": "kimi-k2.5", "capabilities": ["文本生成", "深度思考", "视觉理解"]},
            {"name": "MiniMax-M2.5", "capabilities": ["文本生成", "深度思考"]},
        ],
    },
    "智谱": {
        "provider": "zhipu",
        "models": [
            {"name": "glm-4.7-flash", "capabilities": ["文本生成", "快速响应"]},
            {"name": "glm-5.3-flash", "capabilities": ["文本生成", "深度思考"]},
            {"name": "glm-5.3", "capabilities": ["文本生成", "深度思考"]},
        ],
    },
    "DeepSeek": {
        "provider": "deepseek",
        "models": [
            {"name": "deepseek-v4-pro", "capabilities": ["文本生成", "深度思考", "视觉理解"]},
            {"name": "deepseek-v4-flash", "capabilities": ["文本生成", "快速响应"]},
        ],
    },
}


# =============================================================================
# ★ 切换厂商只需要改这里 ★
# =============================================================================

ACTIVE_LLM_PROVIDER = "volcano"


def get_llm_base_url(provider: str = "") -> str:
    """获取指定厂商的 base_url，不传则使用 ACTIVE_LLM_PROVIDER"""
    provider = provider or ACTIVE_LLM_PROVIDER
    info = LLM_PROVIDERS.get(provider)
    if not info:
        raise ValueError(f"未知的 LLM 厂商: {provider}，可选: {list(LLM_PROVIDERS)}")
    return info["base_url"]


def get_llm_api_key(provider: str = "") -> str:
    """从 token.yaml 读取指定厂商的 api_key，不传则使用 ACTIVE_LLM_PROVIDER"""
    provider = provider or ACTIVE_LLM_PROVIDER
    info = LLM_PROVIDERS.get(provider)
    if not info:
        raise ValueError(f"未知的 LLM 厂商: {provider}，可选: {list(LLM_PROVIDERS)}")
    api_key = Config().get_config(info["token_key"], "token.yaml")
    if not api_key:
        logger.error(f"LLM 厂商 {provider} 的 api_key 未配置，请在 token.yaml 中填写 {info['token_key']}")
    return api_key


def get_llm_client(timeout=None, provider: str = "", **kwargs) -> OpenAI:
    """
    获取统一的大模型客户端（OpenAI 兼容）

    所有业务模块一律通过本函数获取 client，厂商信息集中在本模块维护。
    provider 为空时使用全局 ACTIVE_LLM_PROVIDER；不同模块可传入各自配置的厂商。

    Args:
        timeout: 请求超时时间（秒），不同业务可传入不同超时
        provider: 指定厂商（LLM_PROVIDERS 中的键），为空则用 ACTIVE_LLM_PROVIDER
        **kwargs: 透传给 OpenAI 客户端的其他参数

    Returns:
        配置好 api_key 与 base_url 的 OpenAI 客户端
    """
    return OpenAI(
        api_key=get_llm_api_key(provider),
        base_url=get_llm_base_url(provider),
        timeout=timeout,
        **kwargs,
    )
