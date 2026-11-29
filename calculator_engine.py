"""Scientific, fraction, power, and decimal calculation engine."""

from __future__ import annotations

import ast
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
import math
import re
from typing import Any, Union


class CalculationError(ValueError):
    """Raised when a calculation request is invalid or mathematically undefined."""


NumericValue = Union[Fraction, float]

ALLOWED_OPERATIONS = {
    "add",
    "subtract",
    "multiply",
    "divide",
    "power",
    "nth_root",
    "mod",
}

ALLOWED_ANGLE_UNITS = {"deg", "rad"}
MAX_FACTORIAL = 170
MAX_EXPONENT_ABS = 10000

_TOKEN_PATTERN = re.compile(
    r"""
    \s*(
        \d+(?:\.\d*)?(?:[eE][+-]?\d+)?   # number (supports scientific notation)
      | \.\d+(?:[eE][+-]?\d+)?           # leading-dot decimal
      | [A-Za-z_][A-Za-z0-9_]*           # identifier / function / constant
      | \*\*                             # power operator
      | [+\-*/^%(),!]                    # single-char operators and delimiters
    )
    """,
    re.VERBOSE,
)

_CONSTANTS = {"pi", "e"}
_FUNCTIONS = {
    "sin",
    "cos",
    "tan",
    "asin",
    "acos",
    "atan",
    "sinh",
    "cosh",
    "tanh",
    "log",
    "ln",
    "log2",
    "sqrt",
    "cbrt",
    "abs",
    "fact",
    "exp",
    "pow10",
    "pow2",
    "inv",
    "root",
}


def format_decimal(value: Decimal) -> str:
    """Format a Decimal cleanly without trailing unnecessary zeros."""
    if not value.is_finite():
        raise CalculationError("Result is undefined or out of range.")
    if value == 0:
        return "0"
    abs_val = abs(value)
    if abs_val >= Decimal("1e15") or abs_val < Decimal("1e-9"):
        formatted = f"{value:.10e}"
        mantissa, exp = formatted.split("e")
        mantissa = mantissa.rstrip("0").rstrip(".")
        return f"{mantissa}e{int(exp)}"
    normalized = value.normalize()
    text = format(normalized, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text == "-0":
        return "0"
    return text


def format_fraction(value: Fraction) -> str:
    """Format a reduced Fraction as 'n/d' or 'n' for integers."""
    if value.denominator == 1:
        return str(value.numerator)
    return f"{value.numerator}/{value.denominator}"


def fraction_to_decimal_str(value: Fraction, max_decimals: int = 12) -> str:
    """Convert an exact Fraction into a clean decimal string."""
    with localcontext() as ctx:
        ctx.prec = 28
        dec = Decimal(value.numerator) / Decimal(value.denominator)
    text = format_decimal(dec)
    if "." in text:
        whole, frac_part = text.split(".", 1)
        if len(frac_part) > max_decimals:
            with localcontext() as ctx:
                ctx.prec = 28
                rounded = round(dec, max_decimals)
            text = format_decimal(rounded)
    return text


def format_float_str(value: float) -> str:
    """Format a float cleanly while avoiding IEEE-754 representation noise."""
    if not math.isfinite(value):
        raise CalculationError("Result is undefined or out of range.")
    if abs(value) < 1e-15:
        return "0"
    if abs(value) >= 1e12 or (0 < abs(value) < 1e-6):
        formatted = f"{value:.10e}"
        mantissa, exp = formatted.split("e")
        mantissa = mantissa.rstrip("0").rstrip(".")
        exp_int = int(exp)
        return f"{mantissa}e{exp_int}"
    dec = Decimal(f"{value:.12g}")
    return format_decimal(dec)


def parse_operand(raw: Any) -> NumericValue:
    """Parse a number, decimal, or fraction string ('a/b') into Fraction or float."""
    text = str(raw).strip()
    if not text:
        raise CalculationError("Empty numeric operand.")

    if "/" in text:
        parts = text.split("/")
        if len(parts) != 2:
            raise CalculationError("Invalid fraction format.")
        try:
            num = Decimal(parts[0].strip())
            den = Decimal(parts[1].strip())
        except InvalidOperation as exc:
            raise CalculationError("Invalid numeric operand.") from exc
        if not num.is_finite() or not den.is_finite():
            raise CalculationError("Operands must be finite numbers.")
        if den == 0:
            raise CalculationError("Cannot divide by zero.")
        return Fraction(num) / Fraction(den)

    try:
        dec = Decimal(text)
    except InvalidOperation as exc:
        raise CalculationError("Invalid numeric operand.") from exc
    if not dec.is_finite():
        raise CalculationError("Operands must be finite numbers.")
    return Fraction(dec)


def _to_float(value: NumericValue) -> float:
    try:
        return float(value)
    except OverflowError as exc:
        raise CalculationError("Result exceeds maximum supported range.") from exc


def _snap_trig(value: float) -> float:
    return 0.0 if abs(value) < 1e-12 else value


def _exact_integer_root(value: int, n: int) -> int | None:
    if value < 0:
        return None
    root = round(value ** (1.0 / n))
    for candidate in (root - 1, root, root + 1):
        if candidate >= 0 and candidate**n == value:
            return candidate
    return None


def _exact_fraction_root(value: Fraction, n: int) -> Fraction | None:
    if value == 0:
        return Fraction(0)
    sign = -1 if value < 0 else 1
    if sign < 0 and n % 2 == 0:
        return None
    num_root = _exact_integer_root(abs(value.numerator), n)
    den_root = _exact_integer_root(value.denominator, n)
    if num_root is not None and den_root is not None:
        return Fraction(sign * num_root, den_root)
    return None


def _apply_binary(left: NumericValue, right: NumericValue, op: str) -> NumericValue:
    if op == "add":
        return left + right
    if op == "subtract":
        return left - right
    if op == "multiply":
        return left * right
    if op == "divide":
        if right == 0:
            raise CalculationError("Cannot divide by zero.")
        return left / right
    if op == "mod":
        if right == 0:
            raise CalculationError("Cannot divide by zero.")
        return left % right
    if op == "power":
        return _apply_power(left, right)
    if op == "nth_root":
        return _apply_nth_root(left, right)
    raise CalculationError(f"Unsupported operation: {op}")


def _apply_power(base: NumericValue, exp: NumericValue) -> NumericValue:
    if base == 0 and exp < 0:
        raise CalculationError("Cannot raise zero to a negative power.")

    if isinstance(base, Fraction) and isinstance(exp, Fraction):
        if exp.denominator == 1:
            int_exp = exp.numerator
            if abs(int_exp) > MAX_EXPONENT_ABS:
                raise CalculationError("Exponent is too large.")
            try:
                return base**int_exp
            except OverflowError as exc:
                raise CalculationError("Result exceeds maximum supported range.") from exc

        if exp.denominator <= 64 and not (base < 0 and exp.denominator % 2 == 0):
            exact_root = _exact_fraction_root(base, exp.denominator)
            if exact_root is not None:
                return _apply_power(exact_root, Fraction(exp.numerator))

    f_base = _to_float(base)
    f_exp = _to_float(exp)
    if f_base < 0 and not float(f_exp).is_integer():
        if isinstance(exp, Fraction) and exp.denominator % 2 == 1:
            mag = abs(f_base) ** f_exp
            sign = -1.0 if (exp.numerator % 2 == 1) else 1.0
            return sign * mag
        raise CalculationError("Result is not a real number.")
    try:
        res = math.pow(f_base, f_exp)
    except (ValueError, OverflowError) as exc:
        raise CalculationError("Result exceeds maximum supported range.") from exc
    if not math.isfinite(res):
        raise CalculationError("Result is undefined or out of range.")
    return res


def _apply_nth_root(value: NumericValue, degree: NumericValue) -> NumericValue:
    if degree == 0:
        raise CalculationError("Root degree cannot be zero.")
    if isinstance(degree, Fraction) and degree.denominator == 1:
        n = degree.numerator
        if isinstance(value, Fraction):
            exact = _exact_fraction_root(value, abs(n))
            if exact is not None:
                if n < 0:
                    if exact == 0:
                        raise CalculationError("Cannot divide by zero.")
                    return 1 / exact
                return exact
        f_val = _to_float(value)
        if f_val < 0:
            if n % 2 == 0:
                raise CalculationError("Even root of a negative number is not real.")
            res = -math.pow(-f_val, 1.0 / n)
        else:
            res = math.pow(f_val, 1.0 / n)
        if not math.isfinite(res):
            raise CalculationError("Result is undefined or out of range.")
        return res
    return _apply_power(value, 1 / degree)


def _apply_function(name: str, args: list[NumericValue], angle_unit: str) -> NumericValue:
    if name == "root":
        if len(args) != 2:
            raise CalculationError("root(x, n) requires 2 arguments.")
        return _apply_nth_root(args[0], args[1])

    if len(args) != 1:
        raise CalculationError(f"{name}() requires 1 argument.")
    x = args[0]

    if name == "abs":
        return abs(x)
    if name == "inv":
        if x == 0:
            raise CalculationError("Cannot divide by zero.")
        return 1 / x
    if name == "fact":
        if isinstance(x, Fraction):
            if x.denominator != 1 or x.numerator < 0:
                raise CalculationError("Factorial requires a non-negative integer.")
            n = x.numerator
        else:
            if x < 0 or not float(x).is_integer():
                raise CalculationError("Factorial requires a non-negative integer.")
            n = int(x)
        if n > MAX_FACTORIAL:
            raise CalculationError(f"Factorial input cannot exceed {MAX_FACTORIAL}.")
        return Fraction(math.factorial(n))
    if name == "sqrt":
        if x < 0:
            raise CalculationError("Square root of a negative number is not real.")
        if isinstance(x, Fraction):
            exact = _exact_fraction_root(x, 2)
            if exact is not None:
                return exact
        return math.sqrt(_to_float(x))
    if name == "cbrt":
        if isinstance(x, Fraction):
            exact = _exact_fraction_root(x, 3)
            if exact is not None:
                return exact
        fx = _to_float(x)
        return math.copysign(abs(fx) ** (1.0 / 3.0), fx)

    fx = _to_float(x)
    if name in {"sin", "cos", "tan"}:
        rad = math.radians(fx) if angle_unit == "deg" else fx
        if name == "sin":
            return _snap_trig(math.sin(rad))
        if name == "cos":
            return _snap_trig(math.cos(rad))
        cos_val = math.cos(rad)
        if abs(cos_val) < 1e-12:
            raise CalculationError("Tangent is undefined at this angle.")
        return _snap_trig(math.sin(rad) / cos_val)

    if name in {"asin", "acos", "atan"}:
        if name in {"asin", "acos"} and (fx < -1.0 or fx > 1.0):
            raise CalculationError(f"{name} input must be between -1 and 1.")
        rad = getattr(math, name)(fx)
        res = math.degrees(rad) if angle_unit == "deg" else rad
        return _snap_trig(res)

    if name in {"sinh", "cosh", "tanh"}:
        try:
            return getattr(math, name)(fx)
        except OverflowError as exc:
            raise CalculationError("Result exceeds maximum supported range.") from exc

    if name == "log":
        if fx <= 0:
            raise CalculationError("Logarithm is only defined for positive numbers.")
        return math.log10(fx)
    if name == "ln":
        if fx <= 0:
            raise CalculationError("Logarithm is only defined for positive numbers.")
        return math.log(fx)
    if name == "log2":
        if fx <= 0:
            raise CalculationError("Logarithm is only defined for positive numbers.")
        return math.log2(fx)
    if name == "exp":
        try:
            return math.exp(fx)
        except OverflowError as exc:
            raise CalculationError("Result exceeds maximum supported range.") from exc
    if name == "pow10":
        return _apply_power(Fraction(10), x)
    if name == "pow2":
        return _apply_power(Fraction(2), x)

    raise CalculationError(f"Unsupported function: {name}")


def _tokenize_and_preprocess(expr: str) -> str:
    cleaned = (
        expr.replace("×", "*")
        .replace("÷", "/")
        .replace("−", "-")
        .replace("π", "pi")
        .replace("√", "sqrt")
        .replace("∛", "cbrt")
        .replace("^", "**")
    )
    cleaned = re.sub(r"\bmod\b", "%", cleaned, flags=re.IGNORECASE)

    tokens: list[str] = []
    pos = 0
    while pos < len(cleaned):
        if cleaned[pos].isspace():
            pos += 1
            continue
        match = _TOKEN_PATTERN.match(cleaned, pos)
        if not match:
            raise CalculationError(f"Unexpected character: '{cleaned[pos]}'")
        tokens.append(match.group(1))
        pos = match.end()

    if not tokens:
        raise CalculationError("Expression cannot be empty.")

    # Convert postfix '!' into fact(...) calls using a clean token stack.
    with_fact: list[str] = []
    for tok in tokens:
        if tok == "!":
            if not with_fact:
                raise CalculationError("Invalid factorial syntax.")
            if with_fact[-1] == ")":
                depth = 0
                idx = len(with_fact) - 1
                while idx >= 0:
                    if with_fact[idx] == ")":
                        depth += 1
                    elif with_fact[idx] == "(":
                        depth -= 1
                        if depth == 0:
                            break
                    idx -= 1
                if depth != 0:
                    raise CalculationError("Mismatched parentheses.")
                # Include preceding function name if e.g. abs(-3)!
                if idx > 0 and with_fact[idx - 1] in _FUNCTIONS:
                    idx -= 1
                group = with_fact[idx:]
                del with_fact[idx:]
                with_fact.extend(["fact", "(", *group, ")"])
            else:
                operand = with_fact.pop()
                with_fact.extend(["fact", "(", operand, ")"])
        else:
            with_fact.append(tok)

    # Insert implicit multiplication (e.g., 2pi, 2(3+4), (1+2)(3+4), 3sin(30)).
    output: list[str] = []
    for tok in with_fact:
        if output:
            prev = output[-1]
            prev_is_value = (
                prev == ")"
                or prev in _CONSTANTS
                or _is_number_token(prev)
            )
            curr_starts_value = (
                tok == "("
                or tok in _CONSTANTS
                or tok in _FUNCTIONS
                or _is_number_token(tok)
            )
            if prev_is_value and curr_starts_value:
                output.append("*")
        output.append(tok)

    return " ".join(output)


def _is_number_token(tok: str) -> bool:
    return bool(tok) and (tok[0].isdigit() or tok[0] == ".")


def _eval_ast(node: ast.AST, angle_unit: str) -> NumericValue:
    if isinstance(node, ast.Expression):
        return _eval_ast(node.body, angle_unit)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            dec = Decimal(str(node.value))
            if not dec.is_finite():
                raise CalculationError("Number is out of range.")
            return Fraction(dec)
        raise CalculationError("Invalid literal in expression.")

    if isinstance(node, ast.Name):
        if node.id == "pi":
            return math.pi
        if node.id == "e":
            return math.e
        raise CalculationError(f"Unknown symbol: {node.id}")

    if isinstance(node, ast.UnaryOp):
        operand = _eval_ast(node.operand, angle_unit)
        if isinstance(node.op, ast.UAdd):
            return operand
        if isinstance(node.op, ast.USub):
            return -operand
        raise CalculationError("Unsupported unary operator.")

    if isinstance(node, ast.BinOp):
        left = _eval_ast(node.left, angle_unit)
        right = _eval_ast(node.right, angle_unit)
        op_map = {
            ast.Add: "add",
            ast.Sub: "subtract",
            ast.Mult: "multiply",
            ast.Div: "divide",
            ast.Mod: "mod",
            ast.Pow: "power",
        }
        op_name = op_map.get(type(node.op))
        if not op_name:
            raise CalculationError("Unsupported binary operator.")
        return _apply_binary(left, right, op_name)

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _FUNCTIONS:
            raise CalculationError("Unsupported function call.")
        if node.keywords:
            raise CalculationError("Keyword arguments are not supported.")
        args = [_eval_ast(arg, angle_unit) for arg in node.args]
        return _apply_function(node.func.id, args, angle_unit)

    raise CalculationError("Unsupported expression syntax.")


def format_numeric_payload(value: NumericValue) -> dict[str, str | None]:
    """Return both decimal and fraction representations for a NumericValue."""
    if isinstance(value, Fraction):
        return {
            "result": fraction_to_decimal_str(value),
            "fraction": format_fraction(value),
        }
    return {
        "result": format_float_str(value),
        "fraction": None,
    }


def evaluate_expression(expr: str, angle_unit: str = "deg") -> dict[str, str | None]:
    """Safely evaluate a scientific expression and return decimal + fraction representations."""
    if angle_unit not in ALLOWED_ANGLE_UNITS:
        raise CalculationError(f"Unsupported angle unit: {angle_unit}")

    python_expr = _tokenize_and_preprocess(expr)
    try:
        tree = ast.parse(python_expr, mode="eval")
    except SyntaxError as exc:
        raise CalculationError("Invalid expression syntax.") from exc

    value = _eval_ast(tree, angle_unit)
    return format_numeric_payload(value)


def calculate(left_raw: Any, right_raw: Any, operation: str) -> str:
    """Perform a binary operation and return the formatted decimal result."""
    if operation not in ALLOWED_OPERATIONS:
        raise CalculationError(f"Unsupported operation: {operation}")
    left = parse_operand(left_raw)
    right = parse_operand(right_raw)
    result = _apply_binary(left, right, operation)
    return format_numeric_payload(result)["result"] or "0"


def toggle_fraction_decimal(raw_value: Any) -> dict[str, str]:
    """Convert between exact/approximated fraction and decimal representations."""
    text = str(raw_value).strip()
    if not text:
        raise CalculationError("Value cannot be empty.")

    if "/" in text:
        frac = parse_operand(text)
        assert isinstance(frac, Fraction)
        return {
            "decimal": fraction_to_decimal_str(frac),
            "fraction": format_fraction(frac),
        }

    try:
        dec = Decimal(text)
    except InvalidOperation as exc:
        raise CalculationError("Invalid numeric value.") from exc
    if not dec.is_finite():
        raise CalculationError("Value must be finite.")

    # Prefer exact decimal->fraction when denominator is reasonable; otherwise rational approximation.
    exact = Fraction(dec)
    if exact.denominator <= 1_000_000:
        frac = exact
    else:
        frac = Fraction(float(dec)).limit_denominator(10_000)

    return {
        "decimal": format_decimal(dec),
        "fraction": format_fraction(frac),
    }
