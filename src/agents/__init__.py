"""Agents 模块 - 起诉方、辩护方、法官 Agent"""
from .defense import DefenseAgent, DefenseResult
from .judge import JudgeAgent, JudgeResult
from .prosecutor import ProsecutionResult, ProsecutorAgent

__all__ = [
    "ProsecutorAgent", "ProsecutionResult",
    "DefenseAgent", "DefenseResult",
    "JudgeAgent", "JudgeResult"
]
