"""Size rules of specimen templates ("6*t", "1.2*32*t", "30 + 4*t"),
evaluated by a tiny safe parser: numbers, the names a rule may use (`t`, the
thickness; `gap`, the track gap), + - * /, unary minus and brackets.
Never `eval`."""
from __future__ import annotations

import ast
import operator

_BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
NAMES = ("t", "gap")


def _value(node, env):
    if isinstance(node, ast.Expression):
        return _value(node.body, env)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id in NAMES:
        if node.id not in env:
            raise ValueError(f"the rule needs {node.id!r}, which was not given")
        return float(env[node.id])
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        left, right = _value(node.left, env), _value(node.right, env)
        if isinstance(node.op, ast.Div) and right == 0:
            raise ValueError("the rule divides by zero")
        return _BINARY[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _value(node.operand, env)
        return -v if isinstance(node.op, ast.USub) else v
    raise ValueError("only numbers, t, gap, + - * / and brackets are allowed")


def evaluate(rule: str, env: dict) -> float:
    """Value of `rule` with the names in `env` (e.g. {"t": 1.6})."""
    if not isinstance(rule, str) or not rule.strip() or len(rule) > 200:
        raise ValueError(f"Size rule {rule!r}: give a short formula such as 6*t.")
    try:
        tree = ast.parse(rule.strip(), mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"Size rule {rule!r} is not a formula.") from exc
    try:
        return _value(tree, env)
    except ValueError as exc:
        raise ValueError(f"Size rule {rule!r}: {exc}.") from None


def check_rule(rule: str) -> str:
    """The rule if it parses (with every name set to 1), else ValueError."""
    evaluate(rule, dict.fromkeys(NAMES, 1.0))
    return rule


__all__ = ["NAMES", "check_rule", "evaluate"]
