"""Safe calculator tool (AST based, no ``eval``)."""

from __future__ import annotations

import ast
from typing import Any

from src.core.exceptions import AppValidationError
from src.tools.base import BaseTool, ToolContext

_MAX_EXPRESSION_LENGTH = 200
_MAX_POWER = 100


class CalculatorTool(BaseTool):
    name = "calculator"
    description = (
        "Evaluate a basic arithmetic expression with numbers and operators "
        "+ - * / // % ** and parentheses."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "Arithmetic expression, e.g. '(12 + 8) * 3 / 4'",
            }
        },
        "required": ["expression"],
        "additionalProperties": False,
    }

    async def execute(self, arguments: dict[str, Any], context: ToolContext) -> str:
        expression = str(arguments["expression"]).strip()
        if not expression or len(expression) > _MAX_EXPRESSION_LENGTH:
            raise AppValidationError("Expression is empty or too long")
        try:
            tree = ast.parse(expression, mode="eval")
            result = self._evaluate(tree.body)
        except AppValidationError:
            raise
        except (SyntaxError, ZeroDivisionError, OverflowError, ValueError) as exc:
            raise AppValidationError("Invalid arithmetic expression") from exc
        if isinstance(result, float) and result.is_integer():
            result = int(result)
        return str(result)

    def _evaluate(self, node: ast.AST) -> int | float:
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise AppValidationError("Only numeric literals are allowed")
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = self._evaluate(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp):
            left = self._evaluate(node.left)
            right = self._evaluate(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
            if isinstance(node.op, ast.FloorDiv):
                return left // right
            if isinstance(node.op, ast.Mod):
                return left % right
            if isinstance(node.op, ast.Pow):
                if abs(right) > _MAX_POWER:
                    raise AppValidationError("Exponent is too large")
                return left**right
            raise AppValidationError("Unsupported operator")
        raise AppValidationError("Unsupported expression")
