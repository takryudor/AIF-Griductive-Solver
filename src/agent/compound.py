"""Bounded truth-table CNF bridge for compound clues until the shared encoder supports them."""

from itertools import product
from typing import Any

from src.engine.board import resolve_region_cells
from src.logic.var_manager import VarManager


def involved(clue: dict[str, Any], size: int) -> set[str]:
    kind, params = clue["type"], clue["params"]
    if kind == "COMPOUND":
        return set().union(*(involved(child, size) for child in params["clues"]))
    if kind == "FACT":
        return {params["target"]}
    if kind in ("SAME", "DIFFERENT"):
        return set(params["targets"])
    if kind == "COMPARE_COUNT":
        return set(resolve_region_cells(size, params["region_1"], allow_empty=True)) | set(resolve_region_cells(size, params["region_2"], allow_empty=True))
    return set(resolve_region_cells(size, params, allow_empty=kind == "PARITY"))


def truth(clue: dict[str, Any], values: dict[str, bool], size: int) -> bool:
    kind, p = clue["type"], clue["params"]
    if kind == "COMPOUND":
        args = [truth(child, values, size) for child in p["clues"]]
        op = p["op"]
        return {"NOT": lambda: not args[0], "AND": lambda: all(args),
                "OR": lambda: any(args), "XOR": lambda: args[0] != args[1],
                "IFF": lambda: args[0] == args[1],
                "IMPLIES": lambda: not args[0] or args[1]}[op]()
    if kind == "FACT":
        return values[p["target"]] == (p["status"] == "CRIMINAL")
    if kind in ("SAME", "DIFFERENT"):
        left, right = p["targets"]
        return (values[left] == values[right]) == (kind == "SAME")
    if kind == "COMPARE_COUNT":
        a, b = (sum(values[c] for c in resolve_region_cells(size, p[key], allow_empty=True)) for key in ("region_1", "region_2"))
        return {"<": a < b, ">": a > b, "=": a == b}[p["op"]]
    count = sum(values[c] for c in resolve_region_cells(size, p, allow_empty=kind == "PARITY"))
    if kind == "PARITY":
        return (count % 2 == 0) == (p["parity"] == "EVEN")
    return {"EXACTLY": count == p["count"], "AT_LEAST": count >= p["count"],
            "AT_MOST": count <= p["count"]}[kind]


def encode(clue: dict[str, Any], vars: VarManager) -> list[list[int]]:
    coords = sorted(involved(clue, vars.board_size), key=vars.get_var)
    if len(coords) > 16:
        raise ValueError("COMPOUND references more than 16 cells; shared CNF encoder support required")
    clauses = []
    for bits in product((False, True), repeat=len(coords)):
        assignment = dict(zip(coords, bits))
        if not truth(clue, assignment, vars.board_size):
            clauses.append([-vars.get_var(coord) if bit else vars.get_var(coord)
                            for coord, bit in zip(coords, bits)])
    return clauses
