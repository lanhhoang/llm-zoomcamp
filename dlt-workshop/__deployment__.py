"""Deployment manifest — list the modules you want to deploy in ``__all__``.

Each name in ``__all__`` must resolve to a module (or a ``JobFactory``).
dlthub inspects each module:

- ``agent_traces_pipeline`` is a plain Python module → deployed as a
  **batch job** (it runs ``agent_traces_pipeline.py`` as ``__main__``,
  which calls ``run_pipeline`` to load 20k logs into DuckDB).
- ``agent_traces_notebook`` defines a marimo ``app`` → deployed as an
  **interactive job** (HTTP-triggered, served as a notebook UI).
"""

import agent_traces_pipeline
import agent_traces_notebook

__all__: list[str] = [
    "agent_traces_pipeline",
    "agent_traces_notebook",
]
