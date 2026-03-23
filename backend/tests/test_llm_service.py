from app.services.llm import LLMService


def test_answer_should_fallback_to_structured_summary_when_model_returns_context_dump(monkeypatch):
    service = LLMService()
    context = [
        "[来源: expense-policy.md | score=0.91]\n一线城市住宿标准不超过 500 元 / 晚\n部门负责人完成业务真实性审核",
        "[来源: ops-weekly-report.md | score=0.88]\n本周平台日活用户较上周增长 12.6%\n新用户注册转化率从 18.2% 提升到 21.5%",
    ]
    raw_dump = "\n\n".join(context)

    monkeypatch.setattr(service, "_invoke_chat", lambda **_: raw_dump)

    answer = service.answer("请总结住宿标准和增长情况", context, route="summary")

    assert "基于检索到的知识片段" in answer
    assert "来源：" in answer
    assert answer != raw_dump
