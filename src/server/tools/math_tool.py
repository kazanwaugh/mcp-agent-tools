"""Interpret arithmetic syntax with explicit operand and resource limits."""
import ast
from decimal import Decimal, DecimalException, localcontext
import operator

BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
          ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow}
UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
MAX_VALUE = Decimal("1e100")

def calculate(expression: str) -> dict:
    """Return a base-ten arithmetic result as a string."""
    if len(expression) > 256:
        return {"error": "Expression is too long."}
    source = expression.strip()

    def walk(node: ast.AST) -> Decimal:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            result = Decimal(ast.get_source_segment(source, node))
        elif isinstance(node, ast.UnaryOp) and type(node.op) in UNARY:
            result = UNARY[type(node.op)](walk(node.operand))
        elif isinstance(node, ast.BinOp) and type(node.op) in BINARY:
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Pow) and (abs(right) > 20 or right != right.to_integral_value()):
                raise ValueError
            result = BINARY[type(node.op)](left, right)
        else:
            raise ValueError
        if not result.is_finite() or abs(result) > MAX_VALUE:
            raise ValueError
        return result

    try:
        tree = ast.parse(source, mode="eval")
        if sum(1 for _ in ast.walk(tree)) > 64:
            raise ValueError
        with localcontext() as context:
            context.prec = 28
            result = walk(tree.body)
            return {"result": str(result)}
    except (SyntaxError, ValueError, TypeError, DecimalException, RecursionError):
        return {"error": "Only bounded numeric arithmetic is allowed."}
