"""Data-analysis agent (the data scientist's territory).

Migrated from the old root-level `agent/` package + CLI `main.py`. This subtree
owns the LLM agent: its prompt, tools, dependency context, and the runner that
loads datasets and streams a run. The rest of the backend treats it as a service
and only depends on its public entry points.
"""

from app.services.agent.agent import create_agent
from app.services.agent.context import AgentContext

__all__ = ["create_agent", "AgentContext"]
