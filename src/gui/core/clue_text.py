"""Localize public clue descriptions from their structured logical parameters."""
import re

from .models import ClueView
from .strings import UI

_VI_LETTERS = re.compile("[àáâãèéêìíòóôõùúýăđĩũơưạ-ỹ]", re.IGNORECASE)


def _region(params, fallback, vi):
    value = params.get("region_value", fallback)
    kind = params.get("region_type", "EXPLICIT")
    if kind == "ROW":
        return f"hàng {value}" if vi else f"row {value}"
    if kind == "COL":
        return f"cột {value}" if vi else f"column {value}"
    if kind == "NEIGHBORS":
        return f"các ô quanh {value}" if vi else f"the neighbors of {value}"
    if not value:
        return "nhóm ô rỗng" if vi else "the empty region"
    return ("nhóm ô " if vi else "cells ") + ", ".join(value)


_COMPOUND = {
    "AND": ("Both ({0}) and ({1}) are true", "Cả ({0}) và ({1}) đều đúng"),
    "OR": ("At least one is true: ({0}) or ({1})", "Ít nhất một mệnh đề đúng: ({0}) hoặc ({1})"),
    "IFF": ("({0}) if and only if ({1})", "({0}) khi và chỉ khi ({1})"),
    "IMPLIES": ("If ({0}), then ({1})", "Nếu ({0}) thì ({1})"),
    "NOT": ("It is false that ({0})", "Mệnh đề sau sai: ({0})"),
    "XOR": ("Exactly one is true: ({0}) or ({1})", "Đúng một trong hai mệnh đề: ({0}) hoặc ({1})"),
}


def _statement(kind, p, region, vi):
    if kind == "COMPOUND":
        op = p["op"]
        clauses = [_statement(child["type"], child["params"], [], vi) for child in p["clues"]]
        if op == "AND" and len(clauses) > 2:
            joined = ", ".join(f"({clause})" for clause in clauses)
            return f"Tất cả đều đúng: {joined}" if vi else f"All are true: {joined}"
        if op == "OR" and len(clauses) > 2:
            joined = ", ".join(f"({clause})" for clause in clauses)
            return f"Ít nhất một mệnh đề đúng: {joined}" if vi else f"At least one is true: {joined}"
        expected = 1 if op == "NOT" else 2
        if len(clauses) != expected:
            raise ValueError(f"Unsupported arity {len(clauses)} for {op}")
        return _COMPOUND[op][vi].format(*clauses)
    if kind == "FACT":
        criminal = p.get("status", p.get("verdict")).lower() == "criminal"
        target = p.get("target") or p["coord"]
        if vi:
            return f"{target} là " + ("tội phạm" if criminal else "người vô tội")
        return f"{target} is " + ("criminal" if criminal else "innocent")
    if kind in ("SAME", "DIFFERENT"):
        a, b = p.get("targets", region)
        if vi:
            return f"{a} và {b} " + ("cùng thân phận" if kind == "SAME" else "khác thân phận")
        return f"{a} and {b} have " + ("the same status" if kind == "SAME" else "different statuses")
    if kind == "COMPARE_COUNT":
        left = _region(p["region_1"], [], vi)
        right = _region(p["region_2"], [], vi)
        relation = {">": ("greater than", "lớn hơn"), "<": ("less than", "nhỏ hơn"), "=": ("equal to", "bằng")}[p["op"]][vi]
        if vi:
            return f"Số tội phạm trong {left} {relation} số tội phạm trong {right}"
        return f"The number of criminals in {left} is {relation} the number in {right}"
    area = _region(p, region, vi)
    if kind == "PARITY":
        even = p["parity"] == "EVEN"
        if vi:
            return f"Số tội phạm trong {area} là số " + ("chẵn" if even else "lẻ")
        return f"The number of criminals in {area} is " + ("even" if even else "odd")
    quantifier = {"EXACTLY": ("Exactly", "đúng"), "AT_LEAST": ("At least", "ít nhất"),
                  "AT_MOST": ("At most", "nhiều nhất")}[kind][vi]
    count = p.get("count", p.get("k"))
    if kind == "EXACTLY" and count == 0:
        return f"Trong {area} không có tội phạm nào" if vi else f"No criminals in {area}"
    if vi:
        return f"Trong {area} có {quantifier} {count} tội phạm"
    noun = "criminal" if count == 1 else "criminals"
    return f"{quantifier} {count} {noun} in {area}"


def clue_text(clue: ClueView) -> str:
    vi = UI.locale == "vi"
    if vi == bool(_VI_LETTERS.search(clue.text)):
        return clue.text
    try:
        return _statement(clue.type, clue.params, clue.region, vi) + "."
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        # Custom backends may supply authored prose without standard clue parameters.
        return clue.text
