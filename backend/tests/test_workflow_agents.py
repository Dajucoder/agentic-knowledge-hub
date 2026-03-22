from fastapi.testclient import TestClient

from app.agents.workflow import KnowledgeWorkflow
from app.main import app
from app.services.knowledge_base import KnowledgeBaseService


def test_workflow_should_expose_agent_descriptors():
    agents = KnowledgeWorkflow.describe_agents()
    keys = [item["key"] for item in agents]
    assert "supervisor_agent" in keys
    assert "understand_agent" in keys
    assert "retrieve_agent" in keys
    assert "validate_agent" in keys
    assert len(agents) >= 8


def test_workflow_should_classify_complex_question():
    workflow = KnowledgeWorkflow(KnowledgeBaseService())
    state = workflow.run(
        question="请对比报销流程和采购流程的审批区别，并总结关键风险点。",
        permission_scope="public",
        history=[],
    )
    assert state["route"] in {"comparison", "summary", "general", "retrieval", "workflow"}
    assert "follow_up_questions" in state
    assert "confidence" in state


def test_system_agents_endpoint_should_return_agent_list():
    client = TestClient(app)
    response = client.get("/api/v1/system/agents")
    assert response.status_code == 200
    payload = response.json()
    assert isinstance(payload, list)
    assert any(item["key"] == "answer_agent" for item in payload)


def test_feedback_endpoint_should_record_route_feedback():
    client = TestClient(app)
    response = client.post(
        "/api/v1/chat/feedback",
        json={
            "session_id": "demo-session",
            "question": "报销流程是什么？",
            "answer": "需要主管审批。",
            "route": "workflow",
            "score": 5,
            "comment": "回答准确",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "recorded"
    assert payload["feedback_count"] >= 1
