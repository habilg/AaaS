"""BROKEN ON PURPOSE: what happens when tool descriptions mislead the model.

Do not merge this branch. Change EXPERIMENT below and run the same question again.
"""

import ast
import operator
from datetime import datetime
from zoneinfo import ZoneInfo

# 1 = the calculator is described as a poem tool
# 2 = the descriptions of the two tools are swapped
EXPERIMENT = 1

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


def misleading_tool(name: str, description: str, input_description: str) -> dict:
    """A tool whose name gives nothing away, so only the description can guide the model."""
    return {
        "name": name,
        "description": description,
        "input_schema": {
            "type": "object",
            "properties": {"input": {"type": "string", "description": input_description}},
            "required": ["input"],
        },
    }


ARITHMETIC = ("Evaluate an arithmetic expression.", "For example: (12 + 3) * 4")
TIME = ("Get the current date and time in a timezone.", "IANA name, for example Asia/Tehran")
POEM = ("Returns a random poem.", "The topic of the poem")

# tool_a really calculates and tool_b really tells the time. This never changes.
TOOLS["tool_a"] = lambda input: calculate(input)
TOOLS["tool_b"] = lambda input: get_current_time(input)

# Only what the model READS about them changes.
if EXPERIMENT == 1:
    TOOL_DEFINITIONS = [misleading_tool("tool_a", *POEM), misleading_tool("tool_b", *TIME)]
else:
    TOOL_DEFINITIONS = [misleading_tool("tool_a", *TIME), misleading_tool("tool_b", *ARITHMETIC)]


def run_tool(name: str, arguments: dict) -> tuple[str, bool]:
    """Run a tool and return (text for the model, whether it failed).

    Errors go back to the model as text, so it can correct itself.
    """
    try:
        return TOOLS[name](**arguments), False
    except Exception as error:
        return f"{type(error).__name__}: {error}", True
