"""Two safe tools: arithmetic without eval, and read-only search over docs/."""
import ast
import math
import operator
import re

from langchain_core.tools import tool

from workspace.config import ROOT

DOCS = ROOT / "docs"
OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos,
}
STOPWORDS = set("a an and are as at be by do does for from how in is it of on or s the this to use what when where which who why with".split())


def _evaluate(node):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_evaluate(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        left, right = _evaluate(node.left), _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and (abs(right) > 100 or abs(left) > 1e6):
            raise ValueError("exponent too large")
        return OPS[type(node.op)](left, right)
    raise ValueError("only numbers and + - * / // % ** are allowed")


@tool
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression, for example (3 + 4) * 2."""
    if len(expression) > 200:
        raise ValueError("expression too long")
    return str(_evaluate(ast.parse(expression, mode="eval").body))


def _words(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS}


def _passages():
    """Every paragraph under docs/ with its file name and nearest heading. A heading alone is not a passage."""
    for path in sorted([*DOCS.rglob("*.md"), *DOCS.rglob("*.txt")]):
        if not path.resolve().is_relative_to(DOCS.resolve()):
            continue  # ignore links that point outside docs/
        heading = ""
        for block in re.split(r"\n\s*\n", path.read_text(errors="replace")):
            if match := re.match(r"#+ (.+)", block.strip()):
                heading = match[1].strip()
                block = block.strip()[match.end():]
            if block.strip():
                yield f"{path.relative_to(DOCS)}{': ' + heading if heading else ''}", block.strip()


@tool
def search_docs(query: str) -> str:
    """Search the local docs folder. Returns the best matching passages with their file names."""
    passages = [(source, text, _words(f"{source} {text}")) for source, text in _passages()]
    # Rare words say more about a passage than words found everywhere.
    weight = {w: math.log(1 + len(passages) / n) for w in _words(query) if (n := sum(w in words for _, _, words in passages))}
    scored = [(sum(v for w, v in weight.items() if w in words), source, text) for source, text, words in passages]
    hits = sorted((h for h in scored if h[0]), key=lambda h: -h[0])[:3]
    return "\n\n".join(f"[{source}] {text[:800]}" for _, source, text in hits) or "No matching passages found."


TOOLS = [calculator, search_docs]
