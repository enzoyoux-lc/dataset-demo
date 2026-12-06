"""A tiny tool-calling agent used ONLY as something to point experiments at.

The datasets are the subject of these notebooks, not this agent. Tools are deterministic
fakes so that reference outputs in the dataset are stable and checkable.
"""
import ast
import operator

from langchain.agents import create_agent
from langchain_core.tools import tool

WEATHER = {
    "paris": ("18°C", "cloudy"),
    "tokyo": ("25°C", "sunny"),
    "lima": ("21°C", "foggy"),
    "oslo": ("3°C", "snowing"),
    "cairo": ("35°C", "sunny"),
    "sydney": ("22°C", "rainy"),
}

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}


def _eval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("unsupported expression")


@tool
def get_weather(city: str) -> str:
    """Get the current weather for a city."""
    temp, sky = WEATHER.get(city.lower(), (None, None))
    return f"{city}: {temp}, {sky}" if temp else f"No weather data for {city}"


@tool
def calculate(expression: str) -> str:
    """Evaluate an arithmetic expression such as '12 * (3 + 4)'."""
    try:
        return str(_eval(ast.parse(expression, mode="eval").body))
    except Exception as e:  # noqa: BLE001
        return f"error: {e}"


@tool
def convert_units(value: float, from_unit: str, to_unit: str) -> str:
    """Convert between km/miles, kg/lb and celsius/fahrenheit."""
    f, t = from_unit.lower(), to_unit.lower()
    table = {("km", "miles"): lambda v: v * 0.621371, ("miles", "km"): lambda v: v / 0.621371,
             ("kg", "lb"): lambda v: v * 2.20462, ("lb", "kg"): lambda v: v / 2.20462,
             ("celsius", "fahrenheit"): lambda v: v * 9 / 5 + 32,
             ("fahrenheit", "celsius"): lambda v: (v - 32) * 5 / 9}
    fn = table.get((f, t))
    return f"{fn(value):.2f} {to_unit}" if fn else f"unsupported conversion {from_unit}->{to_unit}"


TOOLS = [get_weather, calculate, convert_units]
SYSTEM = ("You are a concise assistant. Use tools for weather, arithmetic and unit conversion. "
          "If a request is outside those abilities, say so briefly and do not guess.")


def build_agent(model: str = "anthropic:claude-haiku-5-5", system_prompt: str = SYSTEM):
    return create_agent(model, tools=TOOLS, system_prompt=system_prompt)


def run_agent(agent, question: str) -> dict:
    """Run once; return the final answer AND the ordered tool-call trajectory."""
    out = agent.invoke({"messages": [{"role": "user", "content": question}]})
    msgs = out["messages"]
    trajectory = [tc["name"] for m in msgs if getattr(m, "tool_calls", None) for tc in m.tool_calls]
    content = msgs[-1].content
    if isinstance(content, list):
        content = "".join(b.get("text", "") for b in content if isinstance(b, dict))
    return {"answer": content, "trajectory": trajectory}
