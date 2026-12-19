"""Constrained Python evaluator used by the Mustafa AI agent."""
import ast
import contextlib
import io


def _validate_python_tool_ast(tree):
    allowed = (
        ast.Module, ast.Expr, ast.Assign, ast.AnnAssign, ast.AugAssign,
        ast.For, ast.If, ast.Compare, ast.BoolOp, ast.BinOp, ast.UnaryOp,
        ast.Call, ast.Name, ast.Constant, ast.List, ast.Tuple, ast.Dict,
        ast.Set, ast.Load, ast.Store, ast.Add, ast.Sub, ast.Mult, ast.Div,
        ast.FloorDiv, ast.Mod, ast.USub, ast.UAdd, ast.Not, ast.And, ast.Or,
        ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn,
        ast.Is, ast.IsNot, ast.IfExp,
    )
    nodes = list(ast.walk(tree))
    if len(nodes) > 800:
        raise ValueError("الكود كبير أو معقد أكثر من الحد المسموح.")
    if any(not isinstance(node, allowed) for node in nodes):
        raise ValueError("هذا النوع من تعليمات Python غير مسموح به في بيئة التنفيذ الآمنة.")
    loops = [node for node in nodes if isinstance(node, ast.For)]
    if len(loops) > 1 or any(
        isinstance(child, ast.For)
        for loop in loops for child in ast.walk(loop) if child is not loop
    ):
        raise ValueError("الحلقات المتداخلة أو المتعددة غير مسموحة.")
    safe_names = {
        "print", "range", "len", "sum", "min", "max", "round", "abs",
        "int", "float", "str", "list", "dict", "sorted",
    }
    for node in nodes:
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in safe_names:
                raise ValueError("يسمح فقط باستدعاء الدوال الحسابية المحددة.")
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            raise ValueError("الأسماء الداخلية غير مسموحة.")
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)) and len(node.value) > 4000:
            raise ValueError("النص الثابت أطول من الحد المسموح.")


def run_python(code):
    buf = io.StringIO()
    try:
        source = str(code or "")
        if len(source) > 12000:
            return "خطأ برمجي: الكود أطول من الحد المسموح."
        tree = ast.parse(source, mode="exec")
        _validate_python_tool_ast(tree)

        def safe_range(*args):
            values = range(*args)
            if len(values) > 5000:
                raise ValueError("الحد الأقصى للحلقة 5000 تكرار.")
            return values

        safe_builtins = {
            "print": print, "range": safe_range, "len": len, "sum": sum,
            "min": min, "max": max, "round": round, "abs": abs,
            "int": int, "float": float, "str": str, "list": list,
            "dict": dict, "sorted": sorted,
        }
        with contextlib.redirect_stdout(buf):
            exec(compile(tree, "<mustafa-ai-python-tool>", "exec"), {"__builtins__": safe_builtins}, {})
        return buf.getvalue().strip() or "تم التنفيذ بنجاح بدون مخرجات نصية."
    except Exception as e:
        return f"خطأ برمجي: {e}"
