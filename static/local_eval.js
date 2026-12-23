(() => {
  const MAX_FACTORIAL = 170;
  const CONSTANTS = new Set(["pi", "e"]);
  const FUNCTIONS = new Set([
    "sin", "cos", "tan", "asin", "acos", "atan",
    "sinh", "cosh", "tanh", "log", "ln", "log2",
    "sqrt", "cbrt", "abs", "fact", "exp", "pow10", "pow2", "inv", "root",
  ]);

  function bigAbs(n) {
    return n < 0n ? -n : n;
  }

  function bigGcd(a, b) {
    let x = bigAbs(a);
    let y = bigAbs(b);
    while (y !== 0n) {
      const t = x % y;
      x = y;
      y = t;
    }
    return x;
  }

  function makeFrac(num, den = 1n) {
    if (den === 0n) throw new Error("Cannot divide by zero.");
    if (num === 0n) return { kind: "frac", num: 0n, den: 1n };
    let n = num;
    let d = den;
    if (d < 0n) {
      n = -n;
      d = -d;
    }
    const g = bigGcd(n, d);
    return { kind: "frac", num: n / g, den: d / g };
  }

  function isFrac(v) {
    return v && typeof v === "object" && v.kind === "frac";
  }

  function toNum(v) {
    if (!isFrac(v)) return v;
    const res = Number(v.num) / Number(v.den);
    if (!Number.isFinite(res)) throw new Error("Result exceeds maximum supported range.");
    return res;
  }

  function parseDecimalToFrac(text) {
    const cleaned = text.trim();
    const match = cleaned.match(/^([+-]?)(?:(\d+)(?:\.(\d*))?|\.(\d+))(?:[eE]([+-]?\d+))?$/);
    if (!match) throw new Error("Invalid numeric operand.");

    const sign = match[1] === "-" ? -1n : 1n;
    const intPart = match[2] || "0";
    const fracPart = match[3] ?? match[4] ?? "";
    const exp = match[5] ? Number(match[5]) : 0;
    if (!Number.isInteger(exp) || Math.abs(exp) > 300) {
      throw new Error("Number is out of range.");
    }

    const digits = BigInt(intPart + fracPart);
    const scale = exp - fracPart.length;
    if (scale >= 0) {
      return makeFrac(sign * digits * (10n ** BigInt(scale)), 1n);
    }
    return makeFrac(sign * digits, 10n ** BigInt(-scale));
  }

  function formatFracStr(f) {
    return f.den === 1n ? f.num.toString() : `${f.num.toString()}/${f.den.toString()}`;
  }

  function fracToDecimalStr(f, maxDecimals = 12) {
    if (f.num === 0n) return "0";
    const sign = f.num < 0n ? "-" : "";
    const num = bigAbs(f.num);
    const den = f.den;

    const whole = num / den;
    let rem = num % den;
    if (rem === 0n) {
      const wholeStr = whole.toString();
      if (wholeStr.length > 15) return formatFloatStr(toNum(f));
      return sign + wholeStr;
    }

    let digits = "";
    for (let i = 0; i < maxDecimals + 1 && rem !== 0n; i++) {
      rem *= 10n;
      digits += (rem / den).toString();
      rem %= den;
    }

    let roundedWhole = whole;
    if (digits.length > maxDecimals) {
      const carry = Number(digits[maxDecimals]) >= 5 ? 1 : 0;
      const kept = BigInt(digits.slice(0, maxDecimals)) + BigInt(carry);
      const limit = 10n ** BigInt(maxDecimals);
      if (kept >= limit) {
        roundedWhole += 1n;
        digits = "";
      } else {
        digits = kept.toString().padStart(maxDecimals, "0");
      }
    }

    digits = digits.replace(/0+$/, "");
    if (!digits) {
      const res = sign + roundedWhole.toString();
      return res === "-0" ? "0" : res;
    }
    if (roundedWhole === 0n && digits.length >= 9 && /^0{9}/.test(digits)) {
      return formatFloatStr(toNum(f));
    }
    return `${sign}${roundedWhole.toString()}.${digits}`;
  }

  function formatFloatStr(value) {
    if (!Number.isFinite(value)) throw new Error("Result is undefined or out of range.");
    if (Math.abs(value) < 1e-15) return "0";
    if (Math.abs(value) >= 1e12 || (Math.abs(value) > 0 && Math.abs(value) < 1e-6)) {
      return value.toExponential(10).replace(/\.?0+e/, "e").replace("e+", "e");
    }
    return Number(value.toPrecision(12)).toString();
  }

  function snapTrig(v) {
    return Math.abs(v) < 1e-12 ? 0 : v;
  }

  function exactBigIntRoot(val, n) {
    if (val < 0n) return null;
    if (val === 0n || val === 1n) return val;
    const approx = BigInt(Math.max(0, Math.round(Number(val) ** (1 / n))));
    for (const c of [approx - 1n, approx, approx + 1n]) {
      if (c >= 0n && c ** BigInt(n) === val) return c;
    }
    return null;
  }

  function exactFracRoot(f, n) {
    if (f.num === 0n) return makeFrac(0n, 1n);
    const neg = f.num < 0n;
    if (neg && n % 2 === 0) return null;
    const nr = exactBigIntRoot(bigAbs(f.num), n);
    const dr = exactBigIntRoot(f.den, n);
    if (nr !== null && dr !== null) {
      return makeFrac(neg ? -nr : nr, dr);
    }
    return null;
  }

  function applyPower(base, exp) {
    if ((isFrac(base) ? base.num === 0n : base === 0) && toNum(exp) < 0) {
      throw new Error("Cannot raise zero to a negative power.");
    }
    if (isFrac(base) && isFrac(exp)) {
      if (exp.den === 1n) {
        const eNum = Number(exp.num);
        if (Math.abs(eNum) > 10000) throw new Error("Exponent is too large.");
        if (eNum >= 0) {
          return makeFrac(base.num ** BigInt(eNum), base.den ** BigInt(eNum));
        }
        return makeFrac(base.den ** BigInt(-eNum), base.num ** BigInt(-eNum));
      }
      if (exp.den <= 64n && !(base.num < 0n && exp.den % 2n === 0n)) {
        const exact = exactFracRoot(base, Number(exp.den));
        if (exact) return applyPower(exact, makeFrac(exp.num, 1n));
      }
    }
    const fb = toNum(base);
    const fe = toNum(exp);
    if (fb < 0 && !Number.isInteger(fe)) {
      if (isFrac(exp) && exp.den % 2n === 1n) {
        const mag = Math.abs(fb) ** fe;
        const sign = bigAbs(exp.num) % 2n === 1n ? -1 : 1;
        return sign * mag;
      }
      throw new Error("Result is not a real number.");
    }
    const res = fb ** fe;
    if (!Number.isFinite(res)) throw new Error("Result is undefined or out of range.");
    return res;
  }

  function applyBinary(left, right, op) {
    if (op === "+") {
      return isFrac(left) && isFrac(right)
        ? makeFrac(left.num * right.den + right.num * left.den, left.den * right.den)
        : toNum(left) + toNum(right);
    }
    if (op === "-") {
      return isFrac(left) && isFrac(right)
        ? makeFrac(left.num * right.den - right.num * left.den, left.den * right.den)
        : toNum(left) - toNum(right);
    }
    if (op === "*") {
      return isFrac(left) && isFrac(right)
        ? makeFrac(left.num * right.num, left.den * right.den)
        : toNum(left) * toNum(right);
    }
    if (op === "/") {
      if (isFrac(right) ? right.num === 0n : right === 0) {
        throw new Error("Cannot divide by zero.");
      }
      return isFrac(left) && isFrac(right)
        ? makeFrac(left.num * right.den, left.den * right.num)
        : toNum(left) / toNum(right);
    }
    if (op === "%") {
      if (isFrac(right) ? right.num === 0n : right === 0) {
        throw new Error("Cannot divide by zero.");
      }
      if (isFrac(left) && isFrac(right)) {
        const q = (left.num * right.den) / (left.den * right.num);
        const rem = makeFrac(
          left.num * right.den - q * (left.den * right.num),
          left.den * right.den
        );
        return rem;
      }
      return toNum(left) % toNum(right);
    }
    if (op === "^") return applyPower(left, right);
    throw new Error(`Unsupported operator: ${op}`);
  }

  function applyFunction(name, args, angleUnit) {
    if (name === "root") {
      if (args.length !== 2) throw new Error("root(x, n) requires 2 arguments.");
      return applyPower(args[0], applyBinary(makeFrac(1n, 1n), args[1], "/"));
    }
    if (args.length !== 1) throw new Error(`${name}() requires 1 argument.`);
    const x = args[0];

    if (name === "abs") return isFrac(x) ? makeFrac(bigAbs(x.num), x.den) : Math.abs(x);
    if (name === "inv") return applyBinary(makeFrac(1n, 1n), x, "/");
    if (name === "fact") {
      const fx = toNum(x);
      if ((isFrac(x) && x.den !== 1n) || fx < 0 || !Number.isInteger(fx)) {
        throw new Error("Factorial requires a non-negative integer.");
      }
      if (fx > MAX_FACTORIAL) throw new Error(`Factorial input cannot exceed ${MAX_FACTORIAL}.`);
      let acc = 1n;
      for (let i = 2n; i <= BigInt(fx); i++) acc *= i;
      return makeFrac(acc, 1n);
    }
    if (name === "sqrt") {
      if (toNum(x) < 0) throw new Error("Square root of a negative number is not real.");
      if (isFrac(x)) {
        const exact = exactFracRoot(x, 2);
        if (exact) return exact;
      }
      return Math.sqrt(toNum(x));
    }
    if (name === "cbrt") {
      if (isFrac(x)) {
        const exact = exactFracRoot(x, 3);
        if (exact) return exact;
      }
      return Math.cbrt(toNum(x));
    }

    const fx = toNum(x);
    if (name === "sin" || name === "cos" || name === "tan") {
      const rad = angleUnit === "deg" ? (fx * Math.PI) / 180 : fx;
      if (name === "sin") return snapTrig(Math.sin(rad));
      if (name === "cos") return snapTrig(Math.cos(rad));
      const c = Math.cos(rad);
      if (Math.abs(c) < 1e-12) throw new Error("Tangent is undefined at this angle.");
      return snapTrig(Math.sin(rad) / c);
    }
    if (name === "asin" || name === "acos" || name === "atan") {
      if ((name === "asin" || name === "acos") && (fx < -1 || fx > 1)) {
        throw new Error(`${name} input must be between -1 and 1.`);
      }
      const rad = Math[name](fx);
      return snapTrig(angleUnit === "deg" ? (rad * 180) / Math.PI : rad);
    }
    if (name === "sinh" || name === "cosh" || name === "tanh") {
      const res = Math[name](fx);
      if (!Number.isFinite(res)) throw new Error("Result exceeds maximum supported range.");
      return res;
    }
    if (name === "log" || name === "ln" || name === "log2") {
      if (fx <= 0) throw new Error("Logarithm is only defined for positive numbers.");
      if (name === "log") return Math.log10(fx);
      if (name === "ln") return Math.log(fx);
      return Math.log2(fx);
    }
    if (name === "exp") {
      const res = Math.exp(fx);
      if (!Number.isFinite(res)) throw new Error("Result exceeds maximum supported range.");
      return res;
    }
    if (name === "pow10") return applyPower(makeFrac(10n, 1n), x);
    if (name === "pow2") return applyPower(makeFrac(2n, 1n), x);
    throw new Error(`Unsupported function: ${name}`);
  }

  function tokenize(expr) {
    const cleaned = expr
      .replace(/×/g, "*")
      .replace(/÷/g, "/")
      .replace(/−/g, "-")
      .replace(/π/g, "pi")
      .replace(/√/g, "sqrt")
      .replace(/∛/g, "cbrt")
      .replace(/\*\*/g, "^")
      .replace(/\bmod\b/gi, "%");

    const raw = [];
    const re = /\s*(\d+(?:\.\d*)?(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?|[A-Za-z_][A-Za-z0-9_]*|[+\-*/^%(),!])/y;
    let pos = 0;
    while (pos < cleaned.length) {
      if (/\s/.test(cleaned[pos])) {
        pos++;
        continue;
      }
      re.lastIndex = pos;
      const m = re.exec(cleaned);
      if (!m) throw new Error(`Unexpected character: '${cleaned[pos]}'`);
      raw.push(m[1]);
      pos = re.lastIndex;
    }
    if (raw.length === 0) throw new Error("Expression cannot be empty.");

    const tokens = [];
    const isNum = (t) => /^\d|^\./.test(t);
    for (const tok of raw) {
      if (tokens.length > 0) {
        const prev = tokens[tokens.length - 1];
        const prevVal = prev === ")" || prev === "!" || CONSTANTS.has(prev) || isNum(prev);
        const currVal = tok === "(" || CONSTANTS.has(tok) || FUNCTIONS.has(tok) || isNum(tok);
        if (prevVal && currVal) tokens.push("*");
      }
      tokens.push(tok);
    }
    return tokens;
  }

  function evaluateExpression(expr, angleUnit = "deg") {
    const tokens = tokenize(expr);
    let idx = 0;
    const peek = () => tokens[idx];
    const consume = () => tokens[idx++];

    function parseAddSub() {
      let left = parseMulDiv();
      while (peek() === "+" || peek() === "-") {
        const op = consume();
        left = applyBinary(left, parseMulDiv(), op);
      }
      return left;
    }

    function parseMulDiv() {
      let left = parseUnary();
      while (peek() === "*" || peek() === "/" || peek() === "%") {
        const op = consume();
        left = applyBinary(left, parseUnary(), op);
      }
      return left;
    }

    function parseUnary() {
      if (peek() === "+" || peek() === "-") {
        const op = consume();
        const val = parseUnary();
        if (op === "+") return val;
        return isFrac(val) ? makeFrac(-val.num, val.den) : -val;
      }
      return parsePower();
    }

    function parsePower() {
      const base = parsePostfix();
      if (peek() === "^") {
        consume();
        return applyBinary(base, parseUnary(), "^");
      }
      return base;
    }

    function parsePostfix() {
      let val = parsePrimary();
      while (peek() === "!") {
        consume();
        val = applyFunction("fact", [val], angleUnit);
      }
      return val;
    }

    function parsePrimary() {
      const tok = peek();
      if (!tok) throw new Error("Invalid expression syntax.");

      if (tok === "(") {
        consume();
        const val = parseAddSub();
        if (consume() !== ")") throw new Error("Mismatched parentheses.");
        return val;
      }
      if (/^\d|^\./.test(tok)) {
        consume();
        return parseDecimalToFrac(tok);
      }
      if (CONSTANTS.has(tok)) {
        consume();
        return tok === "pi" ? Math.PI : Math.E;
      }
      if (FUNCTIONS.has(tok)) {
        const fn = consume();
        if (consume() !== "(") throw new Error(`Expected '(' after ${fn}.`);
        const args = [parseAddSub()];
        while (peek() === ",") {
          consume();
          args.push(parseAddSub());
        }
        if (consume() !== ")") throw new Error("Mismatched parentheses.");
        return applyFunction(fn, args, angleUnit);
      }
      throw new Error(`Invalid expression near '${tok}'.`);
    }

    const result = parseAddSub();
    if (idx !== tokens.length) throw new Error("Invalid expression syntax.");

    if (isFrac(result)) {
      return {
        result: fracToDecimalStr(result),
        fraction: formatFracStr(result),
      };
    }
    return {
      result: formatFloatStr(result),
      fraction: null,
    };
  }

  function approximateFraction(value, maxDen = 10000) {
    const sign = value < 0 ? -1n : 1n;
    const x = Math.abs(value);
    let h1 = 1n, h0 = 0n, k1 = 0n, k0 = 1n, b = x;
    while (true) {
      const a = BigInt(Math.floor(b));
      const h2 = a * h1 + h0;
      const k2 = a * k1 + k0;
      if (k2 > BigInt(maxDen)) break;
      h0 = h1; h1 = h2;
      k0 = k1; k1 = k2;
      const rem = b - Number(a);
      if (rem < 1e-12) break;
      b = 1 / rem;
    }
    return makeFrac(sign * h1, k1);
  }

  function toggleFractionDecimal(rawValue) {
    const text = String(rawValue).trim();
    if (!text) throw new Error("Value cannot be empty.");

    if (text.includes("/")) {
      const parts = text.split("/");
      if (parts.length !== 2) throw new Error("Invalid fraction format.");
      const left = parseDecimalToFrac(parts[0]);
      const right = parseDecimalToFrac(parts[1]);
      const frac = applyBinary(left, right, "/");
      return {
        decimal: fracToDecimalStr(frac),
        fraction: formatFracStr(frac),
      };
    }

    const exact = parseDecimalToFrac(text);
    const frac = exact.den <= 1_000_000n ? exact : approximateFraction(toNum(exact), 10_000);
    return {
      decimal: fracToDecimalStr(exact),
      fraction: formatFracStr(frac),
    };
  }

  window.LocalCalculatorEngine = {
    evaluateExpression,
    toggleFractionDecimal,
  };
})();
