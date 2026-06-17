from pydantic_ai import Agent

from app.services.agent.context import AgentContext
from app.services.agent.model import get_model
from app.services.agent.prompt import get_system_prompt
from app.services.agent.tools.query_data import query_data
from app.services.agent.tools.visualize import visualize


def create_agent(dataset_info: str) -> Agent[AgentContext]:
    """Create the data analysis agent with query and visualization tools."""
    agent: Agent[AgentContext] = Agent(
        model=get_model(),
        deps_type=AgentContext,
        system_prompt=get_system_prompt(dataset_info),
        retries=3,
    )

    agent.tool(query_data)
    agent.tool(visualize)

    return agent
