"""Agent loop.

Ask a question, the stub LLM picks a tool, the guardrail checks the
call, the tool runs, and the stub composes a plain English answer.
At most 3 tool steps per question, then it stops with a clear message.
A blocked call stops the loop at once and is reported, not retried.
"""

import os

from .guardrails import validate_tool_call
from .llm_client import StubLLM
from .log import log_tool_call
from .tools import calculator, search_docs, sql_query

MAX_STEPS = 3

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB = os.path.join(_REPO_ROOT, "data", "sample.db")
DEFAULT_DOCS = os.path.join(_REPO_ROOT, "data", "docs")
DEFAULT_LOG = os.path.join(_REPO_ROOT, "logs", "tool_calls.jsonl")


def _run_tool(tool, cleaned, db_path, docs_dir):
    if tool == "sql_query":
        return sql_query(db_path, **cleaned)
    if tool == "search_docs":
        return search_docs(docs_dir, **cleaned)
    if tool == "calculator":
        return calculator(**cleaned)
    raise ValueError("Unknown tool: %s." % tool)


def run_question(question, db_path=None, docs_dir=None, log_path=None, llm=None):
    """Run one question through the loop. Returns a result dict."""
    db_path = db_path or DEFAULT_DB
    docs_dir = docs_dir or DEFAULT_DOCS
    log_path = log_path or DEFAULT_LOG
    llm = llm or StubLLM()
    if not isinstance(question, str) or not question.strip():
        return {
            "answer": "Please ask a question first.",
            "steps": [],
            "tool_calls": [],
        }
    steps = []
    for _step in range(MAX_STEPS):
        pick = llm.pick_tool(question)
        if pick is None:
            answer = (
                "I could not work out which tool fits that question. "
                "Try asking about a BOQ total, average or count, "
                "ask me to calculate something, "
                "or ask what the sample docs say."
            )
            return {"answer": answer, "steps": steps, "tool_calls": steps}
        tool = pick.get("tool")
        arguments = pick.get("arguments", {})
        allowed, reason, cleaned = validate_tool_call(tool, arguments)
        step = {
            "tool": tool,
            "arguments": arguments,
            "allowed": allowed,
            "reason": reason,
        }
        log_tool_call(log_path, tool, arguments, allowed, reason)
        steps.append(step)
        if not allowed:
            answer = (
                "Blocked. I did not run that tool call. Reason: %s" % reason
            )
            return {"answer": answer, "steps": steps, "tool_calls": steps}
        try:
            result = _run_tool(tool, cleaned, db_path, docs_dir)
        except Exception as exc:
            step["error"] = str(exc)
            answer = "The tool call failed: %s" % exc
            return {"answer": answer, "steps": steps, "tool_calls": steps}
        step["result"] = result
        answer = llm.compose_answer(question, tool, result)
        return {"answer": answer, "steps": steps, "tool_calls": steps}
    return {
        "answer": "I stopped after 3 tool steps without a final answer.",
        "steps": steps,
        "tool_calls": steps,
    }
