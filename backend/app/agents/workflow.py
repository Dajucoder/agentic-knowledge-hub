from __future__ import annotations

from typing import Any, TypedDict

from app.core.config import get_settings
from app.schemas.chat import Citation
from app.schemas.policy import AgentTrace
from app.services.feedback_store import FeedbackStore
from app.services.knowledge_base import KnowledgeBaseService
from app.services.llm import LLMService
from app.services.retrieval import EmbeddingService, HybridRetriever


class AgentState(TypedDict, total=False):
    question: str
    supervisor_reasoning: str
    route_hint: str
    search_mode: str
    route: str
    permission_scope: str | None
    history: list[dict]
    reasoning: str
    retrieval_query: str
    need_decomposition: bool
    need_rerank: bool
    decomposition: list[str]
    retrieved: list[dict]
    reranked: list[dict]
    answer: str
    confidence: float
    warning: str
    follow_up_questions: list[str]
    agent_trace: list[dict]


class KnowledgeWorkflow:
    def __init__(
        self,
        knowledge_base: KnowledgeBaseService,
        feedback_store: FeedbackStore | None = None,
    ) -> None:
        self.settings = get_settings()
        self.knowledge_base = knowledge_base
        self.embedding_service = EmbeddingService()
        self.retriever = HybridRetriever(self.embedding_service)
        self.feedback_store = feedback_store or FeedbackStore()
        self.llm = LLMService()
        self.graph = self._build_graph()

    def _build_graph(self):
        try:
            from langgraph.graph import END, START, StateGraph

            builder = StateGraph(AgentState)
            builder.add_node("supervisor", self._supervisor)
            builder.add_node("understand", self._understand)
            builder.add_node("decompose", self._decompose)
            builder.add_node("retrieve", self._retrieve)
            builder.add_node("rerank", self._rerank)
            builder.add_node("answer", self._answer)
            builder.add_node("validate", self._validate)
            builder.add_node("follow_up", self._follow_up)

            builder.add_edge(START, "supervisor")
            builder.add_edge("supervisor", "understand")
            builder.add_conditional_edges(
                "understand",
                self._route_after_understand,
                {
                    "decompose": "decompose",
                    "retrieve": "retrieve",
                },
            )
            builder.add_edge("decompose", "retrieve")
            builder.add_conditional_edges(
                "retrieve",
                self._route_after_retrieve,
                {
                    "rerank": "rerank",
                    "answer": "answer",
                },
            )
            builder.add_edge("rerank", "answer")
            builder.add_edge("answer", "validate")
            builder.add_edge("validate", "follow_up")
            builder.add_edge("follow_up", END)
            return builder.compile()
        except Exception:
            return None

    def run(self, question: str, permission_scope: str | None, history: list[dict]) -> AgentState:
        state: AgentState = {
            "question": question,
            "permission_scope": permission_scope,
            "history": history,
            "agent_trace": [],
        }
        if self.graph is not None:
            return self.graph.invoke(state)

        state.update(self._supervisor(state))
        state.update(self._understand(state))
        if state.get("need_decomposition"):
            state.update(self._decompose(state))
        state.update(self._retrieve(state))
        if state.get("need_rerank", True):
            state.update(self._rerank(state))
        else:
            state["reranked"] = state.get("retrieved", [])
        state.update(self._answer(state))
        state.update(self._validate(state))
        state.update(self._follow_up(state))
        return state

    @staticmethod
    def describe_agents() -> list[dict[str, Any]]:
        return [
            {
                "key": "supervisor_agent",
                "name": "总控 Supervisor Agent",
                "responsibility": "汇总用户问题、历史上下文和反馈策略，决定本轮路由提示、检索模式与执行编排。",
                "inputs": ["question", "history", "feedback_summary"],
                "outputs": ["route_hint", "search_mode", "use_decomposition", "use_rerank"],
            },
            {
                "key": "understand_agent",
                "name": "问题理解 Agent",
                "responsibility": "识别问题类型、抽取检索意图，决定是否需要问题拆解与重排。",
                "inputs": ["question", "history"],
                "outputs": ["route", "retrieval_query", "need_decomposition", "need_rerank"],
            },
            {
                "key": "decompose_agent",
                "name": "任务拆解 Agent",
                "responsibility": "把复杂问题拆成多个可检索的子问题，支撑对比型、流程型和复合问题处理。",
                "inputs": ["question", "route"],
                "outputs": ["decomposition"],
            },
            {
                "key": "retrieve_agent",
                "name": "检索 Agent",
                "responsibility": "执行向量召回与 BM25 混合检索，并结合权限域过滤返回候选片段。",
                "inputs": ["retrieval_query", "decomposition", "permission_scope"],
                "outputs": ["retrieved"],
            },
            {
                "key": "rerank_agent",
                "name": "重排 Agent",
                "responsibility": "对候选知识片段进行相关性精排，提升最终上下文质量。",
                "inputs": ["question", "retrieved"],
                "outputs": ["reranked"],
            },
            {
                "key": "answer_agent",
                "name": "答案生成 Agent",
                "responsibility": "严格依据检索结果生成结构化回答，降低幻觉并保留可解释性。",
                "inputs": ["question", "history", "route", "reranked"],
                "outputs": ["answer"],
            },
            {
                "key": "validate_agent",
                "name": "结果校验 Agent",
                "responsibility": "评估答案与证据是否一致，给出置信度和风险提示。",
                "inputs": ["question", "answer", "reranked"],
                "outputs": ["confidence", "warning"],
            },
            {
                "key": "follow_up_agent",
                "name": "追问建议 Agent",
                "responsibility": "基于当前问题和引用片段生成下一轮推荐追问，增强多轮会话体验。",
                "inputs": ["question", "reranked"],
                "outputs": ["follow_up_questions"],
            },
        ]

    def _route_after_understand(self, state: AgentState) -> str:
        if state.get("need_decomposition"):
            return "decompose"
        return "retrieve"

    def _route_after_retrieve(self, state: AgentState) -> str:
        if state.get("need_rerank", True) and len(state.get("retrieved", [])) > 1:
            return "rerank"
        return "answer"

    def _append_trace(self, state: AgentState, trace: AgentTrace) -> list[dict]:
        history = list(state.get("agent_trace", []))
        history.append(trace.model_dump())
        return history

    def _supervisor(self, state: AgentState) -> AgentState:
        feedback_summary = self.feedback_store.route_preferences()
        plan = self.llm.supervisor_plan(
            state["question"],
            history=state.get("history", []),
            feedback_summary=feedback_summary,
        )
        trace = AgentTrace(
            agent="supervisor_agent",
            label="总控调度",
            summary=(
                f"route_hint={plan.get('route_hint', 'general')} · "
                f"search_mode={plan.get('search_mode', 'hybrid')} · "
                f"decompose={plan.get('use_decomposition', False)}"
            ),
        )
        return {
            "route_hint": plan.get("route_hint", "general"),
            "search_mode": plan.get("search_mode", "hybrid"),
            "need_decomposition": bool(plan.get("use_decomposition", False)),
            "need_rerank": bool(plan.get("use_rerank", True)),
            "supervisor_reasoning": plan.get("reasoning", ""),
            "agent_trace": self._append_trace(state, trace),
        }

    def _understand(self, state: AgentState) -> AgentState:
        result = self.llm.classify_question(
            state["question"],
            history=state.get("history", []),
            route_hint=state.get("route_hint"),
        )
        trace = AgentTrace(
            agent="understand_agent",
            label="问题理解",
            summary=(
                f"route={result.get('route', 'general')} · "
                f"retrieval_query={result.get('retrieval_query', state['question'])[:36]}"
            ),
        )
        return {
            "route": result.get("route", "general"),
            "need_decomposition": bool(result.get("need_decomposition", False)),
            "need_rerank": bool(result.get("need_rerank", True)),
            "retrieval_query": result.get("retrieval_query", state["question"]),
            "reasoning": result.get("reasoning", ""),
            "agent_trace": self._append_trace(state, trace),
        }

    def _decompose(self, state: AgentState) -> AgentState:
        decomposition = self.llm.decompose_question(
            state["question"],
            route=state.get("route", "general"),
        )
        trace = AgentTrace(
            agent="decompose_agent",
            label="任务拆解",
            summary=" / ".join(decomposition[:3]) if decomposition else "未拆解，保持原问题检索",
        )
        if decomposition and len(decomposition) == 1 and decomposition[0] == state["question"]:
            return {
                "decomposition": [],
                "need_decomposition": False,
                "agent_trace": self._append_trace(state, trace),
            }
        return {"decomposition": decomposition, "agent_trace": self._append_trace(state, trace)}

    def _retrieve(self, state: AgentState) -> AgentState:
        queries = state.get("decomposition") or [state.get("retrieval_query", state["question"])]
        merged: dict[str, dict] = {}
        for query in queries:
            results = self.retriever.retrieve(
                query=query,
                chunks=self.knowledge_base.all_chunks(),
                permission_scope=state.get("permission_scope"),
                top_k=self.settings.top_k,
            )
            for item in results:
                existing = merged.get(item["chunk_id"])
                if existing is None or item["score"] > existing["score"]:
                    merged[item["chunk_id"]] = item
        retrieved = sorted(merged.values(), key=lambda item: item["score"], reverse=True)[: self.settings.top_k]
        trace = AgentTrace(
            agent="retrieve_agent",
            label="混合检索",
            summary=f"query_count={len(queries)} · recall={len(retrieved)} · mode={state.get('search_mode', 'hybrid')}",
        )
        return {"retrieved": retrieved, "agent_trace": self._append_trace(state, trace)}

    def _rerank(self, state: AgentState) -> AgentState:
        reranked = self.llm.rerank(state["question"], state.get("retrieved", []))
        trace = AgentTrace(
            agent="rerank_agent",
            label="结果重排",
            summary=f"input={len(state.get('retrieved', []))} · output={len(reranked)}",
        )
        return {"reranked": reranked, "agent_trace": self._append_trace(state, trace)}

    def _answer(self, state: AgentState) -> AgentState:
        snippets = [item["content"] for item in state.get("reranked") or state.get("retrieved", [])]
        answer = self.llm.answer(
            state["question"],
            snippets,
            history=state.get("history"),
            route=state.get("route", "general"),
        )
        trace = AgentTrace(
            agent="answer_agent",
            label="答案生成",
            summary=f"evidence={len(snippets)} · route={state.get('route', 'general')}",
        )
        return {"answer": answer, "agent_trace": self._append_trace(state, trace)}

    def _validate(self, state: AgentState) -> AgentState:
        ranked = state.get("reranked") or state.get("retrieved", [])
        validated = self.llm.validate_answer(
            state["question"],
            state.get("answer", ""),
            ranked,
        )
        trace = AgentTrace(
            agent="validate_agent",
            label="结果校验",
            summary=f"confidence={validated.get('confidence', 0.1)}",
        )
        return {
            "confidence": validated.get("confidence", 0.1),
            "warning": validated.get("warning", ""),
            "agent_trace": self._append_trace(state, trace),
        }

    def _follow_up(self, state: AgentState) -> AgentState:
        follow_up_questions = self.llm.suggest_follow_ups(
            state["question"],
            state.get("reranked") or state.get("retrieved", []),
        )
        trace = AgentTrace(
            agent="follow_up_agent",
            label="追问建议",
            summary=f"suggestions={len(follow_up_questions)}",
        )
        return {
            "follow_up_questions": follow_up_questions,
            "agent_trace": self._append_trace(state, trace),
        }

    def citations(self, state: AgentState) -> list[Citation]:
        items = []
        for candidate in state.get("reranked") or state.get("retrieved", []):
            items.append(Citation(**candidate))
        return items
