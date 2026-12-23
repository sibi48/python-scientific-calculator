"""Streamlit UI for the Python Scientific Calculator."""

from __future__ import annotations

import html
import streamlit as st

from calculator_engine import (
    CalculationError,
    evaluate_expression,
    toggle_fraction_decimal,
)


st.set_page_config(
    page_title="Python Scientific Calculator",
    page_icon="🔥",
    layout="wide",
)

FIERY_CSS = """
<style>
.stApp {
    background:
        radial-gradient(circle at 50% 15%, rgba(249, 115, 22, 0.58) 0%, transparent 52%),
        radial-gradient(circle at 80% 85%, rgba(220, 38, 38, 0.45) 0%, transparent 48%),
        linear-gradient(160deg, #1c0705, #450a0a 52%, #7c2d12);
    color: #f8fafc;
}
header[data-testid="stHeader"] {
    background: transparent;
}
.calc-display {
    background: #0b1220;
    border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 16px;
    padding: 1rem 1.25rem;
    margin-bottom: 0.75rem;
    text-align: right;
    box-shadow: 0 18px 44px rgba(2, 6, 23, 0.55);
}
.calc-expr {
    color: #94a3b8;
    font-size: 0.95rem;
    min-height: 1.3rem;
    overflow-x: auto;
    white-space: nowrap;
}
.calc-screen {
    color: #f8fafc;
    font-size: 2.3rem;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    overflow-x: auto;
    white-space: nowrap;
}
.calc-screen.is-error {
    color: #f87171;
    font-size: 1.15rem;
    white-space: normal;
}
.calc-alt {
    color: #7dd3fc;
    font-size: 0.9rem;
    min-height: 1.2rem;
    font-variant-numeric: tabular-nums;
}
div.stButton > button {
    width: 100%;
    height: 46px;
    border-radius: 12px;
    font-weight: 600;
    border: 1px solid rgba(255, 255, 255, 0.08);
    background-color: rgba(15, 23, 42, 0.88);
    color: #f8fafc;
}
div.stButton > button:hover {
    border-color: rgba(249, 115, 22, 0.7);
    color: #fde68a;
}
</style>
"""


def init_state() -> None:
    defaults = {
        "expr": "",
        "expr_input": "",
        "last_expr": "",
        "decimal_result": "0",
        "fraction_result": None,
        "angle_unit": "deg",
        "display_mode": "dec",
        "second_mode": False,
        "just_evaluated": False,
        "error": None,
        "history": [],
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def current_primary_result() -> str:
    if st.session_state.display_mode == "frac" and st.session_state.fraction_result:
        return st.session_state.fraction_result
    return st.session_state.decimal_result


def _sync_input() -> None:
    st.session_state.expr_input = st.session_state.expr


def _starts_with_operator(token: str) -> bool:
    return any(token.startswith(op) for op in ("+", "−", "×", "÷", "^", "/", "!", " mod "))


def append_token(token: str) -> None:
    if st.session_state.error:
        st.session_state.error = None
        st.session_state.expr = ""

    if st.session_state.just_evaluated:
        if _starts_with_operator(token):
            if st.session_state.fraction_result and token == "/":
                st.session_state.expr = f"({st.session_state.fraction_result})"
            else:
                st.session_state.expr = current_primary_result()
        else:
            st.session_state.expr = ""
        st.session_state.just_evaluated = False

    if not st.session_state.expr and token == ".":
        st.session_state.expr = "0."
    else:
        st.session_state.expr += token
    _sync_input()


def append_function(fn_name: str) -> None:
    if st.session_state.error:
        st.session_state.error = None
        st.session_state.expr = ""
    if st.session_state.just_evaluated:
        st.session_state.expr = ""
        st.session_state.just_evaluated = False
    st.session_state.expr += f"{fn_name}("
    _sync_input()


def reset_all() -> None:
    st.session_state.expr = ""
    st.session_state.last_expr = ""
    st.session_state.decimal_result = "0"
    st.session_state.fraction_result = None
    st.session_state.just_evaluated = False
    st.session_state.error = None
    _sync_input()


def backspace() -> None:
    if st.session_state.error:
        reset_all()
        return
    if st.session_state.just_evaluated:
        st.session_state.expr = current_primary_result()
        st.session_state.just_evaluated = False
    if st.session_state.expr.endswith(" mod "):
        st.session_state.expr = st.session_state.expr[:-5]
    else:
        st.session_state.expr = st.session_state.expr[:-1]
    _sync_input()


def toggle_sign() -> None:
    if st.session_state.error:
        return
    if st.session_state.just_evaluated:
        val = current_primary_result()
        if val == "0":
            return
        st.session_state.expr = val[1:] if val.startswith("-") else f"-{val}"
        st.session_state.just_evaluated = False
        _sync_input()
        return
    expr = st.session_state.expr
    if not expr:
        st.session_state.expr = "-"
    elif expr.startswith("-(") and expr.endswith(")"):
        st.session_state.expr = expr[2:-1]
    elif expr.startswith("-"):
        st.session_state.expr = expr[1:]
    else:
        st.session_state.expr = f"-({expr})"
    _sync_input()


def toggle_second() -> None:
    st.session_state.second_mode = not st.session_state.second_mode


def toggle_angle() -> None:
    st.session_state.angle_unit = "rad" if st.session_state.angle_unit == "deg" else "deg"


def toggle_format() -> None:
    st.session_state.display_mode = "frac" if st.session_state.display_mode == "dec" else "dec"


def convert_frac_dec() -> None:
    if st.session_state.error:
        return
    if st.session_state.just_evaluated and st.session_state.fraction_result:
        toggle_format()
        return

    target = current_primary_result() if st.session_state.just_evaluated else st.session_state.expr.strip()
    if not target:
        return
    try:
        converted = toggle_fraction_decimal(target)
    except CalculationError as exc:
        st.session_state.error = str(exc)
        return

    showing_frac = "/" in target
    st.session_state.error = None
    if st.session_state.just_evaluated:
        st.session_state.decimal_result = converted["decimal"]
        st.session_state.fraction_result = converted["fraction"]
        st.session_state.display_mode = "dec" if showing_frac else "frac"
    else:
        st.session_state.expr = converted["decimal"] if showing_frac else converted["fraction"]
        _sync_input()


def evaluate_current() -> None:
    raw_expr = st.session_state.expr.strip()
    if not raw_expr:
        return
    try:
        payload = evaluate_expression(raw_expr, angle_unit=st.session_state.angle_unit)
    except CalculationError as exc:
        st.session_state.error = str(exc)
        st.session_state.last_expr = raw_expr
        return

    st.session_state.error = None
    st.session_state.last_expr = raw_expr
    st.session_state.decimal_result = payload["result"] or "0"
    st.session_state.fraction_result = payload["fraction"]
    st.session_state.just_evaluated = True
    st.session_state.history.insert(
        0,
        {
            "expr": raw_expr,
            "result": st.session_state.decimal_result,
            "fraction": st.session_state.fraction_result,
        },
    )
    st.session_state.history = st.session_state.history[:25]


def on_text_submit() -> None:
    typed = st.session_state.expr_input
    st.session_state.expr = typed
    st.session_state.just_evaluated = False
    st.session_state.error = None
    if typed.strip():
        evaluate_current()


def insert_history_item(value: str) -> None:
    st.session_state.error = None
    st.session_state.just_evaluated = False
    st.session_state.expr = f"{st.session_state.expr}{value}" if st.session_state.expr else value
    _sync_input()


def clear_history() -> None:
    st.session_state.history = []


def render_display() -> None:
    if st.session_state.error:
        expr_line = st.session_state.last_expr or st.session_state.expr or "\u00a0"
        screen_line = st.session_state.error
        alt_line = "\u00a0"
        screen_cls = "calc-screen is-error"
    elif st.session_state.just_evaluated:
        expr_line = f"{st.session_state.last_expr} ="
        screen_line = current_primary_result()
        frac = st.session_state.fraction_result
        if frac and frac != screen_line:
            alt_line = f"≈ {st.session_state.decimal_result}" if st.session_state.display_mode == "frac" else f"= {frac}"
        elif frac and st.session_state.display_mode == "frac":
            alt_line = f"= {st.session_state.decimal_result}"
        else:
            alt_line = "\u00a0"
        screen_cls = "calc-screen"
    else:
        expr_line = f"Ans = {current_primary_result()}" if st.session_state.last_expr else "\u00a0"
        screen_line = st.session_state.expr or "0"
        alt_line = "\u00a0"
        screen_cls = "calc-screen"

    st.markdown(
        f"""
        <div class="calc-display">
            <div class="calc-expr">{html.escape(expr_line)}</div>
            <div class="{screen_cls}">{html.escape(screen_line)}</div>
            <div class="calc-alt">{html.escape(alt_line)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    init_state()
    st.markdown(FIERY_CSS, unsafe_allow_html=True)

    calc_col, hist_col = st.columns([2.2, 1.0], gap="large")

    with calc_col:
        mode_label = f"{st.session_state.angle_unit.upper()} · {st.session_state.display_mode.upper()}"
        if st.session_state.second_mode:
            mode_label += " · 2nd"
        st.title("🔥 Python Scientific Calculator")
        st.caption(f"Mode: **{mode_label}**")

        render_display()

        st.text_input(
            "Type an expression (e.g. `sin(30) + 1/2 * 2^3`) and press Enter",
            key="expr_input",
            on_change=on_text_submit,
        )

        sec = st.session_state.second_mode
        rows = [
            [
                ("2nd ✓" if sec else "2nd", toggle_second, ()),
                (st.session_state.angle_unit.upper(), toggle_angle, ()),
                (st.session_state.display_mode.upper(), toggle_format, ()),
                ("F↔D", convert_frac_dec, ()),
                ("AC", reset_all, ()),
            ],
            [
                ("sin⁻¹" if sec else "sin", append_function, ("asin" if sec else "sin",)),
                ("cos⁻¹" if sec else "cos", append_function, ("acos" if sec else "cos",)),
                ("tan⁻¹" if sec else "tan", append_function, ("atan" if sec else "tan",)),
                ("log₂" if sec else "log", append_function, ("log2" if sec else "log",)),
                ("eˣ" if sec else "ln", append_function, ("exp" if sec else "ln",)),
            ],
            [
                ("x³" if sec else "x²", append_token, ("^3" if sec else "^2",)),
                ("ʸ√x" if sec else "xʸ", append_token, ("^(1/" if sec else "^",)),
                ("∛x" if sec else "√x", append_function, ("cbrt" if sec else "sqrt",)),
                ("2ˣ" if sec else "10ˣ", append_function, ("pow2" if sec else "pow10",)),
                ("|x|" if sec else "1/x", append_function, ("abs" if sec else "inv",)),
            ],
            [
                ("a/b", append_token, ("/",)),
                ("(", append_token, ("(",)),
                (")", append_token, (")",)),
                ("n!", append_token, ("!",)),
                ("÷", append_token, ("÷",)),
            ],
            [
                ("π", append_token, ("π",)),
                ("7", append_token, ("7",)),
                ("8", append_token, ("8",)),
                ("9", append_token, ("9",)),
                ("×", append_token, ("×",)),
            ],
            [
                ("e", append_token, ("e",)),
                ("4", append_token, ("4",)),
                ("5", append_token, ("5",)),
                ("6", append_token, ("6",)),
                ("−", append_token, ("−",)),
            ],
            [
                ("mod", append_token, (" mod ",)),
                ("1", append_token, ("1",)),
                ("2", append_token, ("2",)),
                ("3", append_token, ("3",)),
                ("+", append_token, ("+",)),
            ],
            [
                ("±", toggle_sign, ()),
                ("0", append_token, ("0",)),
                (".", append_token, (".",)),
                ("⌫", backspace, ()),
                ("=", evaluate_current, ()),
            ],
        ]

        for r_idx, row in enumerate(rows):
            cols = st.columns(5, gap="small")
            for c_idx, (label, callback, args) in enumerate(row):
                cols[c_idx].button(
                    label,
                    key=f"btn_{r_idx}_{c_idx}",
                    on_click=callback,
                    args=args,
                    use_container_width=True,
                )

    with hist_col:
        h_left, h_right = st.columns([2, 1])
        h_left.subheader("History")
        h_right.button("Clear", on_click=clear_history, use_container_width=True)

        if not st.session_state.history:
            st.info("No calculations yet.")
        else:
            for idx, item in enumerate(st.session_state.history):
                shown = (
                    item["fraction"]
                    if st.session_state.display_mode == "frac" and item["fraction"]
                    else item["result"]
                )
                st.button(
                    f"{item['expr']} = {shown}",
                    key=f"hist_{idx}",
                    on_click=insert_history_item,
                    args=(shown,),
                    use_container_width=True,
                )


if __name__ == "__main__":
    main()
