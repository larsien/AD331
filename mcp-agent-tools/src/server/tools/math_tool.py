"""Evaluate bounded real arithmetic without running Python code."""

import ast
import math
import operator

MAX_EXPRESSION = 512
MAX_MAGNITUDE = 10**100
OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
             ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow}


def calculate_expression(expression: str) -> dict:
    if len(expression) > MAX_EXPRESSION or not expression.strip():
        return {"ok": False, "error": "Math expression is empty or too long."}
    try:
        tree = ast.parse(expression.strip(), mode="eval")
        if sum(1 for _ in ast.walk(tree)) > 100:
            raise ValueError
        return {"ok": True, "result": arithmetic(tree.body, 0)}
    except ZeroDivisionError:
        return {"ok": False, "error": "Division or modulo by zero."}
    except (SyntaxError, ValueError, OverflowError, RecursionError):
        return {"ok": False, "error": "Math rejected. Use bounded real-number arithmetic only."}


def arithmetic(node: ast.AST, depth: int) -> int | float:
    if depth > 16:
        raise ValueError
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        value = node.value
    elif isinstance(node, ast.UnaryOp) and type(node.op) in (ast.UAdd, ast.USub):
        operand = arithmetic(node.operand, depth + 1)
        value = -operand if isinstance(node.op, ast.USub) else operand
    elif isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        left = arithmetic(node.left, depth + 1)
        right = arithmetic(node.right, depth + 1)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError
        value = OPERATORS[type(node.op)](left, right)
    else:
        raise ValueError
    if type(value) not in (int, float) or abs(value) > MAX_MAGNITUDE or not math.isfinite(value):
        raise ValueError
    return value
