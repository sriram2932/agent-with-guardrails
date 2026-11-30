"""Pluggable LLM client.

By default the agent uses a deterministic local stub. The stub picks a
tool from keyword rules and composes a plain English answer from the
tool result. It does not call any real model, it does not use the
internet, and it costs nothing. That is the demo and the tests use it.

An OpenAI-compatible endpoint is optional. Set LLM_BASE_URL,
LLM_API_KEY and LLM_MODEL to use it. No key is ever committed, and
the agent never requires one. get_llm_client returns the stub unless
all three variables are set.
"""

import json
import os
import re
import urllib.request



class StubLLM:
    """Deterministic stub. Keyword rules only, no real model."""

    name = "stub"

    def pick_tool(self, question):
        """Pick a tool and arguments from the question, or None."""
        text = question.strip()
        lowered = text.lower()
        sql_like = re.match(
            r"(?i)\s*(select|with|delete|drop|update|insert|create|alter|truncate)\b",
            text,
        )
        if sql_like:
            return {"tool": "sql_query", "arguments": {"query": text}}
        destructive = re.search(
            r"\b(delete from|drop table|update\s+\w+\s+set|insert into|truncate table)\b",
            lowered,
        )
        if destructive:
            return {"tool": "sql_query", "arguments": {"query": text}}
        if "calculate" in lowered or re.search(r"\d\s*[\+\-\*/\%]\s*\d", text):
            match = re.search(r"[\d\.\s\(\)\+\-\*/\%\^]{3,}", text)
            if match:
                expr = match.group(0).strip()
                expr = expr.replace("^", "**")
                if re.search(r"\d", expr) and re.search(r"[\+\-\*/\%]", expr):
                    return {"tool": "calculator", "arguments": {"expression": expr}}
        if any(
            phrase in lowered
            for phrase in (
                "what does the doc say",
                "what do the docs say",
                "according to the doc",
                "doc say",
                "search the docs",
                "in the docs",
                "safety",
                "curing",
                "payment",
                "valuation",
                "retention",
            )
        ):
            return {"tool": "search_docs", "arguments": {"query": text}}
        if any(
            word in lowered
            for word in (
                "total",
                "average",
                "count",
                "how many",
                "how much",
                "sum",
                "list",
                "show",
                "boq",
                "trade",
                "rate",
                "quantity",
                "items",
            )
        ):
            return {"tool": "sql_query", "arguments": {"query": self._sql_for(text)}}
        return None

    def _sql_for(self, question):
        lowered = question.lower()
        if "average" in lowered or "avg" in lowered:
            return (
                "SELECT trade, ROUND(AVG(rate), 2) AS avg_rate "
                "FROM boq_items GROUP BY trade ORDER BY trade"
            )
        if "count" in lowered or "how many" in lowered:
            return "SELECT trade, COUNT(*) AS item_count FROM boq_items GROUP BY trade ORDER BY trade"
        if "total" in lowered or "sum" in lowered or "how much" in lowered:
            return (
                "SELECT trade, ROUND(SUM(quantity * rate), 2) AS total_value "
                "FROM boq_items GROUP BY trade ORDER BY total_value DESC"
            )
        if "concrete" in lowered:
            return "SELECT description, unit, quantity, rate FROM boq_items WHERE trade = 'Concrete' ORDER BY description"
        if "steel" in lowered or "reinforcement" in lowered:
            return "SELECT description, unit, quantity, rate FROM boq_items WHERE trade = 'Reinforcement' ORDER BY description"
        return "SELECT trade, COUNT(*) AS item_count FROM boq_items GROUP BY trade ORDER BY trade"

    def compose_answer(self, question, tool, result):
        """Turn a tool result into a plain English answer."""
        if tool == "calculator":
            return "The answer is %s." % _format_number(result["result"])
        if tool == "search_docs":
            hits = result.get("results", [])
            if not hits:
                return "I searched the sample docs and found nothing on that."
            lines = ["Here is what the sample docs say:"]
            for hit in hits:
                lines.append("- %s: %s" % (hit["title"], hit["snippet"]))
            return "\n".join(lines)
        if tool == "sql_query":
            rows = result.get("rows", [])
            columns = result.get("columns", [])
            if not rows:
                return "The sample BOQ has no rows that match that question."
            lines = ["Here is what I found in the sample BOQ:"]
            for row in rows:
                parts = []
                for col, value in zip(columns, row):
                    parts.append("%s: %s" % (col, _format_number(value)))
                lines.append("- " + ", ".join(parts))
            return "\n".join(lines)
        return "I do not have an answer for that."


def _format_number(value):
    if isinstance(value, float):
        return "%s" % round(value, 2)
    return "%s" % value


class OpenAICompatibleClient:
    """Thin client for an OpenAI-compatible chat endpoint.

    Only used when the caller sets LLM_BASE_URL, LLM_API_KEY and
    LLM_MODEL. It sends one chat request and returns the text reply.
    The agent loop does not use it by default.
    """

    name = "openai-compatible"

    def __init__(self, base_url, api_key, model):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def chat(self, messages):
        url = self.base_url + "/chat/completions"
        payload = json.dumps(
            {"model": self.model, "messages": messages}
        ).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer %s" % self.api_key,
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]


def get_llm_client():
    """Return the OpenAI-compatible client if configured, else the stub."""
    base_url = os.environ.get("LLM_BASE_URL", "").strip()
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    model = os.environ.get("LLM_MODEL", "").strip()
    if base_url and api_key and model:
        return OpenAICompatibleClient(base_url, api_key, model)
    return StubLLM()
