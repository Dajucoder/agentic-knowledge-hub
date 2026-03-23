from __future__ import annotations

from collections.abc import Callable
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
    permission_scope: str | None
    history: list[dict]
    agent_trace: list[dict]
    route_hint: str
    search_mode: str
    route: str
    reasoning: str
    supervisor_reasoning: str
    retrieval_query: str
    query_history: list[str]
    current_queries: list[str]
    plan_steps: list[str]
    success_criteria: list[str]
    focus: str
    need_decomposition: bool
    need_rerank: bool
    decomposition: list[str]
    retrieved: list[dict]
    reranked: list[dict]
    evidence_sufficient: bool
    evidence_gaps: list[str]
    evidence_rationale: str
    should_rewrite_query: bool
    critique_action: str
    critique_focus: list[str]
    critique_reasoning: str
    retrieval_round: int
    critique_round: int
    answer: str
    confidence: float
    warning: str
    follow_up_questions: list[str]
    progress_callback: Callable[[dict[str, Any]], None]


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
        self.max_retrieval_rounds = 3
        self.max_critique_rounds = 2
        self.graph = self._build_graph()

    def _build_graph(self):
        try:
            from langgraph.graph import END, START, StateGraph

            builder = StateGraph(AgentState)
            builder.add_node("supervisor", self._supervisor)
            builder.add_node("understand", self._understand)
            builder.add_node("plan", self._plan)
            builder.add_node("decompose", self._decompose)
            builder.add_node("retrieve", self._retrieve)
            builder.add_node("reflect_retrieval", self._reflect_retrieval)
            builder.add_node("rewrite_query", self._rewrite_query)
            builder.add_node("rerank", self._rerank)
            builder.add_node("answer", self._answer)
            builder.add_node("critique", self._critique)
            builder.add_node("validate", self._validate)
            builder.add_node("follow_up", self._follow_up)

            builder.add_edge(START, "supervisor")
            builder.add_edge("supervisor", "understand")
            builder.add_edge("understand", "plan")
            builder.add_conditional_edges(
                "plan",
                self._route_after_plan,
                {
                    "decompose": "decompose",
                    "retrieve": "retrieve",
                },
            )
            builder.add_edge("decompose", "retrieve")
            builder.add_edge("retrieve", "reflect_retrieval")
            builder.add_conditional_edges(
                "reflect_retrieval",
                self._route_after_reflection,
                {
                    "rewrite_query": "rewrite_query",
                    "rerank": "rerank",
                    "answer": "answer",
                },
            )
            builder.add_edge("rewrite_query", "retrieve")
            builder.add_edge("rerank", "answer")
            builder.add_edge("answer", "critique")
            builder.add_conditional_edges(
                "critique",
                self._route_after_critique,
                {
                    "rewrite_query": "rewrite_query",
                    "answer": "answer",
                    "validate": "validate",
                },
            )
            builder.add_edge("validate", "follow_up")
            builder.add_edge("follow_up", END)
            return builder.compile()
        except Exception:
            return None

    def run(
        self,
        question: str,
        permission_scope: str | None,
        history: list[dict],
        progress_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> AgentState:
        state: AgentState = {
            "question": question,
            "permission_scope": permission_scope,
            "history": history,
            "agent_trace": [],
            "query_history": [],
            "retrieval_round": 0,
            "critique_round": 0,
            "current_queries": [],
            "progress_callback": progress_callback,
        }
        if self.graph is not None:
            return self.graph.invoke(state)

        state.update(self._supervisor(state))
        state.update(self._understand(state))
        state.update(self._plan(state))
        if state.get("need_decomposition"):
            state.update(self._decompose(state))

        while True:
            state.update(self._retrieve(state))
            state.update(self._reflect_retrieval(state))
            if not state.get("should_rewrite_query") or state.get("retrieval_round", 0) >= self.max_retrieval_rounds:
                break
            state.update(self._rewrite_query(state))

        if state.get("need_rerank", True) and len(state.get("retrieved", [])) > 1:
            state.update(self._rerank(state))
        else:
            state["reranked"] = state.get("retrieved", [])

        while True:
            state.update(self._answer(state))
            state.update(self._critique(state))
            action = state.get("critique_action", "validate")
            if action == "rewrite_query" and state.get("retrieval_round", 0) < self.max_retrieval_rounds:
                state.update(self._rewrite_query(state))
                state.update(self._retrieve(state))
                state.update(self._reflect_retrieval(state))
                if state.get("need_rerank", True) and len(state.get("retrieved", [])) > 1:
                    state.update(self._rerank(state))
                continue
            if action == "answer" and state.get("critique_round", 0) < self.max_critique_rounds:
                continue
            break

        state.update(self._validate(state))
        state.update(self._follow_up(state))
        return state

    @staticmethod
    def describe_agents() -> list[dict[str, Any]]:
        return [
            {
                "key": "supervisor_agent",
                "name": "总控 Supervisor Agent",
                "responsibility": "读取问题、上下文与反馈偏好，制定本轮执行总策略和搜索模式。",
                "inputs": ["question", "history", "feedback_summary"],
                "outputs": ["route_hint", "search_mode", "use_decomposition", "use_rerank"],
            },
            {
                "key": "understand_agent",
                "name": "问题理解 Agent",
                "responsibility": "识别问题类型、问题意图和检索关键词，决定是否需要拆解。",
                "inputs": ["question", "history", "route_hint"],
                "outputs": ["route", "retrieval_query", "need_decomposition"],
            },
            {
                "key": "planning_agent",
                "name": "执行规划 Agent",
                "responsibility": "把当前问答整理成计划步骤和成功标准，供后续节点共享。",
                "inputs": ["question", "route"],
                "outputs": ["plan_steps", "success_criteria", "focus"],
            },
            {
                "key": "decompose_agent",
                "name": "任务拆解 Agent",
                "responsibility": "拆解复杂问题，形成可检索的子问题序列。",
                "inputs": ["question", "route"],
                "outputs": ["decomposition"],
            },
            {
                "key": "retrieve_agent",
                "name": "检索 Agent",
                "responsibility": "执行多轮混合检索，融合向量召回与关键词召回。",
                "inputs": ["current_queries", "permission_scope"],
                "outputs": ["retrieved"],
            },
            {
                "key": "evidence_review_agent",
                "name": "证据反思 Agent",
                "responsibility": "评估当前证据是否充分，决定直接生成还是继续补检索。",
                "inputs": ["question", "retrieved", "query_history"],
                "outputs": ["evidence_sufficient", "missing_aspects", "rewrite_query"],
            },
            {
                "key": "query_rewrite_agent",
                "name": "查询重写 Agent",
                "responsibility": "在证据不足时改写检索查询，形成下一轮召回目标。",
                "inputs": ["question", "missing_aspects", "query_history"],
                "outputs": ["current_queries"],
            },
            {
                "key": "rerank_agent",
                "name": "重排 Agent",
                "responsibility": "对召回片段进行精排，压缩为更高质量的上下文。",
                "inputs": ["question", "retrieved"],
                "outputs": ["reranked"],
            },
            {
                "key": "answer_agent",
                "name": "答案生成 Agent",
                "responsibility": "基于规划和证据生成结构化答案。",
                "inputs": ["question", "plan_steps", "reranked"],
                "outputs": ["answer"],
            },
            {
                "key": "critique_agent",
                "name": "答案审稿 Agent",
                "responsibility": "审查答案是否需要补检索或再润色，驱动回答环路。",
                "inputs": ["question", "answer", "reranked"],
                "outputs": ["action", "focus", "reasoning"],
            },
            {
                "key": "validate_agent",
                "name": "结果校验 Agent",
                "responsibility": "给出置信度和风险提示，补充最终治理判断。",
                "inputs": ["question", "answer", "reranked"],
                "outputs": ["confidence", "warning"],
            },
            {
                "key": "follow_up_agent",
                "name": "追问建议 Agent",
                "responsibility": "基于当前结论和引用文档生成自然追问。",
                "inputs": ["question", "reranked"],
                "outputs": ["follow_up_questions"],
            },
        ]

    def _append_trace(self, state: AgentState, trace: AgentTrace) -> list[dict]:
        history = list(state.get("agent_trace", []))
        history.append(trace.model_dump())
        self._publish_progress(state, history)
        return history

    def _publish_progress(self, state: AgentState, agent_trace: list[dict]) -> None:
        callback = state.get("progress_callback")
        if not callable(callback):
            return
        callback(
            {
                "status": "running",
                "question": state.get("question", ""),
                "answer": state.get("answer", ""),
                "confidence": state.get("confidence", 0),
                "citations": [item.model_dump() for item in self.citations(state)],
                "route": state.get("route", state.get("route_hint", "processing")),
                "used_history": len(state.get("history", [])),
                "warning": state.get("warning", ""),
                "follow_up_questions": state.get("follow_up_questions", []),
                "agent_trace": agent_trace,
            }
        )

    def _route_after_plan(self, state: AgentState) -> str:
        if state.get("need_decomposition"):
            return "decompose"
        return "retrieve"

    def _route_after_reflection(self, state: AgentState) -> str:
        if state.get("should_rewrite_query") and state.get("retrieval_round", 0) < self.max_retrieval_rounds:
            return "rewrite_query"
        if state.get("need_rerank", True) and len(state.get("retrieved", [])) > 1:
            return "rerank"
        return "answer"

    def _route_after_critique(self, state: AgentState) -> str:
        action = state.get("critique_action", "validate")
        if action == "rewrite_query" and state.get("retrieval_round", 0) < self.max_retrieval_rounds:
            return "rewrite_query"
        if action == "answer" and state.get("critique_round", 0) < self.max_critique_rounds:
            return "answer"
        return "validate"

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
            summary=f"route_hint={plan.get('route_hint', 'general')} · search_mode={plan.get('search_mode', 'hybrid')}",
            lane="orchestration",
            inputs=["question", "history", "feedback_summary"],
            outputs=["route_hint", "search_mode", "use_decomposition", "use_rerank"],
            details=[plan.get("reasoning", "未返回额外说明")],
            metrics={
                "feedback_routes": len(feedback_summary),
                "use_decomposition": bool(plan.get("use_decomposition", False)),
                "use_rerank": bool(plan.get("use_rerank", True)),
            },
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
            summary=f"route={result.get('route', 'general')} · retrieval_query={result.get('retrieval_query', state['question'])[:36]}",
            lane="reasoning",
            inputs=["question", "history", "route_hint"],
            outputs=["route", "retrieval_query", "need_decomposition", "need_rerank"],
            details=[result.get("reasoning", "未返回额外说明")],
            metrics={
                "need_decomposition": bool(result.get("need_decomposition", False)),
                "need_rerank": bool(result.get("need_rerank", True)),
            },
        )
        return {
            "route": result.get("route", "general"),
            "need_decomposition": bool(result.get("need_decomposition", False)),
            "need_rerank": bool(result.get("need_rerank", True)),
            "retrieval_query": result.get("retrieval_query", state["question"]),
            "reasoning": result.get("reasoning", ""),
            "agent_trace": self._append_trace(state, trace),
        }

    def _plan(self, state: AgentState) -> AgentState:
        plan = self.llm.plan_execution(
            state["question"],
            route=state.get("route", "general"),
            history=state.get("history", []),
        )
        trace = AgentTrace(
            agent="planning_agent",
            label="执行规划",
            summary=" / ".join(plan.get("steps", [])[:3]) or "已生成执行计划",
            lane="orchestration",
            inputs=["question", "route"],
            outputs=["plan_steps", "success_criteria", "focus"],
            details=plan.get("success_criteria", [])[:3],
            metrics={"step_count": len(plan.get("steps", []))},
        )
        return {
            "plan_steps": plan.get("steps", []),
            "success_criteria": plan.get("success_criteria", []),
            "focus": plan.get("focus", ""),
            "current_queries": [state.get("retrieval_query", state["question"])],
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
            lane="reasoning",
            inputs=["question", "route"],
            outputs=["decomposition"],
            details=decomposition[:4],
            metrics={"sub_question_count": len(decomposition)},
        )
        if decomposition and len(decomposition) == 1 and decomposition[0] == state["question"]:
            return {
                "decomposition": [],
                "need_decomposition": False,
                "agent_trace": self._append_trace(state, trace),
            }
        return {
            "decomposition": decomposition,
            "current_queries": decomposition or state.get("current_queries", []),
            "agent_trace": self._append_trace(state, trace),
        }

    def _retrieve(self, state: AgentState) -> AgentState:
        queries = state.get("current_queries") or state.get("decomposition") or [state.get("retrieval_query", state["question"])]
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
        query_history = list(state.get("query_history", []))
        for query in queries:
            if query not in query_history:
                query_history.append(query)
        retrieval_round = int(state.get("retrieval_round", 0)) + 1
        trace = AgentTrace(
            agent="retrieve_agent",
            label="混合检索",
            summary=f"round={retrieval_round} · query_count={len(queries)} · recall={len(retrieved)}",
            lane="retrieval",
            iteration=retrieval_round,
            inputs=["current_queries", "permission_scope"],
            outputs=["retrieved"],
            details=queries[:3],
            metrics={
                "query_count": len(queries),
                "recalled_chunks": len(retrieved),
                "top_score": round(float(retrieved[0]["score"]), 4) if retrieved else 0,
            },
        )
        return {
            "retrieved": retrieved,
            "query_history": query_history,
            "retrieval_round": retrieval_round,
            "agent_trace": self._append_trace(state, trace),
        }

    def _reflect_retrieval(self, state: AgentState) -> AgentState:
        reflection = self.llm.assess_retrieval(
            state["question"],
            route=state.get("route", "general"),
            retrieved=state.get("retrieved", []),
            previous_queries=state.get("query_history", []),
            retrieval_round=state.get("retrieval_round", 1),
        )
        should_rewrite = bool(reflection.get("rewrite_query", False)) and not bool(reflection.get("sufficient", False))
        if state.get("retrieval_round", 0) >= self.max_retrieval_rounds:
            should_rewrite = False
        trace = AgentTrace(
            agent="evidence_review_agent",
            label="证据反思",
            summary=f"sufficient={bool(reflection.get('sufficient', False))} · rewrite={should_rewrite}",
            lane="retrieval",
            iteration=state.get("retrieval_round", 1),
            inputs=["question", "retrieved", "query_history"],
            outputs=["evidence_sufficient", "missing_aspects", "rewrite_query"],
            details=reflection.get("missing_aspects", [])[:3] or [reflection.get("rationale", "当前证据可继续使用")],
            metrics={
                "retrieval_round": state.get("retrieval_round", 1),
                "evidence_count": len(state.get("retrieved", [])),
            },
        )
        return {
            "evidence_sufficient": bool(reflection.get("sufficient", False)),
            "evidence_gaps": reflection.get("missing_aspects", []),
            "evidence_rationale": reflection.get("rationale", ""),
            "should_rewrite_query": should_rewrite,
            "agent_trace": self._append_trace(state, trace),
        }

    def _rewrite_query(self, state: AgentState) -> AgentState:
        queries = self.llm.rewrite_queries(
            state["question"],
            route=state.get("route", "general"),
            missing_aspects=state.get("evidence_gaps", []),
            previous_queries=state.get("query_history", []),
        )
        trace = AgentTrace(
            agent="query_rewrite_agent",
            label="查询重写",
            summary=" / ".join(queries[:2]) if queries else "未生成新查询，保持原检索",
            lane="retrieval",
            iteration=int(state.get("retrieval_round", 0)) + 1,
            inputs=["question", "missing_aspects", "query_history"],
            outputs=["current_queries"],
            details=state.get("evidence_gaps", [])[:3],
            metrics={"rewrite_count": len(queries)},
        )
        return {
            "current_queries": queries,
            "should_rewrite_query": False,
            "agent_trace": self._append_trace(state, trace),
        }

    def _rerank(self, state: AgentState) -> AgentState:
        reranked = self.llm.rerank(state["question"], state.get("retrieved", []))
        trace = AgentTrace(
            agent="rerank_agent",
            label="结果重排",
            summary=f"input={len(state.get('retrieved', []))} · output={len(reranked)}",
            lane="retrieval",
            inputs=["question", "retrieved"],
            outputs=["reranked"],
            metrics={
                "input_count": len(state.get("retrieved", [])),
                "output_count": len(reranked),
            },
        )
        return {"reranked": reranked, "agent_trace": self._append_trace(state, trace)}

    def _answer(self, state: AgentState) -> AgentState:
        snippets = [
            f"[来源: {item['document_name']} | score={float(item.get('score', 0)):.2f}]\n{item['content']}"
            for item in state.get("reranked") or state.get("retrieved", [])
        ]
        answer = self.llm.answer(
            state["question"],
            snippets,
            history=state.get("history"),
            route=state.get("route", "general"),
            plan=list(state.get("plan_steps", [])) + list(state.get("critique_focus", [])),
        )
        trace = AgentTrace(
            agent="answer_agent",
            label="答案生成",
            summary=f"evidence={len(snippets)} · route={state.get('route', 'general')}",
            lane="generation",
            iteration=int(state.get("critique_round", 0)) + 1,
            inputs=["question", "plan_steps", "reranked"],
            outputs=["answer"],
            details=(state.get("plan_steps", []) + state.get("critique_focus", []))[:4],
            metrics={"answer_length": len(answer), "evidence_count": len(snippets)},
        )
        return {"answer": answer, "agent_trace": self._append_trace(state, trace)}

    def _critique(self, state: AgentState) -> AgentState:
        critique_round = int(state.get("critique_round", 0)) + 1
        critique = self.llm.critique_answer(
            state["question"],
            route=state.get("route", "general"),
            answer=state.get("answer", ""),
            citations=state.get("reranked") or state.get("retrieved", []),
            critique_round=critique_round - 1,
        )
        action = critique.get("action", "approve")
        mapped_action = "validate"
        if action == "retrieve_more" and state.get("retrieval_round", 0) < self.max_retrieval_rounds:
            mapped_action = "rewrite_query"
        elif action == "revise_answer" and critique_round < self.max_critique_rounds:
            mapped_action = "answer"
        trace = AgentTrace(
            agent="critique_agent",
            label="答案审稿",
            summary=f"action={action} · next={mapped_action}",
            lane="governance",
            iteration=critique_round,
            inputs=["question", "answer", "reranked"],
            outputs=["action", "focus", "reasoning"],
            details=critique.get("focus", [])[:3] or [critique.get("reasoning", "答案可进入校验阶段")],
            metrics={
                "critique_round": critique_round,
                "retrieval_round": state.get("retrieval_round", 0),
            },
        )
        return {
            "critique_round": critique_round,
            "critique_action": mapped_action,
            "critique_focus": critique.get("focus", []),
            "critique_reasoning": critique.get("reasoning", ""),
            "evidence_gaps": critique.get("focus", state.get("evidence_gaps", [])),
            "agent_trace": self._append_trace(state, trace),
        }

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
            lane="governance",
            inputs=["question", "answer", "reranked"],
            outputs=["confidence", "warning"],
            details=[validated.get("warning", "回答通过证据一致性校验") or "回答通过证据一致性校验"],
            metrics={"confidence": validated.get("confidence", 0.1)},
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
            lane="generation",
            inputs=["question", "reranked"],
            outputs=["follow_up_questions"],
            details=follow_up_questions[:3],
            metrics={"suggestion_count": len(follow_up_questions)},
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
