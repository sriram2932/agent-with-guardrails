"""Agent with guardrails: a small tool-using agent with a safety check
before every tool call."""

from .agent import run_question

__all__ = ["run_question"]
