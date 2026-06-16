from dataclasses import dataclass, field
from typing import Optional

import pandas as pd


@dataclass
class Artifact:
    """A visual artifact produced by the `visualize` tool, surfaced to the UI.

    kind="figure": `payload` is Plotly figure JSON (a string).
    kind="table":  `payload` is CSV text (a string).
    """

    kind: str  # "figure" | "table"
    title: str
    payload: str


@dataclass
class AgentContext:
    """Context injected into all agent tools via PydanticAI dependency injection."""

    datasets: dict[str, pd.DataFrame] = field(default_factory=dict)
    dataset_info: str = ""
    current_dataframe: Optional[pd.DataFrame] = None
    # Artifacts produced during the run (charts / tables), in order. The runner
    # drains these to emit structured streaming events to the frontend.
    artifacts: list[Artifact] = field(default_factory=list)
