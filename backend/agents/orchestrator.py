from langchain_core.messages import AIMessage, BaseMessage
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import get_runtime
from langgraph.types import Command

from agents.chitchat import init_chitchat_agent
from agents.insurance_advisor import init_insurance_advisor
from agents.intent_router import get_intent_router
from agents.schemas import InsuranceAgentContext, InsuranceAgentState, Intent
from core.logging import get_logger
from infra.database import AsyncSessionFactory
from modules.claim.service import ClaimService

logger = get_logger(__name__)


def find_previous_ai_message(messages: list[BaseMessage]) -> str:
    """查找本轮用户消息之前最近一条可展示的 AI 回复"""
    for message in reversed(messages[:-1]):
        if not isinstance(message, AIMessage):
            continue
        if message.tool_calls:
            continue
        if message.text:
            return message.text
    return ""


async def route_node(state: InsuranceAgentState) -> Command[Intent]:
    """意图识别节点，按结果路由到对应工作流"""
    previous_workflow = state.get("active_workflow", "")
    previous_ai_message = find_previous_ai_message(state["messages"])
    context = f"上轮对话工作流:{previous_workflow}\n上轮对话AI回复: {previous_ai_message}"

    result = await get_intent_router().route(state["messages"][-1].content, context)

    if isinstance(result, str):
        return Command(
            update={
                "messages": [AIMessage(content=result)],
                "previous_workflow": previous_workflow,
                "active_workflow": "chitchat",
            },
            goto=END,
        )

    return Command(
        update={
            "previous_workflow": previous_workflow,
            "active_workflow": result.intent,
        },
        goto=result.intent,
    )


async def claim_node(state: InsuranceAgentState) -> dict:
    runtime = get_runtime(context_schema=InsuranceAgentContext)
    user_id = runtime.context.user_id

    try:
        async with AsyncSessionFactory() as session:
            service = ClaimService(session)
            policies = await service.find_claimable_policies(user_id)
            claims = await service.list_claims(user_id)
    except Exception:
        logger.exception("理赔数据查询失败", extra={"user_id": user_id})
        return {
            "messages": [
                AIMessage("暂时无法查询到您的保单信息，请稍后再试，或直接联系人工客服。")
            ]
        }

    if not policies:
        return {
            "messages": [
                AIMessage(
                    "您名下目前没有可申请理赔的有效保单。请确认保单是否已过期，或联系人工客服核实。"
                )
            ]
        }

    lines = ["我查到您名下可申请理赔的保单如下："]
    for policy in policies:
        lines.append(
            f"- {policy.policy_number}（保单状态：{policy.status}，"
            f"生效日期：{policy.effective_at:%Y-%m-%d}）"
        )
    lines.append("")
    lines.append("请告诉我需要为哪一份保单报案，以及理赔类型（医疗/意外/重疾/寿险）和大致金额。")

    if claims:
        lines.append("")
        lines.append(f"您另有 {len(claims)} 条历史理赔记录，可在理赔列表中查看详情。")

    return {"messages": [AIMessage("\n".join(lines))]}


async def human_handoff_node(state: InsuranceAgentState) -> dict:
    last_message = state["messages"][-1].content if state.get("messages") else ""
    return {
        "messages": [
            AIMessage(
                "已记录您的人工服务请求。当前人工客服系统尚未接入，"
                "如情况紧急请通过官方客服电话联系我们，以免耽误处理。"
                f"（您刚才的诉求：{last_message}）"
            )
        ]
    }


async def fallback_node(state: InsuranceAgentState) -> dict:
    return {
        "messages": [
            AIMessage("我还不能确定你的需求，请说明是想咨询保险、推荐方案还是办理理赔。")
        ]
    }


def init_insurance_orchestrator(checkpointer: AsyncPostgresSaver):
    """初始化保险顾问主 Graph"""
    builder = StateGraph(InsuranceAgentState, context_schema=InsuranceAgentContext)
    builder.add_node("route", route_node)
    builder.add_node("chitchat", init_chitchat_agent())
    builder.add_node("recommendation_plan", init_insurance_advisor())
    builder.add_node("claim", claim_node)
    builder.add_node("human_handoff", human_handoff_node)
    builder.add_node("fallback", fallback_node)

    builder.add_edge(START, "route")
    builder.add_edge("chitchat", END)
    builder.add_edge("recommendation_plan", END)
    builder.add_edge("claim", END)
    builder.add_edge("human_handoff", END)
    builder.add_edge("fallback", END)

    logger.info("insurance orchestrator ready")
    return builder.compile(checkpointer=checkpointer)
