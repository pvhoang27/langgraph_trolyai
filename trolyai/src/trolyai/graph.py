"""Dựng graph TroLy.AI.

    START → bat_dau → worker ──(gọi tool)──► tools ──► worker
                        │
                        └──(trả lời)──► evaluator ──(chưa đạt, còn lượt)──► worker
                                            └──(đạt / cần hỏi người dùng / hết lượt)──► END

`graph` (không gắn bộ nhớ) là thứ langgraph.json trỏ tới: `langgraph dev` / LangGraph Server
tự gắn bộ nhớ. Chạy trong app thì dùng `tao_graph(checkpointer)`.
"""

from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.types import Checkpointer

from trolyai.context import Context
from trolyai.nodes import bat_dau, evaluator, sau_evaluator, worker
from trolyai.state import TrangThai
from trolyai.tools import TOOLS

builder = StateGraph(TrangThai, context_schema=Context)

builder.add_node("bat_dau", bat_dau)
builder.add_node("worker", worker)
builder.add_node("tools", ToolNode(TOOLS))
builder.add_node("evaluator", evaluator)

builder.add_edge(START, "bat_dau")
builder.add_edge("bat_dau", "worker")
builder.add_conditional_edges("worker", tools_condition, {"tools": "tools", END: "evaluator"})
builder.add_edge("tools", "worker")
builder.add_conditional_edges("evaluator", sau_evaluator, ["worker", END])


def tao_graph(checkpointer: Checkpointer = None):
    return builder.compile(checkpointer=checkpointer, name="TroLy.AI")


graph = tao_graph()
