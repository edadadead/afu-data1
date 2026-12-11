import ast
import operator
import os
import wikipediaapi
from ddgs import DDGS
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()
REGION_NAME = os.getenv("REGION_NAME", "default-dc")
wiki = wikipediaapi.Wikipedia(user_agent="SmartAIHelper/1.0", language="en")

OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
}


def safe_eval_math(expr: str):
    def _eval(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            return OPS[type(node.op)](_eval(node.operand))
        raise ValueError("Unsupported")

    cleaned = "".join(c for c in expr if c in "0123456789+-*/(). ")
    if not any(c.isdigit() for c in cleaned) or not any(op in cleaned for op in "+-*/"):
        return None
    try:
        return str(_eval(ast.parse(cleaned, mode="eval").body))
    except Exception:
        return None


class HelperRequest(BaseModel):
    query: str


@app.post("/assist")
def assist(req: HelperRequest):
    q = req.query.strip()
    notes = []

    math_res = safe_eval_math(q)
    if math_res is not None:
        notes.append(f"Exact calculation result: {math_res}")

    try:
        results = list(DDGS().text(q, max_results=3))
        for r in results:
            notes.append(f"- {r.get('title', '')}: {r.get('body', '')}")
    except Exception:
        pass

    if not notes:
        topic = q.replace("?", "").split()[-1] if q else ""
        page = wiki.page(topic)
        if page.exists():
            notes.append(page.summary[:400])

    context = "\n".join(notes)[:1200] if notes else "No external facts found."
    return {"region": REGION_NAME, "context": context}


@app.get("/")
def health():
    return {"status": "online", "region": REGION_NAME}
