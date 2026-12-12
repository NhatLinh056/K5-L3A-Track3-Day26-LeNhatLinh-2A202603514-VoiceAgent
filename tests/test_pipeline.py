"""Smoke test phần Pipecat: dựng service và context mà không cần mạng hay mic.

Fail ở đây thường do (1) đổi provider mà chưa cập nhật services.py, hoặc
(2) nâng version Pipecat làm đổi API.
"""

from __future__ import annotations

import pytest

from voice_agent.config import load_config
from voice_agent.prompts import build_system_prompt
from voice_agent.services import build_llm, build_stt, build_tts, build_vad
from voice_agent.tools import SEARCH_KNOWLEDGE, knowledge_tool_schema, make_knowledge_handler


def test_bot_module_imports():
    import voice_agent.bot as bot

    assert callable(bot.bot)


@pytest.mark.parametrize(
    ("overrides", "stt_cls", "llm_cls", "tts_cls"),
    [
        ({}, "OpenAISTTService", "OpenAILLMService", "OpenAIRealtimeTTSService"),
        (
            {
                "LLM_PROVIDER": "anthropic",
                "ANTHROPIC_API_KEY": "sk-ant-test",
                "STT_PROVIDER": "deepgram",
                "DEEPGRAM_API_KEY": "dg-test",
                "STT_MODEL": "",
                "TTS_PROVIDER": "cartesia",
                "CARTESIA_API_KEY": "ck-test",
                "TTS_MODEL": "",
                "TTS_VOICE": "71a7ad14-091c-4e8e-a314-022ece01c121",
            },
            "DeepgramSTTService",
            "AnthropicLLMService",
            "CartesiaTTSService",
        ),
    ],
)
def test_service_factory(base_env, overrides, stt_cls, llm_cls, tts_cls):
    cfg = load_config({**base_env, **overrides})
    cfg.validate()
    assert type(build_stt(cfg)).__name__ == stt_cls
    assert type(build_llm(cfg, build_system_prompt(cfg))).__name__ == llm_cls
    assert type(build_tts(cfg)).__name__ == tts_cls
    assert build_vad(cfg) is not None


def test_openai_compatible_base_url(base_env):
    cfg = load_config({**base_env, "LLM_BASE_URL": "http://localhost:11434/v1"})
    llm = build_llm(cfg, "x")
    assert "localhost:11434" in str(llm._client.base_url)


def test_tool_registers_on_llm(base_env):
    from voice_agent.knowledge import KnowledgeBase

    cfg = load_config(base_env)
    llm = build_llm(cfg, "x")
    kb = KnowledgeBase.from_file(cfg.knowledge_path)
    llm.register_function(SEARCH_KNOWLEDGE, make_knowledge_handler(kb, cfg))
    assert llm.has_function(SEARCH_KNOWLEDGE)
    assert knowledge_tool_schema().name == SEARCH_KNOWLEDGE


async def test_tool_handler_returns_result(base_env):
    from voice_agent.knowledge import KnowledgeBase

    cfg = load_config(base_env)
    kb = KnowledgeBase.from_file(cfg.knowledge_path)
    captured = {}

    class Params:
        arguments = {"query": "câu hỏi"}

        @staticmethod
        async def result_callback(result):
            captured.update(result)

    await make_knowledge_handler(kb, cfg)(Params())
    assert captured["found"] is True


def test_system_prompt_enforces_voice_and_grounding(base_env):
    prompt = build_system_prompt(load_config({**base_env, "AGENT_NAME": "Mai"}))
    assert "Mai" in prompt
    assert SEARCH_KNOWLEDGE in prompt
    assert "markdown" in prompt


def test_piper_tts_factory_offline(base_env, monkeypatch):
    import pipecat.services.piper.tts as piper_mod

    monkeypatch.setattr(piper_mod, "download_voice", lambda *args, **kwargs: None)
    monkeypatch.setattr(piper_mod.PiperVoice, "load", lambda *args, **kwargs: object())

    cfg_default = load_config(
        {**base_env, "TTS_PROVIDER": "piper", "TTS_VOICE": "marin", "TTS_SPEED": "1.25"}
    )
    tts_default = build_tts(cfg_default)
    assert type(tts_default).__name__ == "PiperTTSService"
    assert tts_default._settings.voice == "vi_VN-vais1000-medium"
    assert tts_default._settings.length_scale == pytest.approx(0.8)

    tts_custom = build_tts(
        load_config(
            {**base_env, "TTS_PROVIDER": "piper", "TTS_VOICE": "vi_VN-25hours_single-low"}
        )
    )
    assert tts_custom._settings.voice == "vi_VN-25hours_single-low"


def test_whisper_stt_factory_uses_cpu_int8(base_env, monkeypatch):
    from pipecat.services.whisper.stt import WhisperSTTService

    monkeypatch.setattr(WhisperSTTService, "_load", lambda self: None)
    cfg = load_config({**base_env, "STT_PROVIDER": "whisper", "STT_MODEL": "small"})
    stt = build_stt(cfg)
    assert type(stt).__name__ == "WhisperSTTService"
    assert stt._device == "cpu"
    assert stt._compute_type == "int8"
