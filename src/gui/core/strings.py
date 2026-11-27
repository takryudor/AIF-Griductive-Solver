"""English and Vietnamese vocabulary for the desktop interface."""
from dataclasses import dataclass, replace
import re
from .vietnamese import PROFESSIONS, TEXT

@dataclass(frozen=True)
class Strings:
    loaded: str = "Loaded"
    auto_started: str = "Auto Solve started."
    auto_paused: str = "Auto Solve paused."
    verdict_attempt: str = "Verdict attempt"
    appearance: str = "Appearance"
    stats: str = "Investigation Stats"
    moves: str = "Moves"
    rejected: str = "Rejected"
    hints: str = "Hints"
    left_region: str = "Left region"
    right_region: str = "Right region"
    no_clues: str = "NO REVEALED CLUES"
    next_deduction: str = "NEXT DEDUCTION"
    uncover: str = "Select a face-down card to prove a verdict and uncover its clue."
    inspect: str = "Click any clue above to inspect its region, or press Ctrl+H for a logical hint."
    support: str = "Proved by"
    language: str = "Language"
    system: str = "System"
    dark: str = "Dark"
    off: str = "Off"
    fast: str = "Fast"
    slow: str = "Slow"
    title: str = "Griductive Solver"
    course: str = "CSC14003 · VNU-HCM"
    tagline: str = "Every verdict needs a reason."
    phase: str = "PHASE 2 · LOGIC INVESTIGATION"
    play: str = "Play"
    continue_game: str = "Continue"
    load: str = "Load"
    load_puzzle: str = "Load Puzzle…"
    load_file: str = "Load from file…"
    watch_auto: str = "Watch Auto Solve"
    how_to: str = "How to Play"
    settings: str = "Settings"
    about: str = "About"
    quit: str = "Quit"
    back: str = "Back"
    menu: str = "Menu"
    resume: str = "Resume"
    restart: str = "Restart"
    hint: str = "Hint"
    auto_solve: str = "Auto Solve"
    pause: str = "Pause"
    step: str = "Step"
    elapsed_time: str = "Elapsed time"
    solved_cards: str = "Solved cards"
    thinking: str = "Thinking…"
    solved: str = "Solved: {count}/{total}"
    counters: str = "Moves {moves}  ·  Rejected {rejected}  ·  Hints {hints}"
    investigation: str = "Investigation board"
    clues: str = "Revealed Clues"
    clue_help: str = "Select a clue to inspect its region. Select again to clear."
    trace: str = "Deduction Trace"
    copy: str = "Copy"
    export: str = "Export"
    export_trace: str = "Export Trace"
    screenshot: str = "Save Screenshot"
    pause_title: str = "Investigation paused"
    new_puzzle: str = "New Puzzle"
    change_size: str = "Change Grid Size"
    main_menu: str = "Main Menu"
    cancel: str = "Cancel"
    confirm: str = "Confirm"
    criminal: str = "Criminal"
    innocent: str = "Innocent"
    unknown: str = "Unknown"
    criminal_badge: str = "! [CRIMINAL]"
    innocent_badge: str = "✓ [INNOCENT]"
    hidden_badge: str = "? [HIDDEN]"
    highlight_clue: str = "Highlight clue region"
    clue_hidden: str = "Clue hidden"
    confirm_verdict: str = "Confirm {verdict}?"
    no_clue: str = "No public clue is available."
    puzzle_select: str = "Choose an investigation"
    custom_game: str = "Make it your own"
    grid_size: str = "Grid size"
    difficulty: str = "Difficulty"
    seed: str = "Seed"
    random: str = "Random"
    start: str = "Start investigation"
    easy: str = "Easy"
    medium: str = "Medium"
    hard: str = "Hard"
    residents: str = "{count} residents · {size} × {size}"
    revealed_count: str = "{count} cards initially face-up"
    presentation: str = "Presentation Mode"
    reload_faces: str = "Reload Faces"
    font_scale: str = "Font scale"
    shortcuts: str = "Keyboard Shortcuts"
    file_menu: str = "File"
    game_menu: str = "Game"
    view_menu: str = "View"
    help_menu: str = "Help"
    error: str = "Operation could not be completed"
    keep_state: str = "Your current puzzle has been kept."
    timeout_message: str = "The backend timed out. The previous public state has been kept."
    discard_title: str = "Leave this investigation?"
    discard_message: str = "Your current progress will be discarded."
    reset: str = "Reset to defaults"
    animation_speed: str = "Animation duration (250 ms = 1×)"
    auto_delay: str = "Auto-solve delay"
    reduced_motion: str = "Reduced motion"
    retro_effect: str = "Retro effect"
    tooltips: str = "Show tooltips"
    confirm_before: str = "Confirm before verdict"
    presentation_default: str = "Start in presentation mode"
    default_size: str = "Default grid size"
    default_difficulty: str = "Default difficulty"
    theme: str = "Theme"
    toggle_theme: str = "Toggle theme"
    appearance_controls: str = "Appearance & controls"
    puzzle_defaults: str = "Puzzle defaults"
    best_times: str = "Best times"
    verdict_outcomes: str = "Verdict outcomes"
    light: str = "Light"
    small: str = "Small"
    normal: str = "Normal"
    large: str = "Large"
    developer: str = "Developer"
    latency: str = "Artificial backend latency (ms)"
    best_time: str = "Best {size}×{size}: {time}"
    no_record: str = "No completed investigation yet"
    complete: str = "Investigation complete"
    play_again: str = "Play Again"
    summary: str = "Time {time} · Moves {moves} · Rejected {rejected} · Hints {hints}"
    ready: str = "Investigation ready. Prove a verdict using revealed clues."
    accepted_explanation: str = "The verdict is forced. Reveal the status and clue."
    not_provable_explanation: str = "Neither status is forced. Nothing is revealed."
    contradicted_explanation: str = "The opposite status is forced. Nothing is revealed."
    no_step: str = "No further provable move is available."
    solved_message: str = "All cards resolved. Investigation complete."
    inconsistent_message: str = "Revealed knowledge is inconsistent. Restart or load another puzzle."
    extra_size: str = "Extra size {size}×{size}: a stress test beyond the course's core sizes."
    image_filter: str = "PNG image (*.png)"
    puzzle_filter: str = "Puzzle JSON (*.json);;All files (*)"
    trace_filter: str = "Text trace (*.txt);;JSON trace (*.json)"
    saved: str = "Saved {path}"
    version: str = "Version 1.0 · Phase 2"
    team: str = "Project team"
    team_members: tuple[tuple[str, str, str], ...] = (
        ("Dương Phan Minh Trí", "24120470", "Logic and CNF encoding"),
        ("Võ Lân Tuấn", "24120240", "DPLL SAT solver"),
        ("Phạm Anh Tuấn", "24120238", "Game engine and deductive agent"),
        ("Võ Nguyễn Việt Hoàng", "24120249", "GUI and video demo"),
        ("Lê Tấn Dũng", "24120290", "Puzzles, QA and benchmarks"),
    )
    license: str = "Built with PySide6 (LGPL) and a DPLL SAT solver."
    help_text: str = """<h2>Reason before you reveal</h2><p>Each resident is criminal or innocent. Every revealed clue is true. Never guess: a verdict must follow from public knowledge.</p><h3>Clue glossary</h3><p><b>FACT</b>: A2 is innocent.<br><b>SAME</b>: A1 and B2 have the same status.<br><b>DIFFERENT</b>: A1 and B2 have different statuses.<br><b>EXACTLY</b>: exactly 2 criminals in row 1.<br><b>AT_LEAST</b>: at least 1 criminal in column B.<br><b>AT_MOST</b>: at most 3 criminals among B2's neighbors.<br><b>PARITY</b>: the number of criminals in a region is even or odd.<br><b>COMPARE_COUNT</b>: compare the number of criminals in two regions.<br><b>COMPOUND</b>: combine sub-clues with logical operators (AND, OR, XOR, IMPLIES, IFF, NOT).</p><p>Regions may be a row, column, explicit cell list or the eight surrounding neighbors, excluding the center. Click a public clue to highlight its region and mark its owner.</p><h3>Using the character popup</h3><p>Click a card, or move with arrow keys and press Enter/Space. Choose Criminal (C) or Innocent (I). A revealed card shows its full clue. Escape closes the popup, then clears highlighting, then pauses the game.</p>"""
    shortcuts_text: str = "Ctrl+O — Load puzzle\nCtrl+R — Restart\nCtrl+H — Hint\nSpace — Step / pause (opens a focused card)\nEnter — Open focused card\nArrows — Move card focus\nC / I — Verdict in popup\nEsc — Close popup / resume pause / clear highlight / pause\nCtrl+M — Pause menu\nCtrl+Shift+S — Save screenshot at 2×\nCtrl+Shift+R — Reload faces\nF11 — Presentation mode\nF1 — How to Play"

ENGLISH = Strings()
_ROLES = ("Logic và mã hóa CNF", "Bộ giải SAT DPLL", "Bộ máy trò chơi và tác tử suy luận",
          "Giao diện và video minh họa", "Câu đố, kiểm thử và đánh giá")
VIETNAMESE = replace(ENGLISH, **TEXT, team_members=tuple(
    (name, number, role) for (name, number, _), role in zip(ENGLISH.team_members, _ROLES)
))


class Vocabulary:
    locale = "en"

    def outcome(self, value: str) -> str:
        if self.locale == "vi":
            return {"ACCEPTED": "Đã xác nhận", "CONTRADICTED": "Trái với manh mối",
                    "NOT_PROVABLE": "Chưa đủ căn cứ", "INCONSISTENT": "Mâu thuẫn"}.get(value, value)
        return value

    def hint_message(self, hint) -> str:
        if self.locale != "vi":
            return hint.reason
        if hint.coord:
            return f"Hãy dùng các manh mối đã mở để suy luận về ô {hint.coord}."
        return {"INCONSISTENT": self.inconsistent_message, "SOLVED": self.solved_message}.get(hint.reason, self.no_step)

    def verdict_message(self, result) -> str:
        if self.locale != "vi":
            return result.message
        verdict = getattr(result, "verdict", None)
        if verdict is None and result.message:
            match = re.search(r"\b(criminal|innocent)\b", result.message, re.IGNORECASE)
            if match:
                verdict = match.group(1).lower()
        support = getattr(result, "support", None) or []
        suffix = f" ({self.support.lower()}: {', '.join(support)})" if support else ""
        if result.outcome == "ACCEPTED" and verdict in ("criminal", "innocent"):
            role = getattr(self, verdict).upper()
            return f"{result.coord} → {role}{suffix}"
        explanation = {"ACCEPTED": self.accepted_explanation, "CONTRADICTED": self.contradicted_explanation,
                       "NOT_PROVABLE": self.not_provable_explanation, "INCONSISTENT": self.inconsistent_message}
        detail = explanation.get(result.outcome, result.message)
        if result.outcome == "INCONSISTENT" and verdict in ("criminal", "innocent"):
            role = getattr(self, verdict).upper()
            return f"{result.coord} → {role} · {detail}{suffix}"
        return f"{result.coord} · {detail}{suffix}"

    def profession(self, value: str) -> str:
        return PROFESSIONS.get(value, value) if self.locale == "vi" else value

    def __getattr__(self, key):
        return getattr(VIETNAMESE if self.locale == "vi" else ENGLISH, key)


UI = Vocabulary()
