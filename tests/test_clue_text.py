"""Pure-Python unit tests for clue localization, Vietnamese strings, and professions."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.gui.core.clue_text import clue_text
from src.gui.core.models import ClueView, VerdictResult
from src.gui.core.strings import UI
from src.gui.core.vietnamese import PROFESSIONS


@pytest.fixture(autouse=True)
def _restore_locale():
    previous = UI.locale
    yield
    UI.locale = previous


def _clue(kind: str, params: dict, text: str = "Fallback prose.", region: list[str] | None = None) -> ClueView:
    return ClueView("c1", "A1", kind, text, region or [], params)


def test_all_nine_clue_types_localize_in_english_and_vietnamese():
    cases = [
        (
            _clue("FACT", {"target": "B2", "status": "CRIMINAL"}, "B2 là Tội phạm."),
            "B2 is criminal.",
            "B2 là tội phạm.",
        ),
        (
            _clue("SAME", {"targets": ["A1", "B2"]}, "A1 và B2 cùng thân phận."),
            "A1 and B2 have the same status.",
            "A1 và B2 cùng thân phận.",
        ),
        (
            _clue("DIFFERENT", {"targets": ["A1", "C3"]}, "A1 và C3 khác thân phận."),
            "A1 and C3 have different statuses.",
            "A1 và C3 khác thân phận.",
        ),
        (
            _clue("EXACTLY", {"count": 2, "region_type": "ROW", "region_value": 1}, "Hàng 1 có đúng 2 Tội phạm."),
            "Exactly 2 criminals in row 1.",
            "Trong hàng 1 có đúng 2 tội phạm.",
        ),
        (
            _clue("AT_LEAST", {"count": 1, "region_type": "COL", "region_value": "B"}, "Cột B có ít nhất 1 Tội phạm."),
            "At least 1 criminal in column B.",
            "Trong cột B có ít nhất 1 tội phạm.",
        ),
        (
            _clue("AT_MOST", {"count": 3, "region_type": "NEIGHBORS", "region_value": "B2"}, "Quanh B2 có nhiều nhất 3 Tội phạm."),
            "At most 3 criminals in the neighbors of B2.",
            "Trong các ô quanh B2 có nhiều nhất 3 tội phạm.",
        ),
        (
            _clue("PARITY", {"parity": "ODD", "region_type": "EXPLICIT", "region_value": ["A1", "B1"]}, "Số tội phạm lẻ."),
            "The number of criminals in cells A1, B1 is odd.",
            "Số tội phạm trong nhóm ô A1, B1 là số lẻ.",
        ),
        (
            _clue(
                "COMPARE_COUNT",
                {
                    "region_1": {"region_type": "ROW", "region_value": 1},
                    "op": ">",
                    "region_2": {"region_type": "COL", "region_value": "C"},
                },
                "Hàng 1 nhiều tội phạm hơn cột C.",
            ),
            "The number of criminals in row 1 is greater than the number in column C.",
            "Số tội phạm trong hàng 1 lớn hơn số tội phạm trong cột C.",
        ),
        (
            _clue(
                "COMPOUND",
                {
                    "op": "IMPLIES",
                    "clues": [
                        {"type": "FACT", "params": {"target": "A2", "status": "CRIMINAL"}},
                        {"type": "FACT", "params": {"target": "B2", "status": "INNOCENT"}},
                    ],
                },
                "Nếu A2 là Tội phạm thì B2 vô tội.",
            ),
            "If (A2 is criminal), then (B2 is innocent).",
            "Nếu (A2 là tội phạm) thì (B2 là người vô tội).",
        ),
    ]

    for clue, expected_en, expected_vi in cases:
        UI.locale = "en"
        assert clue_text(clue) == expected_en

        # Force generation in Vietnamese by passing an English source text.
        english_source = ClueView(clue.id, clue.owner, clue.type, expected_en, clue.region, clue.params)
        UI.locale = "vi"
        assert clue_text(english_source) == expected_vi


def test_exactly_zero_uses_natural_phrasing():
    clue_vi_src = _clue("EXACTLY", {"count": 0, "region_type": "ROW", "region_value": 2}, "Hàng 2 không có tội phạm.")
    UI.locale = "en"
    assert clue_text(clue_vi_src) == "No criminals in row 2."

    clue_en_src = _clue("EXACTLY", {"count": 0, "region_type": "ROW", "region_value": 2}, "No criminals in row 2.")
    UI.locale = "vi"
    assert clue_text(clue_en_src) == "Trong hàng 2 không có tội phạm nào."


@pytest.mark.parametrize("op", ["AND", "OR"])
@pytest.mark.parametrize("arity", [3, 4])
def test_compound_n_ary_and_or_preserves_all_subclauses(op, arity):
    coords = ["A1", "B1", "C1", "A2"][:arity]
    sub_clues = [
        {"type": "FACT", "params": {"target": coord, "status": "CRIMINAL" if idx % 2 == 0 else "INNOCENT"}}
        for idx, coord in enumerate(coords)
    ]

    UI.locale = "vi"
    rendered_vi = clue_text(_clue("COMPOUND", {"op": op, "clues": sub_clues}, "English compound source."))
    for coord in coords:
        assert coord in rendered_vi
    assert rendered_vi.startswith("Tất cả đều đúng:" if op == "AND" else "Ít nhất một mệnh đề đúng:")

    UI.locale = "en"
    rendered_en = clue_text(_clue("COMPOUND", {"op": op, "clues": sub_clues}, "Nguồn tiếng Việt."))
    for coord in coords:
        assert coord in rendered_en
    assert rendered_en.startswith("All are true:" if op == "AND" else "At least one is true:")


def test_compound_nested_depth_two_and_unary_not():
    nested = {
        "op": "XOR",
        "clues": [
            {"type": "COMPOUND", "params": {"op": "NOT", "clues": [{"type": "FACT", "params": {"target": "A1", "status": "CRIMINAL"}}]}},
            {
                "type": "COMPOUND",
                "params": {
                    "op": "AND",
                    "clues": [
                        {"type": "FACT", "params": {"target": "B1", "status": "INNOCENT"}},
                        {"type": "FACT", "params": {"target": "B2", "status": "CRIMINAL"}},
                        {"type": "FACT", "params": {"target": "C1", "status": "INNOCENT"}},
                    ],
                },
            },
        ],
    }

    UI.locale = "vi"
    vi_out = clue_text(_clue("COMPOUND", nested, "English nested source."))
    assert all(coord in vi_out for coord in ("A1", "B1", "B2", "C1"))
    assert "Mệnh đề sau sai:" in vi_out
    assert "Tất cả đều đúng:" in vi_out

    UI.locale = "en"
    en_out = clue_text(_clue("COMPOUND", nested, "Nguồn lồng nhau tiếng Việt."))
    assert all(coord in en_out for coord in ("A1", "B1", "B2", "C1"))
    assert "It is false that" in en_out
    assert "All are true:" in en_out


def test_empty_explicit_region_has_no_trailing_space():
    parity_en = _clue("PARITY", {"parity": "EVEN", "region_type": "EXPLICIT", "region_value": []}, "English source.")
    UI.locale = "vi"
    vi_parity = clue_text(parity_en)
    assert vi_parity == "Số tội phạm trong nhóm ô rỗng là số chẵn."
    assert "nhóm ô  " not in vi_parity

    parity_vi = _clue("PARITY", {"parity": "EVEN", "region_type": "EXPLICIT", "region_value": []}, "Nguồn tiếng Việt.")
    UI.locale = "en"
    en_parity = clue_text(parity_vi)
    assert en_parity == "The number of criminals in the empty region is even."
    assert "cells  " not in en_parity

    compare = _clue(
        "COMPARE_COUNT",
        {
            "region_1": {"region_type": "EXPLICIT", "region_value": []},
            "op": "=",
            "region_2": {"region_type": "ROW", "region_value": 1},
        },
        "English source.",
    )
    UI.locale = "vi"
    assert clue_text(compare) == "Số tội phạm trong nhóm ô rỗng bằng số tội phạm trong hàng 1."


def test_latin1_vietnamese_diacritics_recognized_without_rewriting():
    # Uses only Latin-1 diacritics (à, ó) that were missed by [ăđơưạ-ỹ].
    short_vi = _clue("EXACTLY", {"count": 2, "region_type": "ROW", "region_value": 1}, "Hàng 1 có 2 người.")
    UI.locale = "vi"
    assert clue_text(short_vi) == "Hàng 1 có 2 người."

    UI.locale = "en"
    assert clue_text(short_vi) == "Exactly 2 criminals in row 1."


def test_authored_prose_without_params_falls_back_cleanly():
    prose = ClueView("c-custom", "A1", "PARITY", "Custom authored clue without params.")
    UI.locale = "vi"
    assert clue_text(prose) == "Custom authored clue without params."


def test_all_puzzle_roles_have_vietnamese_translations():
    puzzles_dir = Path(__file__).resolve().parents[1] / "data" / "puzzles"
    roles = {
        cell["role"]
        for path in puzzles_dir.rglob("*.json")
        for cell in json.loads(path.read_text(encoding="utf-8")).get("cells", [])
        if "role" in cell
    }
    assert roles
    missing = sorted(roles - set(PROFESSIONS))
    assert missing == []


def test_vietnamese_verdict_message_preserves_role_and_support_and_timeout_is_localized():
    UI.locale = "vi"
    result = VerdictResult(
        "ACCEPTED",
        "A2",
        "A2 → CRIMINAL (proved by clue_A1, clue_B1)",
        support=["clue_A1", "clue_B1"],
        verdict="criminal",
    )
    message = UI.verdict_message(result)
    assert "A2" in message
    assert "TỘI PHẠM" in message
    assert "clue_A1, clue_B1" in message

    # Fallback parsing when backend returns VerdictResult without explicit verdict field.
    legacy = VerdictResult("ACCEPTED", "C3", "C3 is proved INNOCENT", support=["clue_A1"])
    legacy_msg = UI.verdict_message(legacy)
    assert "C3" in legacy_msg and "VÔ TỘI" in legacy_msg and "clue_A1" in legacy_msg

    assert "quá thời gian" in UI.timeout_message.lower()
    UI.locale = "en"
    assert UI.timeout_message == "The backend timed out. The previous public state has been kept."
