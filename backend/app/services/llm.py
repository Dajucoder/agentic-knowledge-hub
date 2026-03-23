from __future__ import annotations

import base64
import json
import re
from typing import Any, Iterable

from app.core.config import get_settings


class LLMService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.remote_enabled = True

    def _json_text(self, value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, default=str)

    def _build_client(self):
        if not self.settings.openai_api_key or not self.remote_enabled:
            return None
        try:
            from openai import OpenAI

            return OpenAI(
                api_key=self.settings.openai_api_key,
                base_url=self.settings.openai_base_url,
                timeout=self.settings.llm_timeout_seconds,
                max_retries=0,
            )
        except Exception:
            self.remote_enabled = False
            return None

    def _invoke_chat(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float | None = None,
        model: str | None = None,
    ) -> str:
        client = self._build_client()
        if client is None:
            return ""
        try:
            from langchain_core.output_parsers import StrOutputParser
            from langchain_core.prompts import ChatPromptTemplate
            from langchain_core.runnables import RunnableLambda
        except Exception:
            try:
                response = client.chat.completions.create(
                    model=model or self.settings.llm_model,
                    temperature=self.settings.answer_temperature if temperature is None else temperature,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                )
                return response.choices[0].message.content or ""
            except Exception:
                self.remote_enabled = False
                return ""

        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", "{system_prompt}"),
                ("user", "{user_prompt}"),
            ]
        )

        def _call_model(payload: Any) -> str:
            messages = []
            for message in payload.to_messages():
                content = message.content
                if isinstance(content, list):
                    normalized_parts = []
                    for item in content:
                        if isinstance(item, dict) and item.get("type") == "text":
                            normalized_parts.append(item.get("text", ""))
                    content = "\n".join(part for part in normalized_parts if part)
                messages.append({"role": message.type, "content": str(content)})

            try:
                response = client.chat.completions.create(
                    model=model or self.settings.llm_model,
                    temperature=self.settings.answer_temperature if temperature is None else temperature,
                    messages=messages,
                )
                return response.choices[0].message.content or ""
            except Exception:
                self.remote_enabled = False
                return ""

        chain = prompt | RunnableLambda(_call_model) | StrOutputParser()
        return chain.invoke({"system_prompt": system_prompt, "user_prompt": user_prompt})

    def _normalize_json_text(self, raw: str) -> str:
        text = raw.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            if len(lines) >= 3:
                text = "\n".join(lines[1:-1]).strip()
        return text

    def _parse_json(self, raw: str) -> dict[str, Any] | None:
        try:
            return json.loads(self._normalize_json_text(raw))
        except Exception:
            return None

    def _normalize_answer_text(self, text: str) -> str:
        return re.sub(r"\s+", " ", text).strip().lower()

    def _looks_like_context_dump(self, answer: str, context_blocks: list[str]) -> bool:
        normalized_answer = self._normalize_answer_text(answer)
        if not normalized_answer:
            return True
        normalized_context = self._normalize_answer_text(" ".join(context_blocks))
        if not normalized_context:
            return False
        if normalized_answer in normalized_context and len(normalized_answer) >= 120:
            return True
        if normalized_context in normalized_answer and len(normalized_context) >= 120:
            return True
        if len(normalized_answer) >= int(len(normalized_context) * 0.78):
            overlap = sum(1 for block in context_blocks if self._normalize_answer_text(block[:120]) in normalized_answer)
            if overlap >= max(2, min(4, len(context_blocks))):
                return True
        return False

    def _extractive_answer(self, question: str, context_blocks: list[str], route: str) -> str:
        document_names: list[str] = []
        evidence: list[str] = []
        seen: set[str] = set()

        for block in context_blocks:
            lines = [line.strip(" -") for line in block.splitlines() if line.strip()]
            for line in lines:
                if line.startswith("[来源:") and "]" in line:
                    name = line.split("]", 1)[0].replace("[来源:", "").strip()
                    if name and name not in document_names:
                        document_names.append(name)
                    continue
                normalized = self._normalize_answer_text(line)
                if len(normalized) < 12 or normalized in seen:
                    continue
                seen.add(normalized)
                evidence.append(line)
                if len(evidence) >= 5:
                    break
            if len(evidence) >= 5:
                break

        intro = {
            "comparison": "基于检索到的知识片段，先给出差异结论：",
            "workflow": "基于检索到的知识片段，流程可以整理为：",
            "summary": "基于检索到的知识片段，核心结论如下：",
            "retrieval": "基于检索到的知识片段，可确认的信息如下：",
        }.get(route, "基于检索到的知识片段，整理后的回答如下：")
        evidence_lines = evidence[:4] or ["当前已检索到相关片段，但可直接归纳的信息较少。"]
        source_text = "、".join(document_names[:3]) if document_names else "当前命中的知识文档"
        lines = [intro]
        lines.extend(f"{index + 1}. {item}" for index, item in enumerate(evidence_lines))
        lines.append(f"来源：{source_text}。如需我继续细化，可按制度条款、产品模块或风险点继续展开。")
        return "\n".join(lines)

    def _route_fallback(self, question: str) -> dict[str, Any]:
        route = "general"
        need_decomposition = False
        if any(token in question for token in ["对比", "区别", "差异"]):
            route = "comparison"
        elif any(token in question for token in ["步骤", "流程", "怎么做", "如何操作"]):
            route = "workflow"
        elif any(token in question for token in ["总结", "概括", "汇总"]):
            route = "summary"
        if any(token in question for token in ["以及", "分别", "同时", "先", "再", "并且", "并总结", "并说明"]):
            need_decomposition = True
        if sum(token in question for token in ["对比", "区别", "差异", "总结", "概括", "流程", "步骤"]) >= 2:
            need_decomposition = True
        return {
            "route": route,
            "need_decomposition": need_decomposition,
            "need_rerank": True,
            "retrieval_query": question,
            "reasoning": "fallback",
        }

    def supervisor_plan(
        self,
        question: str,
        history: list[dict] | None = None,
        feedback_summary: dict[str, dict] | None = None,
    ) -> dict[str, Any]:
        history = history or []
        feedback_summary = feedback_summary or {}
        raw = self._invoke_chat(
            system_prompt=(
                "你是总控 Supervisor Agent。请根据用户问题、历史上下文和历史反馈偏好，"
                "决定本轮问答策略。必须输出 JSON，字段包含 route_hint、use_decomposition、"
                "use_rerank、search_mode、reasoning。search_mode 只能是 hybrid/vector/keyword。"
            ),
            user_prompt=(
                f"历史对话：\n"
                + "\n".join(
                    f"{item.get('role', 'user')}: {item.get('content', '')}"
                    for item in history[-self.settings.max_history_messages :]
                )
                + "\n\n"
                + f"用户问题：{question}\n\n"
                + f"反馈偏好：{self._json_text(feedback_summary)}\n\n"
                + "请只输出 JSON。"
            ),
            temperature=0,
        )
        payload = self._parse_json(raw)
        fallback = self._route_fallback(question)
        route_hint = str(payload.get("route_hint") if payload else fallback["route"])
        route_stats = feedback_summary.get(route_hint, {})
        if route_stats.get("feedback_count", 0) >= 3 and route_stats.get("avg_score", 0) >= 4.3:
            route_hint = route_hint
        elif route_stats.get("feedback_count", 0) >= 3 and route_stats.get("avg_score", 0) <= 2.5:
            route_hint = fallback["route"]
        return {
            "route_hint": route_hint,
            "use_decomposition": bool(
                payload.get("use_decomposition", fallback["need_decomposition"]) if payload else fallback["need_decomposition"]
            ),
            "use_rerank": bool(payload.get("use_rerank", True) if payload else True),
            "search_mode": str(payload.get("search_mode", "hybrid") if payload else "hybrid"),
            "reasoning": str(payload.get("reasoning", "fallback-supervisor") if payload else "fallback-supervisor"),
        }

    def classify_question(
        self,
        question: str,
        history: list[dict] | None = None,
        route_hint: str | None = None,
    ) -> dict[str, Any]:
        history = history or []
        history_text = "\n".join(
            f"{item.get('role', 'user')}: {item.get('content', '')}"
            for item in history[-self.settings.max_history_messages :]
        )
        raw = self._invoke_chat(
            system_prompt=(
                "你是问题理解 Agent。请识别问题类型，并判断是否需要问题拆解、是否需要重排。"
                "必须输出 JSON，字段包含 route、need_decomposition、need_rerank、retrieval_query、reasoning。"
                "route 只能是 general/comparison/workflow/summary/retrieval。"
            ),
            user_prompt=(
                f"对话历史：\n{history_text or '无'}\n\n"
                f"总控路由提示：{route_hint or '无'}\n\n"
                f"当前问题：{question}\n\n"
                "请只输出 JSON。"
            ),
            temperature=0,
        )
        payload = self._parse_json(raw)
        if not payload:
            return self._route_fallback(question)
        fallback = self._route_fallback(question)
        return {
            "route": payload.get("route") or route_hint or fallback["route"],
            "need_decomposition": bool(payload.get("need_decomposition", fallback["need_decomposition"])),
            "need_rerank": bool(payload.get("need_rerank", True)),
            "retrieval_query": str(payload.get("retrieval_query") or question),
            "reasoning": str(payload.get("reasoning") or fallback["reasoning"]),
        }

    def decompose_question(self, question: str, route: str) -> list[str]:
        raw = self._invoke_chat(
            system_prompt=(
                "你是任务拆解 Agent。请把复杂企业问答拆成 2 到 4 个可检索的子问题。"
                "必须输出 JSON，格式为 {\"sub_questions\": [\"...\"]}。"
            ),
            user_prompt=f"问题类型：{route}\n原问题：{question}\n请只输出 JSON。",
            temperature=0,
        )
        payload = self._parse_json(raw)
        if payload and isinstance(payload.get("sub_questions"), list):
            questions = [str(item).strip() for item in payload["sub_questions"] if str(item).strip()]
            if questions:
                return questions[:4]
        parts = [part.strip(" ，。；;") for part in question.replace("？", "?").split("?") if part.strip()]
        if len(parts) > 1:
            return parts[:4]
        if "并" in question:
            return [item.strip(" ，。；;") for item in question.split("并") if item.strip()][:4]
        return [question]

    def plan_execution(
        self,
        question: str,
        route: str,
        history: list[dict] | None = None,
    ) -> dict[str, Any]:
        history = history or []
        raw = self._invoke_chat(
            system_prompt=(
                "你是规划 Agent。请为企业知识问答生成简洁的执行计划。"
                "必须输出 JSON，格式为 {\"steps\": [\"...\"], \"success_criteria\": [\"...\"], \"focus\": \"...\"}。"
            ),
            user_prompt=(
                f"问题类型：{route}\n"
                f"历史对话：{self._json_text(history[-self.settings.max_history_messages :])}\n"
                f"问题：{question}\n"
                "请只输出 JSON。"
            ),
            temperature=0,
        )
        payload = self._parse_json(raw)
        if payload:
            steps = [str(item).strip() for item in payload.get("steps", []) if str(item).strip()]
            criteria = [
                str(item).strip() for item in payload.get("success_criteria", []) if str(item).strip()
            ]
            return {
                "steps": steps[:4] or self._fallback_plan(question, route)["steps"],
                "success_criteria": criteria[:3] or self._fallback_plan(question, route)["success_criteria"],
                "focus": str(payload.get("focus") or self._fallback_plan(question, route)["focus"]),
            }
        return self._fallback_plan(question, route)

    def _fallback_plan(self, question: str, route: str) -> dict[str, Any]:
        route_focus = {
            "comparison": "优先对比差异点、适用场景和风险。",
            "workflow": "优先抽取步骤、条件和审批链。",
            "summary": "优先压缩核心结论、指标和风险提示。",
            "retrieval": "优先命中制度条款、编号和关键定义。",
        }.get(route, "优先定位高相关知识并保留来源。")
        return {
            "steps": [
                "识别问题意图与约束",
                "检索高相关知识片段",
                "校验证据充分性并决定是否补检索",
                "基于证据生成结构化答案",
            ],
            "success_criteria": [
                "回答必须引用真实知识片段",
                "回答结构与问题类型匹配",
                "必要时提示证据不足",
            ],
            "focus": route_focus + f" 原问题：{question[:80]}",
        }

    def assess_retrieval(
        self,
        question: str,
        route: str,
        retrieved: list[dict],
        previous_queries: list[str],
        retrieval_round: int,
    ) -> dict[str, Any]:
        if not retrieved:
            return {
                "sufficient": False,
                "rewrite_query": True,
                "missing_aspects": ["未检索到有效证据"],
                "rationale": "当前无检索结果，需要改写查询。",
            }
        raw = self._invoke_chat(
            system_prompt=(
                "你是证据评估 Agent。请判断当前召回证据是否足以回答问题，"
                "以及是否需要改写查询继续检索。必须输出 JSON，格式为 "
                "{\"sufficient\": true/false, \"rewrite_query\": true/false, "
                "\"missing_aspects\": [\"...\"], \"rationale\": \"...\"}。"
            ),
            user_prompt=(
                f"问题类型：{route}\n"
                f"当前问题：{question}\n"
                f"历史查询：{self._json_text(previous_queries)}\n"
                f"检索轮次：{retrieval_round}\n"
                f"候选片段：{self._json_text([item.get('content', '')[:180] for item in retrieved[:5]])}\n"
                "请只输出 JSON。"
            ),
            temperature=0,
        )
        payload = self._parse_json(raw)
        if payload:
            gaps = [
                str(item).strip() for item in payload.get("missing_aspects", []) if str(item).strip()
            ]
            return {
                "sufficient": bool(payload.get("sufficient", False)),
                "rewrite_query": bool(payload.get("rewrite_query", False)),
                "missing_aspects": gaps[:3],
                "rationale": str(payload.get("rationale") or ""),
            }
        best_score = float(retrieved[0].get("score", 0.0))
        has_enough = len(retrieved) >= 2 and best_score >= 0.45
        return {
            "sufficient": has_enough,
            "rewrite_query": not has_enough and retrieval_round < 2,
            "missing_aspects": [] if has_enough else ["需要更精确的关键词或制度条款"],
            "rationale": "fallback-evidence-check",
        }

    def rewrite_queries(
        self,
        question: str,
        route: str,
        missing_aspects: list[str],
        previous_queries: list[str],
    ) -> list[str]:
        raw = self._invoke_chat(
            system_prompt=(
                "你是查询重写 Agent。请根据原问题、缺失信息和历史查询，"
                "重写 1 到 3 个更适合检索的查询。必须输出 JSON，格式为 "
                "{\"queries\": [\"...\"]}。"
            ),
            user_prompt=(
                f"问题类型：{route}\n"
                f"原问题：{question}\n"
                f"缺失信息：{self._json_text(missing_aspects)}\n"
                f"历史查询：{self._json_text(previous_queries)}\n"
                "请只输出 JSON。"
            ),
            temperature=0,
        )
        payload = self._parse_json(raw)
        if payload and isinstance(payload.get("queries"), list):
            queries = [str(item).strip() for item in payload["queries"] if str(item).strip()]
            if queries:
                return queries[:3]

        fallback_queries = [question]
        if missing_aspects:
            fallback_queries.extend(
                f"{question}，重点关注{aspect}" for aspect in missing_aspects[:2]
            )
        deduplicated: list[str] = []
        for query in fallback_queries:
            if query not in previous_queries and query not in deduplicated:
                deduplicated.append(query)
        return deduplicated[:3] or [question]

    def answer(
        self,
        question: str,
        context_blocks: Iterable[str],
        history: list[dict] | None = None,
        route: str = "general",
        plan: list[str] | None = None,
    ) -> str:
        history = history or []
        plan = plan or []
        context_list = [str(item).strip() for item in context_blocks if str(item).strip()]
        context = "\n\n".join(context_list)
        if not context.strip():
            return "当前知识库中没有检索到足够依据，建议补充文档后再提问。"
        raw = self._invoke_chat(
            system_prompt=(
                "你是答案生成 Agent。必须严格依据检索到的知识片段回答，禁止补充未出现的事实。"
                "若证据不足，要明确标注“证据不足”。回答尽量结构化，先给结论，再给依据。"
            ),
            user_prompt=(
                f"对话历史：\n"
                + "\n".join(
                    f"{item.get('role', 'user')}: {item.get('content', '')}"
                    for item in history[-self.settings.max_history_messages :]
                )
                + "\n\n"
                + f"问题类型：{route}\n问题：{question}\n"
                + f"执行计划：{self._json_text(plan)}\n\n知识片段：\n{context}\n\n"
                "请基于知识片段生成最终回答，不要虚构。"
            ),
            temperature=self.settings.answer_temperature,
        )
        if raw.strip() and not self._looks_like_context_dump(raw.strip(), context_list):
            return raw.strip()
        return self._extractive_answer(question, context_list, route)

    def suggest_follow_ups(self, question: str, citations: list[dict]) -> list[str]:
        if not citations:
            return ["可以先上传相关制度或产品文档后再提问。"]
        raw = self._invoke_chat(
            system_prompt=(
                "你是追问生成 Agent。请基于当前问题和引用文档，生成 3 到 4 个自然、具体、可继续追问的问题。"
                "必须输出 JSON，格式为 {\"follow_ups\": [\"...\"]}。"
            ),
            user_prompt=(
                f"原问题：{question}\n"
                f"引用文档：{self._json_text([item.get('document_name') for item in citations[:4]])}\n"
                "请只输出 JSON。"
            ),
            temperature=0.2,
        )
        payload = self._parse_json(raw)
        if payload and isinstance(payload.get("follow_ups"), list):
            questions = [str(item).strip() for item in payload["follow_ups"] if str(item).strip()]
            if questions:
                return questions[:4]
        base = citations[:3]
        prompts = []
        for item in base:
            prompts.append(f"请继续解释《{item['document_name']}》中与这个问题相关的具体规则。")
        prompts.append(f"如果要把“{question}”整理成执行步骤，应该怎么做？")
        seen: list[str] = []
        for prompt in prompts:
            if prompt not in seen:
                seen.append(prompt)
        return seen[:4]

    def describe_image(self, image_path: str) -> str:
        client = self._build_client()
        if client is None:
            return f"图片文件 {image_path} 已接入，当前未配置视觉模型时将只保留来源信息。"
        try:
            with open(image_path, "rb") as handle:
                image_base64 = base64.b64encode(handle.read()).decode("utf-8")
            response = client.chat.completions.create(
                model=self.settings.vision_model,
                temperature=0.1,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "你是企业知识抽取助手。请提取图片中的文字、表格关键信息、标题、编号、流程要点，"
                            "输出为适合知识库索引的结构化中文摘要。"
                        ),
                    },
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "请识别这张企业文档图片中的关键信息。"},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/png;base64,{image_base64}"},
                            },
                        ],
                    },
                ],
            )
            return response.choices[0].message.content or "视觉模型未返回可用内容。"
        except Exception:
            return f"图片文件 {image_path} 已接入，但视觉解析失败，可稍后重试。"

    def rerank(self, query: str, candidates: list[dict]) -> list[dict]:
        if len(candidates) <= 1:
            return candidates
        prompt = [
            f"[{index}] score={item['score']:.4f} content={item['content'][:200]}"
            for index, item in enumerate(candidates)
        ]
        raw = self._invoke_chat(
            system_prompt=(
                "你是重排 Agent。请按与用户问题的相关性对候选知识片段重新排序。"
                "只返回逗号分隔的编号，例如：2,0,1。"
            ),
            user_prompt=f"问题：{query}\n候选：\n" + "\n".join(prompt),
            temperature=0,
        )
        order: list[int] = []
        for token in raw.replace(" ", "").split(","):
            if token.isdigit():
                order.append(int(token))
        if not order:
            return candidates
        seen = set()
        ranked = []
        for index in order:
            if 0 <= index < len(candidates) and index not in seen:
                ranked.append(candidates[index])
                seen.add(index)
        ranked.extend(item for idx, item in enumerate(candidates) if idx not in seen)
        return ranked

    def critique_answer(
        self,
        question: str,
        route: str,
        answer: str,
        citations: list[dict],
        critique_round: int,
    ) -> dict[str, Any]:
        if not citations:
            return {
                "action": "retrieve_more",
                "focus": ["补充证据后再生成答案"],
                "reasoning": "无证据支撑当前答案。",
            }
        raw = self._invoke_chat(
            system_prompt=(
                "你是答案审稿 Agent。请判断当前答案是否还需要补检索或润色重写。"
                "必须输出 JSON，格式为 {\"action\": \"approve|revise_answer|retrieve_more\", "
                "\"focus\": [\"...\"], \"reasoning\": \"...\"}。"
            ),
            user_prompt=(
                f"问题类型：{route}\n"
                f"问题：{question}\n"
                f"答案：{answer}\n"
                f"审稿轮次：{critique_round}\n"
                f"证据片段：{self._json_text([item.get('content', '')[:200] for item in citations[:4]])}\n"
                "请只输出 JSON。"
            ),
            temperature=0,
        )
        payload = self._parse_json(raw)
        if payload:
            action = str(payload.get("action") or "approve")
            if action not in {"approve", "revise_answer", "retrieve_more"}:
                action = "approve"
            focus = [str(item).strip() for item in payload.get("focus", []) if str(item).strip()]
            return {
                "action": action,
                "focus": focus[:3],
                "reasoning": str(payload.get("reasoning") or ""),
            }
        if critique_round == 0 and len(citations) < 2:
            return {
                "action": "retrieve_more",
                "focus": ["证据覆盖面偏窄"],
                "reasoning": "fallback-critique",
            }
        if len(answer) < 80:
            return {
                "action": "revise_answer",
                "focus": ["补充结构化结论和依据"],
                "reasoning": "fallback-critique",
            }
        return {"action": "approve", "focus": [], "reasoning": "fallback-critique"}

    def validate_answer(self, question: str, answer: str, citations: list[dict]) -> dict[str, Any]:
        if not citations:
            return {"confidence": 0.15, "warning": "未检索到可引用的知识片段，回答可信度较低。"}
        raw = self._invoke_chat(
            system_prompt=(
                "你是结果校验 Agent。请根据问题、答案和引用片段判断回答是否忠于证据。"
                "必须输出 JSON，格式为 {\"confidence\": 0.0-1.0, \"warning\": \"...\"}。"
            ),
            user_prompt=(
                f"问题：{question}\n\n答案：{answer}\n\n"
                f"引用片段：{self._json_text([item.get('content', '')[:220] for item in citations[:4]])}\n\n"
                "请只输出 JSON。"
            ),
            temperature=0,
        )
        payload = self._parse_json(raw)
        if payload:
            try:
                confidence = float(payload.get("confidence", 0.6))
            except Exception:
                confidence = 0.6
            warning = str(payload.get("warning") or "")
            return {
                "confidence": round(min(max(confidence, 0.05), 0.98), 2),
                "warning": warning,
            }
        base = min(0.95, 0.4 + (citations[0]["score"] if citations else 0.0))
        warning = ""
        if base < 0.55:
            warning = "当前回答主要基于有限片段，建议继续核对原文。"
        return {"confidence": round(max(base, 0.1), 2), "warning": warning}
