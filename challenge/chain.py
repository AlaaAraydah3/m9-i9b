"""GraphCypherQAChain-style helper for the live-LLM Tier 3 path.

Triple-stated Tier 3 scoring methodology (verbatim in
integration-task-spec.md, the published Integration Guide Tier 3
section, and this docstring):

- The 15 canonical eval questions in data/eval_questions.jsonl are scored by
  exact-result-set equivalence against the deterministic mapper's output on
  the same fixture graph (the deterministic mapper is the gold).
- A Tier 3 answer is correct iff the executed Cypher returns exactly the
  same set of result rows as the deterministic mapper for that question;
  row order matters only for the two ranked questions (#9, #12) where
  ORDER BY is in the canonical shape.
- A Tier 3 answer that raises UnsupportedCypherError (allowlist rejection)
  counts as incorrect for that question but is REPORTED SEPARATELY in the autograder summary so learners can distinguish "LLM emitted unsafe Cypher"
  from "LLM emitted safe-but-wrong Cypher".
- Aggregation: report per-question correctness plus an overall accuracy
  (correct / 15). No partial credit on rows.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .allowlist import UnsupportedCypherError, validate_query_shape
from .few_shots import EXAMPLE_PAIRS, SCHEMA_PREAMBLE


# Graceful import — langchain_neo4j is optional (not installed in CI).
try:
    from langchain_neo4j import GraphCypherQAChain  # type: ignore
    LANGCHAIN_AVAILABLE = True
except ImportError:
    GraphCypherQAChain = None  # type: ignore
    LANGCHAIN_AVAILABLE = False


def build_prompt(question: str) -> str:
    """Compose the LLM prompt: schema preamble + few-shots + question.

    Format:
      - SCHEMA_PREAMBLE at the top
      - Each EXAMPLE_PAIRS entry as "Q: ...\\nCypher: ..."
      - Ends with "Q: {question}\\nCypher:" so the LLM continues with Cypher
    """
    lines = [SCHEMA_PREAMBLE, ""]

    for pair in EXAMPLE_PAIRS:
        # Fallback to handle different key formats safely (e.g., 'question' or 'q')
        q_text = pair.get("question") or pair.get("q")
        lines.append(f"Q: {q_text}")
        lines.append(f"Cypher: {pair['cypher']}")
        if pair.get("params"):
            lines.append(f"Params: {json.dumps(pair['params'])}")
        lines.append("")

    lines.append(f"Q: {question}")
    lines.append("Cypher:")

    return "\n".join(lines)


def _parse_llm_response(response: str) -> tuple[str, dict]:
    """Extract Cypher string and params dict from the LLM response.

    Expected format (from few-shot examples):
      Cypher: MATCH ...
      Params: {"ingredient": "ginger"}

    Falls back gracefully when Params line is absent.
    """
    # Get the raw text from LangChain AIMessage or plain string
    text = response.content if hasattr(response, "content") else str(response)
    text = text.strip()

    # Strip "Cypher:" prefix if the LLM echoed it
    if text.lower().startswith("cypher:"):
        text = text[len("cypher:"):].strip()

    # Split on "Params:" to separate Cypher from params
    params: dict = {}
    if "\nParams:" in text:
        parts = text.split("\nParams:", 1)
        cypher = parts[0].strip()
        params_str = parts[1].strip()
        try:
            params = json.loads(params_str)
        except (json.JSONDecodeError, ValueError):
            params = {}
    else:
        cypher = text.strip()

    return cypher, params


def run_chain(driver, llm_client, question: str) -> dict[str, Any]:
    """Run one question through the chain end-to-end.

    Returns a dict with keys:
      - "question": the input question
      - "cypher":   the LLM-emitted Cypher string (or None)
      - "params":   the params dict the LLM emitted (or {})
      - "rows":     list of result rows (or [] if allowlist rejected)
      - "rejected": True iff the allowlist raised; False otherwise
      - "rejection_reason": the UnsupportedCypherError message, or None
    """
    # 1. Build the prompt
    prompt = build_prompt(question)

    # 2. Invoke the LLM
    response = llm_client.invoke(prompt)

    # 3. Parse response into (cypher, params)
    cypher, params = _parse_llm_response(response)

    if not cypher:
        return {
            "question": question,
            "cypher": None,
            "params": {},
            "rows": [],
            "rejected": False,
            "rejection_reason": None,
        }

    # 4. Validate against the allowlist — must happen BEFORE session.run
    try:
        validate_query_shape(cypher)
    except UnsupportedCypherError as e:
        return {
            "question": question,
            "cypher": cypher,
            "params": params,
            "rows": [],
            "rejected": True,
            "rejection_reason": str(e),
        }

    # 5. Execute validated Cypher
    with driver.session() as session:
        result = session.run(cypher, **params)
        rows = [row.data() for row in result]

    return {
        "question": question,
        "cypher": cypher,
        "params": params,
        "rows": rows,
        "rejected": False,
        "rejection_reason": None,
    }