"""Pure-Python 5-Phase Progressive Griductive Puzzle Generator (TV5).

Implements the 5-phase deductive puzzle generation pipeline using ONLY Python
stdlib and the project's own CNFEncoder/VarManager/DirectSemanticEvaluator/
DPLLSolver/LogicAgent (strictly NO external SAT or CP solvers).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import random
from typing import Any

from src.agent import LogicAgent
from src.engine import Board, GameEngine
from src.logic import CNFEncoder, DirectSemanticEvaluator, VarManager
from src.logic.coords import resolve_region
from src.solver import DPLLSolver

from .difficulty import DifficultyReport, score_puzzle

CORE_CLUE_TYPES = ("FACT", "SAME", "DIFFERENT", "EXACTLY", "AT_LEAST", "AT_MOST")
EXTENSION_CLUE_TYPES = ("PARITY", "COMPARE_COUNT", "COMPOUND")
ALL_REGION_TYPES = ("ROW", "COL", "NEIGHBORS", "EXPLICIT")

ROSTERS: dict[int, list[tuple[str, str]]] = {
    3: [
        ("Alice", "Doctor"),
        ("Bob", "Lawyer"),
        ("Charlie", "Chef"),
        ("Diana", "Nurse"),
        ("Edward", "Teacher"),
        ("Fiona", "Artist"),
        ("George", "Pilot"),
        ("Hannah", "Writer"),
        ("Ian", "Musician"),
    ],
    4: [
        ("Alice", "Doctor"),
        ("Bob", "Lawyer"),
        ("Carol", "Architect"),
        ("Daniel", "Teacher"),
        ("Emma", "Nurse"),
        ("Frank", "Engineer"),
        ("Grace", "Artist"),
        ("Henry", "Pilot"),
        ("Iris", "Writer"),
        ("Jack", "Chef"),
        ("Kate", "Scientist"),
        ("Liam", "Musician"),
        ("Maya", "Librarian"),
        ("Noah", "Detective"),
        ("Olivia", "Merchant"),
        ("Paul", "Gardener"),
    ],
    5: [
        ("Alice", "Doctor"),
        ("Bob", "Teacher"),
        ("Carol", "Architect"),
        ("Daniel", "Lawyer"),
        ("Emma", "Nurse"),
        ("Frank", "Engineer"),
        ("Grace", "Artist"),
        ("Henry", "Pilot"),
        ("Iris", "Writer"),
        ("Jack", "Chef"),
        ("Kate", "Scientist"),
        ("Liam", "Musician"),
        ("Maya", "Librarian"),
        ("Noah", "Detective"),
        ("Olivia", "Merchant"),
        ("Paul", "Gardener"),
        ("Quinn", "Journalist"),
        ("Rose", "Baker"),
        ("Sam", "Historian"),
        ("Tara", "Pharmacist"),
        ("Uma", "Translator"),
        ("Victor", "Sailor"),
        ("Wendy", "Photographer"),
        ("Xavier", "Dentist"),
        ("Zoe", "Biologist"),
    ],
}


@dataclass(frozen=True)
class CandidateClue:
    """One candidate clue verified true on the ground-truth board."""

    clue_type: str
    params: dict[str, Any]
    region_cells: tuple[str, ...]
    mask: int
    is_loose: bool = False


def _region_phrase(region_type: str, region_value: Any, *, capitalize: bool) -> str:
    if region_type == "ROW":
        txt = f"hàng {region_value}"
    elif region_type == "COL":
        txt = f"cột {region_value}"
    elif region_type == "NEIGHBORS":
        txt = f"các ô láng giềng của {region_value}"
    elif region_type == "EXPLICIT":
        txt = f"các ô {', '.join(region_value)}"
    else:
        raise ValueError(f"Unsupported region_type: {region_type}")
    return txt[0].upper() + txt[1:] if capitalize else txt


def _lower_clause_head(text: str) -> str:
    stripped = text.strip().rstrip(".")
    if not stripped:
        return stripped
    # Keep coordinate prefixes like 'A1' or 'B2' uppercase
    if len(stripped) >= 2 and stripped[0].isupper() and stripped[1].isdigit():
        return stripped
    return stripped[0].lower() + stripped[1:]


def format_clue_description(
    clue_type: str,
    params: dict[str, Any],
    *,
    style: str = "formal",
) -> str:
    """Generate clean, unambiguous Vietnamese description matching schema conventions."""
    if clue_type == "FACT":
        role = "Tội phạm" if params["status"] == "CRIMINAL" else "Vô tội"
        base = f"{params['target']} là {role}."
    elif clue_type == "SAME":
        t1, t2 = params["targets"]
        base = f"{t1} và {t2} có cùng thân phận."
    elif clue_type == "DIFFERENT":
        t1, t2 = params["targets"]
        base = f"{t1} và {t2} có thân phận khác nhau."
    elif clue_type in ("EXACTLY", "AT_LEAST", "AT_MOST"):
        head = _region_phrase(params["region_type"], params["region_value"], capitalize=True)
        verb = {
            "EXACTLY": "có đúng",
            "AT_LEAST": "có ít nhất",
            "AT_MOST": "có nhiều nhất",
        }[clue_type]
        base = f"{head} {verb} {params['count']} Tội phạm."
    elif clue_type == "PARITY":
        head = _region_phrase(params["region_type"], params["region_value"], capitalize=False)
        par = "chẵn" if params["parity"] == "EVEN" else "lẻ"
        base = f"Trong {head} có số Tội phạm {par}."
    elif clue_type == "COMPARE_COUNT":
        r1 = _region_phrase(
            params["region_1"]["region_type"],
            params["region_1"]["region_value"],
            capitalize=False,
        )
        r2 = _region_phrase(
            params["region_2"]["region_type"],
            params["region_2"]["region_value"],
            capitalize=False,
        )
        op_txt = {"<": "ít hơn", ">": "nhiều hơn", "=": "bằng"}[params["op"]]
        base = f"Số Tội phạm trong {r1} {op_txt} số Tội phạm trong {r2}."
    elif clue_type == "COMPOUND":
        op = params["op"]
        clauses = [_lower_clause_head(format_clue_description(sub["type"], sub["params"])) for sub in params["clues"]]
        if op == "NOT":
            base = f"Không đúng rằng {clauses[0]}."
        elif op == "AND":
            joined = " và ".join(clauses)
            base = joined[0].upper() + joined[1:] + "."
        elif op == "OR":
            if len(clauses) == 2:
                joined = f"{clauses[0]} hoặc {clauses[1]}"
                base = joined[0].upper() + joined[1:] + "."
            else:
                base = "Ít nhất một trong các điều sau đúng: " + "; ".join(clauses) + "."
        elif op == "IMPLIES":
            base = f"Nếu {clauses[0]} thì {clauses[1]}."
        elif op == "XOR":
            base = f"Đúng một trong hai điều sau đúng: {clauses[0]}; hoặc {clauses[1]}."
        elif op == "IFF":
            head = clauses[0][0].upper() + clauses[0][1:] if not (len(clauses[0]) >= 2 and clauses[0][1].isdigit()) else clauses[0]
            base = f"{head} khi và chỉ khi {clauses[1]}."
        else:
            raise ValueError(f"Unsupported COMPOUND op: {op}")
    else:
        raise ValueError(f"Unsupported clue_type: {clue_type}")

    if style == "detective":
        return f"Hồ sơ ghi nhận: {_lower_clause_head(base)}."
    if style != "formal":
        raise ValueError(f"Unsupported description style: {style!r}")
    return base


def _row_major_coords(size: int) -> list[str]:
    return [f"{chr(65 + col)}{row}" for row in range(1, size + 1) for col in range(size)]


def _generate_truth(size: int, rng: random.Random) -> tuple[set[str], int]:
    """Phase 1: Generate balanced Criminal/Innocent ground truth without trivial all-0/all-1 lines."""
    coords = _row_major_coords(size)
    bits = {c: 1 << i for i, c in enumerate(coords)}
    low, high = {3: (4, 5), 4: (7, 9), 5: (11, 14)}[size]
    for _ in range(100):
        k = rng.randint(low, high)
        criminals = set(rng.sample(coords, k))
        ok = True
        for r in range(1, size + 1):
            row_c = sum(1 for c in range(size) if f"{chr(65 + c)}{r}" in criminals)
            if row_c == 0 or row_c == size:
                ok = False
                break
        if ok:
            for c in range(size):
                col_c = sum(1 for r in range(1, size + 1) if f"{chr(65 + c)}{r}" in criminals)
                if col_c == 0 or col_c == size:
                    ok = False
                    break
        if ok:
            return criminals, sum(bits[c] for c in criminals)
    criminals = set(rng.sample(coords, (low + high) // 2))
    return criminals, sum(bits[c] for c in criminals)


def _pick_initial_cells(size: int, rng: random.Random) -> list[str]:
    options = {
        3: (["A1", "C3"], ["B1", "C3"], ["A1", "B3"], ["C1", "A3"]),
        4: (["A1", "D4"], ["B1", "C4"], ["A2", "D3"], ["B1", "D3"]),
        5: (["A1", "E5"], ["A1", "D4"], ["B1", "E4"], ["A2", "E4"]),
    }[size]
    return list(rng.choice(options))


def _build_region_catalog(size: int) -> list[tuple[dict[str, Any], tuple[str, ...]]]:
    coords = _row_major_coords(size)
    order = {c: i for i, c in enumerate(coords)}
    regions: list[tuple[dict[str, Any], tuple[str, ...]]] = []
    seen_sets: set[tuple[str, ...]] = set()

    def add_region(rp: dict[str, Any], cells: list[str]) -> None:
        ordered = tuple(sorted(cells, key=order.__getitem__))
        if not (1 <= len(ordered) <= 8):
            return
        key = (rp["region_type"], ordered)
        if rp["region_type"] == "EXPLICIT" and ordered in seen_sets:
            return
        seen_sets.add(ordered)
        regions.append((rp, ordered))

    for r in range(1, size + 1):
        rp = {"region_type": "ROW", "region_value": r}
        add_region(rp, resolve_region(size, rp))
    for c in range(size):
        rp = {"region_type": "COL", "region_value": chr(65 + c)}
        add_region(rp, resolve_region(size, rp))
    for center in coords:
        rp = {"region_type": "NEIGHBORS", "region_value": center}
        add_region(rp, resolve_region(size, rp))

    # Structured EXPLICIT regions: 2x2 blocks, 3-cell L-triples, diagonals, 3/4-cell strips
    for r in range(1, size):
        for c in range(size - 1):
            blk = [f"{chr(65 + c + dc)}{r + dr}" for dr in (0, 1) for dc in (0, 1)]
            add_region({"region_type": "EXPLICIT", "region_value": blk}, blk)
            for skip in range(4):
                tri = [blk[i] for i in range(4) if i != skip]
                add_region({"region_type": "EXPLICIT", "region_value": tri}, tri)

    if size >= 3:
        d1 = [f"{chr(65 + i)}{i + 1}" for i in range(size)]
        d2 = [f"{chr(65 + size - 1 - i)}{i + 1}" for i in range(size)]
        add_region({"region_type": "EXPLICIT", "region_value": d1}, d1)
        add_region({"region_type": "EXPLICIT", "region_value": d2}, d2)

    if size >= 4:
        for r in range(1, size + 1):
            for start in range(size - 2):
                strip3 = [f"{chr(65 + start + k)}{r}" for k in range(3)]
                add_region({"region_type": "EXPLICIT", "region_value": strip3}, strip3)
        for c in range(size):
            for start in range(1, size - 1):
                strip3 = [f"{chr(65 + c)}{start + k}" for k in range(3)]
                add_region({"region_type": "EXPLICIT", "region_value": strip3}, strip3)

    if size == 5:
        for r in range(1, size + 1):
            for start in range(size - 3):
                strip4 = [f"{chr(65 + start + k)}{r}" for k in range(4)]
                add_region({"region_type": "EXPLICIT", "region_value": strip4}, strip4)
        for c in range(size):
            for start in range(1, size - 2):
                strip4 = [f"{chr(65 + c)}{start + k}" for k in range(4)]
                add_region({"region_type": "EXPLICIT", "region_value": strip4}, strip4)

    # Non-local spatial EXPLICIT regions (<= 8 cells)
    corners = [f"A1", f"{chr(64 + size)}1", f"A{size}", f"{chr(64 + size)}{size}"]
    add_region({"region_type": "EXPLICIT", "region_value": corners}, corners)

    for r in range(2, size):
        for c in range(1, size - 1):
            cross = [
                f"{chr(65 + c)}{r}",
                f"{chr(65 + c - 1)}{r}",
                f"{chr(65 + c + 1)}{r}",
                f"{chr(65 + c)}{r - 1}",
                f"{chr(65 + c)}{r + 1}",
            ]
            add_region({"region_type": "EXPLICIT", "region_value": cross}, cross)

    even_chk = [f"{chr(65 + c)}{r}" for r in range(1, size + 1) for c in range(size) if (r + c) % 2 == 0]
    odd_chk = [f"{chr(65 + c)}{r}" for r in range(1, size + 1) for c in range(size) if (r + c) % 2 == 1]
    if len(even_chk) <= 8:
        add_region({"region_type": "EXPLICIT", "region_value": even_chk}, even_chk)
    else:
        add_region({"region_type": "EXPLICIT", "region_value": even_chk[:7]}, even_chk[:7])
    if len(odd_chk) <= 8:
        add_region({"region_type": "EXPLICIT", "region_value": odd_chk}, odd_chk)
    else:
        add_region({"region_type": "EXPLICIT", "region_value": odd_chk[:7]}, odd_chk[:7])

    if size >= 4:
        for r in range(1, size):
            for c in range(size - 2):
                rect23 = [f"{chr(65 + c + dc)}{r + dr}" for dr in (0, 1) for dc in (0, 1, 2)]
                add_region({"region_type": "EXPLICIT", "region_value": rect23}, rect23)
        for r in range(1, size - 1):
            for c in range(size - 1):
                rect32 = [f"{chr(65 + c + dc)}{r + dr}" for dr in (0, 1, 2) for dc in (0, 1)]
                add_region({"region_type": "EXPLICIT", "region_value": rect32}, rect32)

    # Common neighbors of cell pairs at distance 2
    neigh_cache = {c: set(resolve_region(size, {"region_type": "NEIGHBORS", "region_value": c})) for c in coords}
    for i in range(len(coords)):
        for j in range(i + 1, len(coords)):
            common = sorted(neigh_cache[coords[i]] & neigh_cache[coords[j]], key=order.__getitem__)
            if 2 <= len(common) <= 4:
                add_region({"region_type": "EXPLICIT", "region_value": common}, common)

    return regions


def _build_candidate_pool(
    size: int,
    criminals: set[str],
    truth: int,
    allow_extensions: bool,
    rng: random.Random,
    *,
    hard_compound: bool = True,
) -> list[CandidateClue]:
    """Phase 2: Enumerate non-trivial candidate clues that evaluate True on truth."""
    coords = _row_major_coords(size)
    bits = {c: 1 << i for i, c in enumerate(coords)}
    regions = _build_region_catalog(size)

    pool: list[CandidateClue] = []
    seen_keys: set[tuple[Any, ...]] = set()

    for rp, rcells in regions:
        mask = sum(bits[c] for c in rcells)
        cnt = (truth & mask).bit_count()
        m = len(rcells)

        # Strict interior counts only (avoid 0 and m so there are no instant giveaways)
        if 0 < cnt < m:
            for kind, k, loose in (
                ("EXACTLY", cnt, False),
                ("AT_LEAST", cnt, False),
                ("AT_MOST", cnt, False),
            ):
                key = (kind, k, mask)
                if key not in seen_keys:
                    seen_keys.add(key)
                    pool.append(
                        CandidateClue(kind, {**rp, "count": k}, rcells, mask, loose)
                    )
        if cnt >= 2 and cnt - 1 > 0:
            key = ("AT_LEAST", cnt - 1, mask)
            if key not in seen_keys:
                seen_keys.add(key)
                pool.append(
                    CandidateClue("AT_LEAST", {**rp, "count": cnt - 1}, rcells, mask, True)
                )
        if cnt <= m - 2 and cnt + 1 < m:
            key = ("AT_MOST", cnt + 1, mask)
            if key not in seen_keys:
                seen_keys.add(key)
                pool.append(
                    CandidateClue("AT_MOST", {**rp, "count": cnt + 1}, rcells, mask, True)
                )

        if allow_extensions and 3 <= m <= 8:
            par = "ODD" if cnt % 2 else "EVEN"
            key = ("PARITY", par, mask)
            if key not in seen_keys:
                seen_keys.add(key)
                pool.append(CandidateClue("PARITY", {**rp, "parity": par}, rcells, mask, False))

    # SAME / DIFFERENT pairs
    for i in range(len(coords)):
        for j in range(i + 1, len(coords)):
            c1, c2 = coords[i], coords[j]
            r1, k1 = int(c1[1:]), ord(c1[0])
            r2, k2 = int(c2[1:]), ord(c2[0])
            if size == 5 and (abs(r1 - r2) > 3 or abs(k1 - k2) > 3):
                continue
            kind = "SAME" if (c1 in criminals) == (c2 in criminals) else "DIFFERENT"
            pool.append(CandidateClue(kind, {"targets": [c1, c2]}, (c1, c2), bits[c1] | bits[c2], False))

    if allow_extensions:
        comp_regs = [
            (rp, rcells, sum(bits[c] for c in rcells))
            for rp, rcells in regions
            if 2 <= len(rcells) <= 5
        ]
        rng.shuffle(comp_regs)
        cap = min(36, len(comp_regs))
        for i in range(cap):
            rp1, rc1, mk1 = comp_regs[i]
            cnt1 = (truth & mk1).bit_count()
            for j in range(i + 1, cap):
                rp2, rc2, mk2 = comp_regs[j]
                if (mk1 ^ mk2).bit_count() < 3:
                    continue
                cnt2 = (truth & mk2).bit_count()
                op = "<" if cnt1 < cnt2 else (">" if cnt1 > cnt2 else "=")
                key = ("COMPARE_COUNT", op, mk1, mk2)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                union_cells = tuple(sorted(set(rc1) | set(rc2)))
                pool.append(
                    CandidateClue(
                        "COMPARE_COUNT",
                        {"region_1": rp1, "op": op, "region_2": rp2},
                        union_cells,
                        mk1 | mk2,
                        False,
                    )
                )

        # COMPOUND candidates (OR, IMPLIES, XOR, IFF, NOT, AND + nested + COMPARE_COUNT wrappers)
        small_true = [
            c for c in pool
            if c.clue_type in ("SAME", "DIFFERENT", "EXACTLY", "AT_LEAST", "AT_MOST", "PARITY")
            and len(c.region_cells) <= 4
        ]
        compare_small = [
            c for c in pool
            if c.clue_type == "COMPARE_COUNT" and len(c.region_cells) <= 4
        ]
        rng.shuffle(small_true)
        rng.shuffle(compare_small)
        fact_true = [
            CandidateClue(
                "FACT",
                {"target": c, "status": "CRIMINAL" if c in criminals else "INNOCENT"},
                (c,),
                bits[c],
                False,
            )
            for c in coords
        ]
        fact_false = [
            CandidateClue(
                "FACT",
                {"target": c, "status": "INNOCENT" if c in criminals else "CRIMINAL"},
                (c,),
                bits[c],
                False,
            )
            for c in coords
        ]
        small_false: list[CandidateClue] = []
        for c in small_true[:40]:
            if c.clue_type == "SAME":
                t1, t2 = c.params["targets"]
                small_false.append(CandidateClue("DIFFERENT", {"targets": [t1, t2]}, c.region_cells, c.mask, False))
            elif c.clue_type == "DIFFERENT":
                t1, t2 = c.params["targets"]
                small_false.append(CandidateClue("SAME", {"targets": [t1, t2]}, c.region_cells, c.mask, False))
            elif c.clue_type == "PARITY":
                opp_par = "ODD" if c.params["parity"] == "EVEN" else "EVEN"
                small_false.append(CandidateClue("PARITY", {**{k: v for k, v in c.params.items() if k != "parity"}, "parity": opp_par}, c.region_cells, c.mask, False))
            elif c.clue_type == "EXACTLY" and len(c.region_cells) >= 2:
                m_len = len(c.region_cells)
                actual_k = c.params["count"]
                alt_k = actual_k + 1 if actual_k + 1 < m_len else actual_k - 1
                if 0 < alt_k < m_len:
                    small_false.append(
                        CandidateClue("EXACTLY", {**{k: v for k, v in c.params.items() if k != "count"}, "count": alt_k}, c.region_cells, c.mask, False)
                    )

        order_map = {c: i for i, c in enumerate(coords)}
        max_union = 7 if size == 5 else 6

        def add_compound(op_name: str, parts: list[CandidateClue], *, nested_mask: int | None = None, nested_cells: tuple[str, ...] | None = None) -> None:
            union_mask = nested_mask if nested_mask is not None else 0
            merged_cells: set[str] = set(nested_cells) if nested_cells is not None else set()
            if nested_mask is None:
                for part in parts:
                    union_mask |= part.mask
                    merged_cells.update(part.region_cells)
            if union_mask.bit_count() > max_union or len(merged_cells) < 2:
                return
            sub_dicts = [{"type": p.clue_type, "params": p.params} for p in parts]
            key = ("COMPOUND", op_name, union_mask, json.dumps(sub_dicts, sort_keys=True))
            if key in seen_keys:
                return
            seen_keys.add(key)
            ordered = tuple(sorted(merged_cells, key=order_map.__getitem__))
            pool.append(
                CandidateClue(
                    "COMPOUND",
                    {"op": op_name, "clues": sub_dicts},
                    ordered,
                    union_mask,
                    True,
                )
            )

        # NOT on false non-FACT small clues (including NOT(EXACTLY(wrong_k, R)))
        for sf in small_false[:14]:
            add_compound("NOT", [sf])
        if compare_small:
            cmp_c = compare_small[0]
            flip_op = "<" if cmp_c.params["op"] == ">" else (">" if cmp_c.params["op"] == "<" else "<")
            false_cmp = CandidateClue("COMPARE_COUNT", {**cmp_c.params, "op": flip_op}, cmp_c.region_cells, cmp_c.mask, False)
            if not _eval_candidate(false_cmp, truth, bits, size):
                add_compound("NOT", [false_cmp])

        true_pool = list(small_true[:24]) + list(compare_small[:4]) + ([] if hard_compound else fact_true)
        false_pool = list(small_false[:20]) + ([] if hard_compound else fact_false)
        if not false_pool:
            false_pool = list(fact_false)
        rng.shuffle(true_pool)
        rng.shuffle(false_pool)

        for idx in range(min(18, len(true_pool), len(false_pool))):
            t_item = true_pool[idx]
            f_item = false_pool[idx]
            if (t_item.mask | f_item.mask).bit_count() <= max_union and t_item.mask != f_item.mask and (t_item.mask & f_item.mask):
                add_compound("OR", [t_item, f_item])
                add_compound("XOR", [t_item, f_item])
                add_compound("IMPLIES", [f_item, t_item])

        for i in range(min(14, len(true_pool))):
            for j in range(i + 1, min(14, len(true_pool))):
                a, b = true_pool[i], true_pool[j]
                if a.mask == b.mask or (a.mask & b.mask) == 0:
                    continue
                if (a.mask | b.mask).bit_count() <= max_union:
                    add_compound("IMPLIES", [a, b])
                    add_compound("IFF", [a, b])
                    if a.clue_type != "FACT" and b.clue_type != "FACT":
                        add_compound("AND", [a, b])

        # Nested depth-2 COMPOUND candidates: IMPLIES(NOT(false_a), true_b) / OR(NOT(true_a), true_b)
        if small_false and small_true:
            for sf, st in zip(small_false[:4], small_true[:4]):
                if (sf.mask | st.mask).bit_count() <= max_union and (sf.mask & st.mask):
                    nested_not = CandidateClue("COMPOUND", {"op": "NOT", "clues": [{"type": sf.clue_type, "params": sf.params}]}, sf.region_cells, sf.mask, True)
                    add_compound("IMPLIES", [nested_not, st])
            for st1, st2 in zip(small_true[:4], small_true[1:5]):
                if (st1.mask | st2.mask).bit_count() <= max_union and st1.mask != st2.mask:
                    nested_not_true = CandidateClue("COMPOUND", {"op": "NOT", "clues": [{"type": st1.clue_type, "params": st1.params}]}, st1.region_cells, st1.mask, True)
                    add_compound("OR", [nested_not_true, st2])

    return pool


def _eval_clue_bitmask(
    kind: str,
    params: dict[str, Any],
    model: int,
    bits: dict[str, int],
    size: int,
) -> bool:
    if kind == "EXACTLY":
        mk = sum(bits[c] for c in resolve_region(size, params))
        return (model & mk).bit_count() == params["count"]
    if kind == "AT_LEAST":
        mk = sum(bits[c] for c in resolve_region(size, params))
        return (model & mk).bit_count() >= params["count"]
    if kind == "AT_MOST":
        mk = sum(bits[c] for c in resolve_region(size, params))
        return (model & mk).bit_count() <= params["count"]
    if kind == "SAME":
        b1, b2 = bits[params["targets"][0]], bits[params["targets"][1]]
        return bool(model & b1) == bool(model & b2)
    if kind == "DIFFERENT":
        b1, b2 = bits[params["targets"][0]], bits[params["targets"][1]]
        return bool(model & b1) != bool(model & b2)
    if kind == "PARITY":
        mk = sum(bits[c] for c in resolve_region(size, params, allow_empty=True))
        return ((model & mk).bit_count() % 2 == 1) == (params["parity"] == "ODD")
    if kind == "COMPARE_COUNT":
        mk1 = sum(bits[c] for c in resolve_region(size, params["region_1"], allow_empty=True))
        mk2 = sum(bits[c] for c in resolve_region(size, params["region_2"], allow_empty=True))
        c1 = (model & mk1).bit_count()
        c2 = (model & mk2).bit_count()
        op = params["op"]
        if op == "<":
            return c1 < c2
        if op == ">":
            return c1 > c2
        return c1 == c2
    if kind == "FACT":
        b = bits[params["target"]]
        return bool(model & b) == (params["status"] == "CRIMINAL")
    if kind == "COMPOUND":
        op = params["op"]
        vals = [_eval_clue_bitmask(sub["type"], sub["params"], model, bits, size) for sub in params["clues"]]
        if op == "AND":
            return all(vals)
        if op == "OR":
            return any(vals)
        if op == "NOT":
            return not vals[0]
        if op == "IMPLIES":
            return (not vals[0]) or vals[1]
        if op == "XOR":
            return vals[0] != vals[1]
        if op == "IFF":
            return vals[0] == vals[1]
    raise ValueError(f"Unsupported candidate kind: {kind}")


def _eval_candidate(
    cand: CandidateClue,
    model: int,
    bits: dict[str, int],
    size: int,
) -> bool:
    kind = cand.clue_type
    params = cand.params
    mask = cand.mask
    if kind == "EXACTLY":
        return (model & mask).bit_count() == params["count"]
    if kind == "AT_LEAST":
        return (model & mask).bit_count() >= params["count"]
    if kind == "AT_MOST":
        return (model & mask).bit_count() <= params["count"]
    if kind == "SAME":
        b1, b2 = bits[params["targets"][0]], bits[params["targets"][1]]
        return bool(model & b1) == bool(model & b2)
    if kind == "DIFFERENT":
        b1, b2 = bits[params["targets"][0]], bits[params["targets"][1]]
        return bool(model & b1) != bool(model & b2)
    if kind == "PARITY":
        return ((model & mask).bit_count() % 2 == 1) == (params["parity"] == "ODD")
    return _eval_clue_bitmask(kind, params, model, bits, size)


def _expand_and_filter(
    models: list[int],
    frontier_mask: int,
    cand: CandidateClue,
    bits: dict[str, int],
    size: int,
    *,
    max_states: int = 16384,
) -> list[int] | None:
    new_mask = cand.mask & ~frontier_mask
    new_bits = [1 << i for i in range(size * size) if new_mask & (1 << i)]
    if len(models) * (1 << len(new_bits)) > max_states:
        return None
    out: list[int] = []
    if not new_bits:
        for m in models:
            if _eval_candidate(cand, m, bits, size):
                out.append(m)
        return out

    add_vals = [0]
    for b in new_bits:
        add_vals = add_vals + [v | b for v in add_vals]
    for m in models:
        for av in add_vals:
            cand_m = m | av
            if _eval_candidate(cand, cand_m, bits, size):
                out.append(cand_m)
    return out


def _forced_coords(
    models: list[int],
    frontier_mask: int,
    rev_mask: int,
    coords: list[str],
) -> list[str]:
    if not models:
        return []
    always_true = models[0]
    possibly_true = 0
    for m in models:
        always_true &= m
        possibly_true |= m
    forced: list[str] = []
    for i, c in enumerate(coords):
        b = 1 << i
        if (rev_mask & b) or not (frontier_mask & b):
            continue
        if (always_true & b) or not (possibly_true & b):
            forced.append(c)
    return forced


def _to_encoder_pair(cand: CandidateClue) -> tuple[dict[str, Any], list[str]]:
    clue = {"id": "tmp", "type": cand.clue_type, "params": cand.params}
    reg = list(cand.region_cells) if cand.clue_type in ("EXACTLY", "AT_LEAST", "AT_MOST") else []
    return clue, reg


def _region_types_from_dict(clue_type: str, params: dict[str, Any]) -> set[str]:
    if "region_type" in params:
        return {params["region_type"]}
    if clue_type == "COMPARE_COUNT":
        return {
            params["region_1"]["region_type"],
            params["region_2"]["region_type"],
        }
    if clue_type == "COMPOUND":
        found: set[str] = set()
        for sub in params.get("clues") or []:
            found |= _region_types_from_dict(sub["type"], sub["params"])
        return found
    return set()


def _region_types_in_clue(cand: CandidateClue) -> set[str]:
    return _region_types_from_dict(cand.clue_type, cand.params)


def _attempt_build(
    size: int,
    seed: int,
    *,
    allow_extensions: bool,
    require_full_coverage: bool,
    max_compare: int,
    max_compound: int = 5,
    hard_compound: bool = True,
    force_initial_coords: list[str] | None = None,
    require_compound_initial: bool = False,
    style: str = "formal",
) -> dict[str, Any] | None:
    rng = random.Random(seed)
    coords = _row_major_coords(size)
    bits = {c: 1 << i for i, c in enumerate(coords)}
    criminals, truth = _generate_truth(size, rng)
    init = list(force_initial_coords) if force_initial_coords else _pick_initial_cells(size, rng)
    pool = _build_candidate_pool(
        size, criminals, truth, allow_extensions, rng, hard_compound=hard_compound
    )

    rev_mask = 0
    for c in init:
        rev_mask |= bits[c]
    frontier_mask = rev_mask
    models = [truth & rev_mask]
    assigned: dict[str, CandidateClue] = {}
    used_keys: set[tuple[str, int]] = set()
    compare_used = 0
    compound_used = 0
    eight_exactly_used = 0

    vm = VarManager(size)
    enc = CNFEncoder(vm)
    dpll = DPLLSolver(heuristic="default")

    def allowed_by_caps(cand: CandidateClue) -> bool:
        if cand.clue_type == "COMPARE_COUNT" and compare_used >= max_compare:
            return False
        if cand.clue_type == "COMPOUND" and compound_used >= max_compound:
            return False
        if (
            cand.clue_type == "EXACTLY"
            and len(cand.region_cells) == 8
            and cand.params["count"] == 4
            and eight_exactly_used >= 1
        ):
            return False
        return True

    # Step 0: Select initial pair (c0, c1) where neither alone forces anything,
    # together they force 1..2 cells, and (if allow_extensions) BOTH are extensions
    # so core-only initial clues leave 0 cells provable.
    small_pool = [
        c for c in pool
        if (c.mask & ~frontier_mask).bit_count() <= 6
        and not (c.clue_type in ("SAME", "DIFFERENT") and (c.mask & rev_mask))
    ]
    rng.shuffle(small_pool)
    best_init: tuple[int, CandidateClue, CandidateClue, list[int], int] | None = None
    c1_candidates = [
        c for c in small_pool
        if (not allow_extensions or c.clue_type in EXTENSION_CLUE_TYPES)
        and (not require_compound_initial or c.clue_type == "COMPOUND")
    ]
    c2_candidates = [c for c in small_pool if (not allow_extensions or c.clue_type in EXTENSION_CLUE_TYPES)]

    for it1 in c1_candidates[:75]:
        if it1.clue_type == "COMPARE_COUNT" and max_compare < 1:
            continue
        m1 = _expand_and_filter(models, frontier_mask, it1, bits, size)
        if not m1 or len(m1) > 96:
            continue
        f1 = frontier_mask | it1.mask
        if _forced_coords(m1, f1, rev_mask, coords):
            continue
        for it2 in c2_candidates[:110]:
            if (it2.clue_type, it2.mask) == (it1.clue_type, it1.mask):
                continue
            if it1.clue_type == "COMPARE_COUNT" and it2.clue_type == "COMPARE_COUNT" and max_compare < 2:
                continue
            if not (it2.mask & it1.mask & ~rev_mask):
                continue
            if (it2.mask & ~f1).bit_count() > 3:
                continue
            m12 = _expand_and_filter(m1, f1, it2, bits, size)
            if not m12:
                continue
            f12 = f1 | it2.mask
            fc = _forced_coords(m12, f12, rev_mask, coords)
            if not (1 <= len(fc) <= 2):
                continue
            m2_only = _expand_and_filter(models, frontier_mask, it2, bits, size)
            if m2_only and _forced_coords(m2_only, frontier_mask | it2.mask, rev_mask, coords):
                continue

            verdicts = {c: c in criminals for c in init}
            kb = enc.build_kb([_to_encoder_pair(it1), _to_encoder_pair(it2)], verdicts)
            num_vars = vm.primary_vars + vm.stats()["aux_vars"]
            v = vm.get_var(fc[0])
            opp = -v if fc[0] in criminals else v
            prop, _ = dpll.unit_propagate(dpll._normalise_formula(kb + [[opp]], num_vars), {})
            non_up = 1 if prop is not None else 0
            proof_bt = 0
            if non_up:
                proof_bt = min(20, dpll.solve(kb + [[opp]], num_vars).metrics.backtracks)
            sc = non_up * 100 + proof_bt * 10 + (3 - len(fc)) * 15
            if it1.clue_type != it2.clue_type:
                sc += 10
            if best_init is None or sc > best_init[0]:
                best_init = (sc, it1, it2, m12, f12)
                if non_up and proof_bt >= 1 and len(fc) == 1:
                    break
        if best_init is not None and best_init[0] >= 130:
            break

    if best_init is None:
        return None

    _, it1, it2, models, frontier_mask = best_init
    assigned[init[0]] = it1
    assigned[init[1]] = it2
    used_keys.add((it1.clue_type, it1.mask))
    used_keys.add((it2.clue_type, it2.mask))
    for it in (it1, it2):
        if it.clue_type == "COMPARE_COUNT":
            compare_used += 1
        if it.clue_type == "COMPOUND":
            compound_used += 1
        if it.clue_type == "EXACTLY" and len(it.region_cells) == 8 and it.params["count"] == 4:
            eight_exactly_used += 1

    revealed_order = list(init)
    unassigned_rev: list[str] = []

    req_clue_types = (
        set(CORE_CLUE_TYPES + EXTENSION_CLUE_TYPES)
        if allow_extensions
        else set(CORE_CLUE_TYPES)
    )
    if not require_full_coverage:
        req_clue_types = set()

    def missing_types() -> tuple[set[str], set[str]]:
        if not require_full_coverage:
            return set(), set()
        used_ct = {c.clue_type for c in assigned.values()}
        used_rt: set[str] = set()
        for c in assigned.values():
            used_rt |= _region_types_in_clue(c)
        return req_clue_types - used_ct, set(ALL_REGION_TYPES) - used_rt

    # Progressive reveal-and-assign loop
    while len(revealed_order) < size * size:
        fc = _forced_coords(models, frontier_mask, rev_mask, coords)
        if fc:
            nxt = fc[0]
            revealed_order.append(nxt)
            rev_mask |= bits[nxt]
            unassigned_rev.append(nxt)
            if len(revealed_order) == size * size:
                break
            if len(fc) > 1:
                continue

        while unassigned_rev and len(revealed_order) < size * size:
            owner = unassigned_rev.pop(0)
            need_unlock = not _forced_coords(models, frontier_mask, rev_mask, coords)
            miss_ct, miss_rt = missing_types()

            best: tuple[float, CandidateClue, list[int], int] | None = None
            rng.shuffle(pool)
            checked = 0
            for cand in pool:
                if (cand.clue_type, cand.mask) in used_keys:
                    continue
                if not allowed_by_caps(cand):
                    continue
                new_cnt = (cand.mask & ~frontier_mask).bit_count()
                if new_cnt > 4:
                    continue
                if (cand.mask & ~rev_mask) == 0:
                    continue
                if cand.clue_type in ("SAME", "DIFFERENT") and (cand.mask & rev_mask):
                    continue

                m_new = _expand_and_filter(models, frontier_mask, cand, bits, size)
                if not m_new:
                    continue
                checked += 1
                if checked > 260:
                    break

                f_new = frontier_mask | cand.mask
                fc_new = _forced_coords(m_new, f_new, rev_mask, coords)

                if need_unlock:
                    if not (1 <= len(fc_new) <= 3):
                        continue
                    # Enforce multi-clue synergy: cand alone + known verdicts must NOT force fc_new[0]
                    m_solo = _expand_and_filter([truth & rev_mask], rev_mask, cand, bits, size)
                    if m_solo and fc_new[0] in _forced_coords(m_solo, rev_mask | cand.mask, rev_mask, coords):
                        continue

                    active_pairs = [_to_encoder_pair(v) for v in assigned.values()]
                    active_pairs.append(_to_encoder_pair(cand))
                    verdicts = {c: c in criminals for c in revealed_order}
                    kb = enc.build_kb(active_pairs, verdicts)
                    num_vars = vm.primary_vars + vm.stats()["aux_vars"]
                    v_id = vm.get_var(fc_new[0])
                    opp = -v_id if fc_new[0] in criminals else v_id
                    prop, _ = dpll.unit_propagate(dpll._normalise_formula(kb + [[opp]], num_vars), {})
                    non_up = 1 if prop is not None else 0
                    proof_bt = 0
                    proof_dec = 0
                    if non_up:
                        pres = dpll.solve(kb + [[opp]], num_vars)
                        proof_bt = min(25, pres.metrics.backtracks)
                        proof_dec = min(20, pres.metrics.decisions)

                    cov_bonus = 0.0
                    if cand.clue_type in miss_ct:
                        cov_bonus += 85.0
                    if _region_types_in_clue(cand) & miss_rt:
                        cov_bonus += 60.0

                    # Deep >= 3 pair-check: reward clues where cand + ANY single existing clue still cannot force fc_new[0]
                    deep3_bonus = 0.0
                    if len(assigned) >= 2:
                        pair_forces = False
                        base_m = [truth & rev_mask]
                        for prev in assigned.values():
                            if not (prev.mask & cand.mask & ~rev_mask):
                                continue
                            m_p = _expand_and_filter(base_m, rev_mask, prev, bits, size, max_states=2048)
                            if not m_p:
                                continue
                            m_pc = _expand_and_filter(m_p, rev_mask | prev.mask, cand, bits, size, max_states=2048)
                            if m_pc and fc_new[0] in _forced_coords(m_pc, rev_mask | prev.mask | cand.mask, rev_mask, coords):
                                pair_forces = True
                                break
                        if not pair_forces:
                            deep3_bonus = 140.0

                    # Reward touching later-row unknowns while leaving earlier variables loose
                    late_overlap = sum(
                        1 for c in cand.region_cells
                        if not (rev_mask & bits[c]) and int(c[1:]) >= max(2, size - 1)
                    )
                    bottleneck_bonus = 45.0 if len(fc_new) == 1 else (15.0 if len(fc_new) == 2 else 0.0)
                    ext_bonus = 18.0 if cand.clue_type in EXTENSION_CLUE_TYPES else 0.0
                    neigh_bonus = 12.0 if "NEIGHBORS" in _region_types_in_clue(cand) else 0.0
                    score = (
                        non_up * 260.0
                        + proof_bt * 20.0
                        + proof_dec * 5.0
                        + deep3_bonus
                        + bottleneck_bonus
                        + (4 - len(fc_new)) * 18.0
                        + new_cnt * 8.0
                        + late_overlap * 6.0
                        + cov_bonus
                        + ext_bonus
                        + neigh_bonus
                    )
                    if best is None or score > best[0]:
                        best = (score, cand, m_new, f_new)
                        if non_up and proof_bt >= 2 and deep3_bonus > 0 and len(fc_new) <= 2 and cov_bonus >= 0:
                            break
                else:
                    # Non-forcing tightening clue on intermediate step using normalized Info Gain
                    if fc_new:
                        continue
                    denom = max(1, len(models) * (1 << new_cnt))
                    if len(m_new) >= denom:
                        continue
                    ig = 1.0 - (len(m_new) / denom)
                    cov_bonus = 0.0
                    if cand.clue_type in miss_ct:
                        cov_bonus += 70.0
                    if _region_types_in_clue(cand) & miss_rt:
                        cov_bonus += 50.0
                    score = (
                        ig * 90.0
                        + new_cnt * 12.0
                        + (15.0 if cand.is_loose else 0.0)
                        + cov_bonus
                        + (15.0 if cand.clue_type in EXTENSION_CLUE_TYPES else 0.0)
                    )
                    if best is None or score > best[0]:
                        best = (score, cand, m_new, f_new)
                        if new_cnt >= 1 and cov_bonus > 0:
                            break

            if best is None:
                # Relaxed fallback (still enforces non-zero unlock if needed)
                for cand in pool:
                    if (cand.clue_type, cand.mask) in used_keys:
                        continue
                    if not allowed_by_caps(cand):
                        continue
                    if (cand.mask & ~frontier_mask).bit_count() > 5:
                        continue
                    if (cand.mask & ~rev_mask) == 0:
                        continue
                    m_new = _expand_and_filter(models, frontier_mask, cand, bits, size, max_states=32768)
                    if not m_new:
                        continue
                    f_new = frontier_mask | cand.mask
                    fc_new = _forced_coords(m_new, f_new, rev_mask, coords)
                    if not need_unlock or fc_new:
                        best = (0.0, cand, m_new, f_new)
                        break

            if best is None:
                return None

            _, chosen, models, frontier_mask = best
            assigned[owner] = chosen
            used_keys.add((chosen.clue_type, chosen.mask))
            if chosen.clue_type == "COMPARE_COUNT":
                compare_used += 1
            if chosen.clue_type == "COMPOUND":
                compound_used += 1
            if chosen.clue_type == "EXACTLY" and len(chosen.region_cells) == 8 and chosen.params["count"] == 4:
                eight_exactly_used += 1
            if _forced_coords(models, frontier_mask, rev_mask, coords):
                break

    if len(revealed_order) < size * size:
        return None

    # Assign leftover cells (revealed at final wave/step, never needed to unlock earlier steps)
    leftover = [c for c in coords if c not in assigned]
    for idx, c in enumerate(leftover):
        miss_ct, miss_rt = missing_types()
        if idx == len(leftover) - 1 and require_full_coverage and "FACT" in miss_ct:
            target = init[0]
            assigned[c] = CandidateClue(
                "FACT",
                {"target": target, "status": "CRIMINAL" if target in criminals else "INNOCENT"},
                (target,),
                bits[target],
                False,
            )
            continue

        chosen_left: CandidateClue | None = None
        for cand in pool:
            if (cand.clue_type, cand.mask) in used_keys:
                continue
            if not allowed_by_caps(cand):
                continue
            if cand.clue_type in miss_ct or (_region_types_in_clue(cand) & miss_rt):
                chosen_left = cand
                break
        if chosen_left is None:
            for cand in pool:
                if (cand.clue_type, cand.mask) not in used_keys and allowed_by_caps(cand):
                    chosen_left = cand
                    break
        if chosen_left is None:
            return None
        assigned[c] = chosen_left
        used_keys.add((chosen_left.clue_type, chosen_left.mask))
        if chosen_left.clue_type == "COMPARE_COUNT":
            compare_used += 1
        if chosen_left.clue_type == "COMPOUND":
            compound_used += 1

    # Global uniqueness closure WITHOUT verdict unit clauses:
    # Only mutate clues on the late-revealed leftover cells (or last revealed cells) so earlier deduction order stays intact.
    dlis_solver = DPLLSolver(heuristic="dlis")
    tail_slots = leftover if leftover else [revealed_order[-1]]
    for _ in range(6):
        full_pairs = [_to_encoder_pair(assigned[c]) for c in coords]
        full_kb = enc.build_kb(full_pairs, {})
        num_vars = vm.primary_vars + vm.stats()["aux_vars"]
        block = [-vm.get_var(c) if c in criminals else vm.get_var(c) for c in coords]
        alt_res = dlis_solver.solve(full_kb + [block], num_vars)
        if alt_res.status == "UNSAT":
            break
        alt_model = sum(
            bits[c] for c in coords if alt_res.model[vm.get_var(c)]
        )
        # Try replacing a tail clue (preserving coverage) with one that refutes alt_model
        replaced = False
        for slot in tail_slots:
            old = assigned[slot]
            if old.clue_type == "FACT" and require_full_coverage:
                continue
            for cand in pool:
                if (cand.clue_type, cand.mask) in used_keys:
                    continue
                if not allowed_by_caps(cand):
                    continue
                if _eval_candidate(cand, alt_model, bits, size):
                    continue
                # Check coverage preserved if required
                assigned[slot] = cand
                miss_ct, miss_rt = missing_types()
                if not miss_ct and not miss_rt:
                    used_keys.add((cand.clue_type, cand.mask))
                    if cand.clue_type == "COMPARE_COUNT":
                        compare_used += 1
                    if cand.clue_type == "COMPOUND":
                        compound_used += 1
                    replaced = True
                    break
                assigned[slot] = old
            if replaced:
                break
        if not replaced:
            return None
    else:
        return None

    # Final full-coverage safety check
    miss_ct, miss_rt = missing_types()
    if miss_ct or miss_rt:
        return None

    roster = ROSTERS[size]
    cells = []
    for i, coord in enumerate(coords):
        name, role = roster[i]
        cand = assigned[coord]
        cells.append(
            {
                "coord": coord,
                "name": name,
                "role": role,
                "secret_role": "CRIMINAL" if coord in criminals else "INNOCENT",
                "is_revealed_initially": coord in init,
                "clue": {
                    "id": f"clue_{coord}",
                    "type": cand.clue_type,
                    "params": cand.params,
                    "description": format_clue_description(cand.clue_type, cand.params, style=style),
                },
            }
        )
    return {
        "puzzle_id": f"gen_{size}x{size}_{seed}",
        "size": size,
        "cells": cells,
    }


def _verify_extensions_non_redundant(document: dict[str, Any]) -> bool:
    """Ensure removing all extension clues leaves >1 model and stalls at KB_0."""
    size = document["size"]
    board = Board(document)
    vm = VarManager(size)
    enc = CNFEncoder(vm)
    solver = DPLLSolver(heuristic="dlis")

    core_cells = [c for c in document["cells"] if c["clue"]["type"] in CORE_CLUE_TYPES]
    core_pairs = [
        (
            c["clue"],
            board.get_region_cells(c["clue"]["params"])
            if c["clue"]["type"] in ("EXACTLY", "AT_LEAST", "AT_MOST")
            else [],
        )
        for c in core_cells
    ]
    core_formula = enc.build_kb(core_pairs, {})
    nv_core = vm.primary_vars + vm.stats()["aux_vars"]
    block = [
        -vm.get_var(c["coord"]) if c["secret_role"] == "CRIMINAL" else vm.get_var(c["coord"])
        for c in document["cells"]
    ]
    if solver.solve(core_formula + [block], nv_core).status != "SAT":
        return False

    vm_init = VarManager(size)
    enc_init = CNFEncoder(vm_init)
    init_core = [
        c for c in document["cells"]
        if c["is_revealed_initially"] and c["clue"]["type"] in CORE_CLUE_TYPES
    ]
    init_pairs = [
        (
            c["clue"],
            board.get_region_cells(c["clue"]["params"])
            if c["clue"]["type"] in ("EXACTLY", "AT_LEAST", "AT_MOST")
            else [],
        )
        for c in init_core
    ]
    init_verdicts = {
        c["coord"]: c["secret_role"] == "CRIMINAL"
        for c in document["cells"]
        if c["is_revealed_initially"]
    }
    init_formula = enc_init.build_kb(init_pairs, init_verdicts)
    nv_init = vm_init.primary_vars + vm_init.stats()["aux_vars"]
    for c in document["cells"]:
        if c["is_revealed_initially"]:
            continue
        v = vm_init.get_var(c["coord"])
        if solver.solve(init_formula + [[-v]], nv_init).status == "UNSAT":
            return False
        if solver.solve(init_formula + [[v]], nv_init).status == "UNSAT":
            return False
    return True


def _verify_semantics(document: dict[str, Any]) -> bool:
    evaluator = DirectSemanticEvaluator()
    assignment = {
        c["coord"]: c["secret_role"] == "CRIMINAL"
        for c in document["cells"]
    }
    board = Board(document)
    for c in document["cells"]:
        clue = c["clue"]
        reg = (
            board.get_region_cells(clue["params"])
            if clue["type"] in ("EXACTLY", "AT_LEAST", "AT_MOST")
            else []
        )
        if not evaluator.evaluate(clue, reg, assignment):
            return False
    return True


def _weakening_candidates(
    clue: dict[str, Any],
    size: int,
    criminals: set[str],
    allow_extensions: bool,
) -> list[tuple[str, dict[str, Any]]]:
    """Generate strictly weaker true clues for Phase 3B redundancy pruning."""
    kind = clue["type"]
    params = clue["params"]
    out: list[tuple[str, dict[str, Any]]] = []
    if kind == "EXACTLY":
        cells = resolve_region(size, params)
        m = len(cells)
        cnt = params["count"]
        base_reg = {k: v for k, v in params.items() if k != "count"}
        out.append(("AT_LEAST", {**base_reg, "count": cnt}))
        out.append(("AT_MOST", {**base_reg, "count": cnt}))
        if cnt >= 2:
            out.append(("AT_LEAST", {**base_reg, "count": cnt - 1}))
        if cnt <= m - 2:
            out.append(("AT_MOST", {**base_reg, "count": cnt + 1}))
        if allow_extensions and 2 <= m <= 8:
            par = "ODD" if cnt % 2 else "EVEN"
            out.append(("PARITY", {**base_reg, "parity": par}))
            wrong_k = cnt + 1 if cnt + 1 < m else cnt - 1
            if 0 < wrong_k < m:
                out.append((
                    "COMPOUND",
                    {"op": "NOT", "clues": [{"type": "EXACTLY", "params": {**base_reg, "count": wrong_k}}]},
                ))
    elif kind == "AT_LEAST":
        cnt = params["count"]
        if cnt >= 2:
            base_reg = {k: v for k, v in params.items() if k != "count"}
            out.append(("AT_LEAST", {**base_reg, "count": cnt - 1}))
    elif kind == "AT_MOST":
        cells = resolve_region(size, params)
        cnt = params["count"]
        if cnt <= len(cells) - 2:
            base_reg = {k: v for k, v in params.items() if k != "count"}
            out.append(("AT_MOST", {**base_reg, "count": cnt + 1}))
    return out


def _hardness_objective(report: DifficultyReport) -> float:
    return (
        report.score
        + report.non_up_ratio * 20.0
        + report.deep_clue_steps * 2.5
        + min(15.0, report.backtracks_default * 0.03)
    )


def prune_and_weaken_puzzle(
    document: dict[str, Any],
    *,
    allow_extensions: bool = False,
    require_full_coverage: bool = False,
    require_compound_initial: bool = False,
    max_runtime_ms: float = 2000.0,
    style: str = "formal",
) -> tuple[dict[str, Any], DifficultyReport]:
    """Phase 3B: Weaken easy/redundant clues while preserving uniqueness and no-guess solvability."""
    best_doc = json.loads(json.dumps(document))
    best_rep = score_puzzle(best_doc, check_dlis=False, verify_uniqueness=True, measure_minimality=False)
    best_obj = _hardness_objective(best_rep)
    size = best_doc["size"]
    criminals = {c["coord"] for c in best_doc["cells"] if c["secret_role"] == "CRIMINAL"}
    req_ct = set(CORE_CLUE_TYPES + EXTENSION_CLUE_TYPES) if allow_extensions else set(CORE_CLUE_TYPES)

    # Prioritize clues causing 1-support UP steps or unused clues
    easy_coords = [
        s.coord for s in best_rep.hint_sequence
        if len(s.support) == 1 and not s.non_up
    ]
    used_support = {cid for s in best_rep.hint_sequence for cid in s.support}
    unused_coords = [
        c["coord"] for c in best_doc["cells"]
        if c["clue"]["id"] not in used_support
    ]
    candidate_slots = list(dict.fromkeys(unused_coords + easy_coords))[:10]
    coord_to_idx = {c["coord"]: i for i, c in enumerate(best_doc["cells"])}

    for slot in candidate_slots:
        idx = coord_to_idx[slot]
        if (
            require_compound_initial
            and best_doc["cells"][idx]["is_revealed_initially"]
            and best_doc["cells"][idx]["clue"]["type"] == "COMPOUND"
        ):
            continue
        old_clue = json.loads(json.dumps(best_doc["cells"][idx]["clue"]))
        if old_clue["type"] == "FACT" and require_full_coverage:
            continue
        for new_type, new_params in _weakening_candidates(old_clue, size, criminals, allow_extensions):
            trial_doc = json.loads(json.dumps(best_doc))
            trial_doc["cells"][idx]["clue"] = {
                "id": old_clue["id"],
                "type": new_type,
                "params": new_params,
                "description": format_clue_description(new_type, new_params, style=style),
            }
            if require_full_coverage:
                used_ct = {c["clue"]["type"] for c in trial_doc["cells"]}
                used_rt: set[str] = set()
                for c in trial_doc["cells"]:
                    used_rt |= _region_types_from_dict(c["clue"]["type"], c["clue"]["params"])
                if req_ct - used_ct or set(ALL_REGION_TYPES) - used_rt:
                    continue
            try:
                if not _verify_semantics(trial_doc):
                    continue
                if allow_extensions and not _verify_extensions_non_redundant(trial_doc):
                    continue
            except Exception:
                continue

            rep = score_puzzle(trial_doc, check_dlis=False, verify_uniqueness=True, measure_minimality=False)
            if rep.status != "SOLVED" or rep.uniqueness != "UNIQUE":
                continue
            if rep.runtime_ms_default > max_runtime_ms:
                continue
            obj = _hardness_objective(rep)
            if obj > best_obj + 0.05:
                best_doc = trial_doc
                best_rep = rep
                best_obj = obj
                break

    final_rep = score_puzzle(
        best_doc, path=best_doc["puzzle_id"], check_dlis=True, verify_uniqueness=True, measure_minimality=True
    )
    return best_doc, final_rep


def generate_hard_puzzle(
    *,
    puzzle_id: str,
    size: int,
    allow_extensions: bool = False,
    require_full_coverage: bool = False,
    min_score: float = 60.0,
    min_multi_clue_ratio: float = 0.45,
    min_backtracks_default: int = 10,
    min_non_up_steps: int = 1,
    min_deep_clue_steps: int = 0,
    min_dlis_bt_reduction_ratio: float = 0.0,
    max_runtime_ms: float = 2000.0,
    max_compare: int | None = None,
    max_compound: int = 5,
    hard_compound: bool = True,
    force_initial_coords: list[str] | None = None,
    require_compound_initial: bool = False,
    prune: bool = True,
    style: str = "formal",
    seed_start: int = 1000,
    max_attempts: int = 80,
) -> tuple[dict[str, Any], DifficultyReport, int]:
    """Search across deterministic seeds to produce a verified Hard/Expert puzzle."""
    if max_compare is None:
        max_compare = 2

    best_strict: tuple[float, dict[str, Any], DifficultyReport, int] | None = None
    best_fallback: tuple[float, dict[str, Any], DifficultyReport, int] | None = None

    for offset in range(max_attempts):
        seed = seed_start + offset
        doc = _attempt_build(
            size,
            seed,
            allow_extensions=allow_extensions,
            require_full_coverage=require_full_coverage,
            max_compare=max_compare,
            max_compound=max_compound,
            hard_compound=hard_compound,
            force_initial_coords=force_initial_coords,
            require_compound_initial=require_compound_initial,
            style=style,
        )
        if doc is None:
            continue
        doc["puzzle_id"] = puzzle_id

        try:
            if not _verify_semantics(doc):
                continue
        except Exception:
            continue

        if allow_extensions and not _verify_extensions_non_redundant(doc):
            continue

        report = score_puzzle(
            doc, path=puzzle_id, check_dlis=True, verify_uniqueness=True, measure_minimality=False
        )
        if report.status != "SOLVED" or report.uniqueness != "UNIQUE":
            continue
        if report.runtime_ms_default > max_runtime_ms or report.runtime_ms_dlis > max_runtime_ms:
            continue

        bt_red = (
            (report.backtracks_default - report.backtracks_dlis) / report.backtracks_default
            if report.backtracks_default > 0
            else 0.0
        )
        rank = (
            report.score
            + min(20.0, report.backtracks_default * 0.05)
            + report.non_up_ratio * 15.0
            + report.deep_clue_steps * 2.0
            + bt_red * 10.0
        )

        if best_fallback is None or rank > best_fallback[0]:
            best_fallback = (rank, doc, report, seed)

        meets = (
            report.score >= min_score
            and report.multi_clue_ratio >= min_multi_clue_ratio
            and report.backtracks_default >= min_backtracks_default
            and report.non_up_steps >= min_non_up_steps
            and report.deep_clue_steps >= min_deep_clue_steps
            and bt_red >= min_dlis_bt_reduction_ratio
        )
        if meets:
            if best_strict is None or rank > best_strict[0]:
                best_strict = (rank, doc, report, seed)
                if offset >= 15 and report.score >= min_score + 4.0:
                    break

    chosen = best_strict if best_strict is not None else best_fallback
    if chosen is None:
        raise RuntimeError(
            f"Failed to generate valid puzzle {puzzle_id} (size={size}) in {max_attempts} attempts"
        )
    _, doc, report, seed = chosen
    if prune:
        doc, report = prune_and_weaken_puzzle(
            doc,
            allow_extensions=allow_extensions,
            require_full_coverage=require_full_coverage,
            require_compound_initial=require_compound_initial,
            max_runtime_ms=max_runtime_ms,
            style=style,
        )
    else:
        report = score_puzzle(doc, path=puzzle_id, check_dlis=True, verify_uniqueness=True, measure_minimality=True)
    return doc, report, seed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--puzzle-id", required=True)
    parser.add_argument("--size", type=int, choices=[3, 4, 5], required=True)
    parser.add_argument("--extensions", action="store_true")
    parser.add_argument("--full-coverage", action="store_true")
    parser.add_argument("--min-score", type=float, default=60.0)
    parser.add_argument("--min-multi", type=float, default=0.45)
    parser.add_argument("--min-bt", type=int, default=10)
    parser.add_argument("--min-non-up", type=int, default=1)
    parser.add_argument("--max-rt", type=float, default=2000.0)
    parser.add_argument("--max-compound", type=int, default=5)
    parser.add_argument("--style", choices=["formal", "detective"], default="formal")
    parser.add_argument("--no-prune", action="store_true")
    parser.add_argument("--seed-start", type=int, default=1000)
    parser.add_argument("--max-attempts", type=int, default=80)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)

    doc, report, used_seed = generate_hard_puzzle(
        puzzle_id=args.puzzle_id,
        size=args.size,
        allow_extensions=args.extensions,
        require_full_coverage=args.full_coverage,
        min_score=args.min_score,
        min_multi_clue_ratio=args.min_multi,
        min_backtracks_default=args.min_bt,
        min_non_up_steps=args.min_non_up,
        max_runtime_ms=args.max_rt,
        max_compound=args.max_compound,
        prune=not args.no_prune,
        style=args.style,
        seed_start=args.seed_start,
        max_attempts=args.max_attempts,
    )
    print(
        f"Generated {args.puzzle_id} (seed={used_seed}): score={report.score} ({report.tier}) "
        f"multi={report.multi_clue_steps}/{report.hidden_cells} non_up={report.non_up_steps}/{report.hidden_cells} "
        f"def_bt={report.backtracks_default} ({report.runtime_ms_default:.1f}ms) "
        f"dlis_bt={report.backtracks_dlis} ({report.runtime_ms_dlis:.1f}ms)"
    )
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
