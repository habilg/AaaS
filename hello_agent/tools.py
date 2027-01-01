"""The two tools the agent can use, and the descriptions the model reads."""

import ast
import operator
from datetime import datetime
from zoneinfo import ZoneInfo

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
}


def calculate(expression: str) -> str:
    """Evaluate + - * / arithmetic. Never use eval() on text a model wrote."""

    def evaluate(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](evaluate(node.left), evaluate(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](evaluate(node.operand))
        raise ValueError("only numbers, parentheses and + - * / are allowed")

    return str(evaluate(ast.parse(expression, mode="eval").body))


def get_current_time(timezone: str) -> str:
    return datetime.now(ZoneInfo(timezone)).isoformat(timespec="seconds")


# What the model sees. It never sees the Python code, only these descriptions.
TOOL_DEFINITIONS = [
    {
        "name": "calculate",
        "description": "Evaluate an arithmetic expression. Supports + - * / and parentheses.",
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "For example: (12 + 3) * 4"}
            },
            "required": ["expression"],
        },
    },
    {
        "name": "get_current_time",
        "description": "Get the current date and time in a timezone.",
        "input_schema": {
            "type": "object",
            "properties": {
                "timezone": {"type": "string", "description": "IANA name, for example Asia/Tehran"}
            },
            "required": ["timezone"],
        },
    },
]

TOOLS = {"calculate": calculate, "get_current_time": get_current_time}


def run_tool(name: str, arguments: dict) -> tuple[str, bool]:
    """Run a tool and return (text for the model, whether it failed).

    Errors go back to the model as text, so it can correct itself.
    """
    try:
        return TOOLS[name](**arguments), False
    except Exception as error:
        return f"{type(error).__name__}: {error}", True
