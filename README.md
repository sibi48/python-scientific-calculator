# Python Scientific Calculator

A browser-based scientific calculator hosted on `localhost` with Python's built-in `http.server` and `decimal` / `fractions` / `math` standard library modules.

## Features

- **Basic & Scientific Operations**: `+`, `-`, `×`, `÷`, `mod`, `n!`, `|x|`, `1/x`, `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `log`, `ln`, `log₂`, `π`, `e`, parentheses, and `DEG`/`RAD` toggle.
- **Fractions & Decimals**: Exact fraction arithmetic (`1/2 + 1/3 = 5/6`), `DEC`/`FRAC` display mode toggle, and `F↔D` conversion (`0.125` ↔ `1/8`).
- **Powers & Roots**: `x²`, `x³`, `xʸ`, `√x`, `∛x`, `ʸ√x`, `10ˣ`, `2ˣ`, and `eˣ`.
- **Keyboard Support & History**: Full keyboard input and a collapsible calculation history panel.

## Running Locally

```bash
python server.py --host 127.0.0.1 --port 8000
```

Then open http://127.0.0.1:8000 in your browser.

## Running Tests

```bash
python -m unittest -v test_server.py
```
