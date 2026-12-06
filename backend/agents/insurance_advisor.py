from langchain.agents import create_agent

from agents.schemas import InsuranceAgentContext
from agents.tools import query_candidate_products, query_product_clause, save_insurance_plan
from core.llm import SYSTEM_PROMPT, get_chat_model
from core.logging import get_logger

logger = get_logger(__name__)


def init_insurance_advisor():
    """初始化保险咨询与推荐子 Agent"""
    agent = create_agent(
        model=get_chat_model(),
        tools=[query_candidate_products, query_product_clause, save_insurance_plan],
        system_prompt=SYSTEM_PROMPT,
        checkpointer=True,
        context_schema=InsuranceAgentContext,
    )
    logger.info("insurance advisor ready")
    return agent


init_insurance_agent = init_insurance_advisor
