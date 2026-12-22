import ast
import base64
import math
import os
from typing import Any

from fastmcp import FastMCP
from mcp.types import Image
from openai import OpenAI
import sympy as sp

mcp = FastMCP("Claude OpenAI Math and Image Tools")

# Keep API keys in the hosting provider's environment variables.
def openai_client():
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("OPENAI_API_KEY is not configured on the server.")
    return OpenAI(api_key=key)

_ALLOWED_BINOPS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.Pow: lambda a, b: a ** b,
    ast.Mod: lambda a, b: a % b,
}
_ALLOWED_UNARY = {ast.UAdd: lambda x: x, ast.USub: lambda x: -x}
_ALLOWED_FUNCS = {
    "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "asin": math.asin, "acos": math.acos, "atan": math.atan,
    "log": math.log, "log10": math.log10, "exp": math.exp,
    "abs": abs, "floor": math.floor, "ceil": math.ceil,
}
_ALLOWED_CONSTANTS = {"pi": math.pi, "e": math.e}

def safe_eval(node: ast.AST) -> Any:
    if isinstance(node, ast.Expression):
        return safe_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name) and node.id in _ALLOWED_CONSTANTS:
        return _ALLOWED_CONSTANTS[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINOPS:
        return _ALLOWED_BINOPS[type(node.op)](safe_eval(node.left), safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_UNARY:
        return _ALLOWED_UNARY[type(node.op)](safe_eval(node.operand))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn = _ALLOWED_FUNCS.get(node.func.id)
        if fn and not node.keywords:
            return fn(*(safe_eval(arg) for arg in node.args))
    raise ValueError("Unsupported expression. Use arithmetic, pi, e, and supported functions.")

@mcp.tool()
def calculate(expression: str) -> str:
    """Evaluate a mathematical expression safely. Supports arithmetic, powers, pi, e, sqrt, trig, log, exp and abs."""
    if len(expression) > 500:
        raise ValueError("Expression is too long.")
    tree = ast.parse(expression, mode="eval")
    result = safe_eval(tree)
    return f"{expression} = {result}"

class SympyBuilder(ast.NodeVisitor):
    def __init__(self):
        self.symbols = {}
    def visit_Expression(self, node):
        return self.visit(node.body)
    def visit_Constant(self, node):
        if isinstance(node.value, (int, float)):
            return sp.sympify(node.value)
        raise ValueError("Only numeric constants are allowed.")
    def visit_Name(self, node):
        if node.id == "pi": return sp.pi
        if node.id == "e": return sp.E
        return self.symbols.setdefault(node.id, sp.Symbol(node.id))
    def visit_BinOp(self, node):
        a, b = self.visit(node.left), self.visit(node.right)
        if isinstance(node.op, ast.Add): return a + b
        if isinstance(node.op, ast.Sub): return a - b
        if isinstance(node.op, ast.Mult): return a * b
        if isinstance(node.op, ast.Div): return a / b
        if isinstance(node.op, ast.Pow): return a ** b
        raise ValueError("Unsupported operator.")
    def visit_UnaryOp(self, node):
        v = self.visit(node.operand)
        if isinstance(node.op, ast.USub): return -v
        if isinstance(node.op, ast.UAdd): return v
        raise ValueError("Unsupported unary operator.")
    def visit_Call(self, node):
        if not isinstance(node.func, ast.Name) or len(node.args) != 1:
            raise ValueError("Only single-argument math functions are supported.")
        funcs = {"sqrt": sp.sqrt, "sin": sp.sin, "cos": sp.cos, "tan": sp.tan,
                 "log": sp.log, "exp": sp.exp}
        fn = funcs.get(node.func.id)
        if fn is None: raise ValueError("Unsupported function.")
        return fn(self.visit(node.args[0]))
    def generic_visit(self, node):
        raise ValueError("Unsupported syntax in equation.")

@mcp.tool()
def solve_equation(equation: str, variable: str = "x") -> str:
    """Solve an equation such as 'x**2 - 5*x + 6 = 0' for a variable such as x."""
    if len(equation) > 500 or "=" not in equation:
        raise ValueError("Provide an equation with '=' and keep it under 500 characters.")
    left, right = equation.split("=", 1)
    builder = SympyBuilder()
    lhs = builder.visit(ast.parse(left.strip(), mode="eval"))
    rhs = builder.visit(ast.parse(right.strip(), mode="eval"))
    symbol = builder.symbols.setdefault(variable, sp.Symbol(variable))
    solutions = sp.solve(sp.Eq(lhs, rhs), symbol)
    return f"Equation: {equation}\nSolutions for {variable}: {sp.sstr(solutions)}"

@mcp.tool()
def generate_image(prompt: str, size: str = "1024x1024", quality: str = "high") -> Image:
    """Generate an image with OpenAI's image API. Returns the generated image directly to Claude."""
    if not prompt.strip() or len(prompt) > 4000:
        raise ValueError("Prompt must contain 1–4000 characters.")
    allowed_sizes = {"1024x1024", "1536x1024", "1024x1536", "auto"}
    if size not in allowed_sizes:
        raise ValueError(f"Size must be one of: {', '.join(sorted(allowed_sizes))}")
    if quality not in {"low", "medium", "high"}:
        raise ValueError("Quality must be low, medium, or high.")
    result = openai_client().images.generate(
        model=os.environ.get("OPENAI_IMAGE_MODEL", "gpt-image-2.5-flare"),
        prompt=prompt,
        size=size,
        quality=quality,
    )
    encoded = result.data[0].b64_json
    if not encoded:
        raise RuntimeError("The image API returned no image data.")
    return Image(data=base64.b64decode(encoded), mimeType="image/png")

# Streamable HTTP transport. The host must expose this app publicly at /mcp.
app = mcp.streamable_http_app()

# Minimal bearer-token protection for the entire MCP endpoint.
# The hosting provider should set MCP_ACCESS_TOKEN to a long random secret.
class BearerAuth:
    def __init__(self, inner):
        self.inner = inner
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope.get("path", "").startswith("/mcp"):
            expected = os.environ.get("MCP_ACCESS_TOKEN")
            headers = dict(scope.get("headers", []))
            auth = headers.get(b"authorization", b"").decode("latin1")
            if not expected or auth != f"Bearer {expected}":
                body = b"Unauthorized"
                await send({"type": "http.response.start", "status": 401,
                            "headers": [(b"content-type", b"text/plain"),
                                        (b"content-length", str(len(body)).encode())]})
                await send({"type": "http.response.body", "body": body})
                return
        await self.inner(scope, receive, send)

app = BearerAuth(app)
