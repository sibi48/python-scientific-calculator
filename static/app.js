(() => {
  const screenEl = document.getElementById("screen");
  const expressionEl = document.getElementById("expression");
  const altValueEl = document.getElementById("alt-value");
  const statusPillsEl = document.getElementById("status-pills");
  const keypadEl = document.querySelector(".keypad");

  const btn2nd = document.getElementById("btn-2nd");
  const btnAngle = document.getElementById("btn-angle");
  const btnFormat = document.getElementById("btn-format");

  const historyToggleBtn = document.getElementById("history-toggle");
  const historyPanel = document.getElementById("history-panel");
  const historyListEl = document.getElementById("history-list");
  const clearHistoryBtn = document.getElementById("clear-history");

  const state = {
    expr: "",
    lastExpr: "",
    decimalResult: "0",
    fractionResult: null,
    angleUnit: "deg",
    displayMode: "dec", // "dec" | "frac"
    secondMode: false,
    justEvaluated: false,
    error: null,
    busy: false,
    history: [],
  };

  function currentPrimaryResult() {
    if (state.displayMode === "frac" && state.fractionResult) {
      return state.fractionResult;
    }
    return state.decimalResult;
  }

  function updateStatusAndButtons() {
    btn2nd.classList.toggle("is-active", state.secondMode);
    btnAngle.textContent = state.angleUnit.toUpperCase();
    btnFormat.textContent = state.displayMode.toUpperCase();
    btnFormat.classList.toggle("is-active", state.displayMode === "frac");
    statusPillsEl.textContent = `${state.angleUnit.toUpperCase()} · ${state.displayMode.toUpperCase()}`;

    keypadEl.querySelectorAll("[data-label2]").forEach((btn) => {
      btn.textContent = state.secondMode ? btn.dataset.label2 : btn.dataset.label;
    });
  }

  function updateDisplay() {
    updateStatusAndButtons();

    if (state.error) {
      expressionEl.textContent = state.lastExpr || state.expr || "\u00a0";
      screenEl.textContent = state.error;
      screenEl.classList.add("is-error");
      altValueEl.textContent = "\u00a0";
      return;
    }

    screenEl.classList.remove("is-error");

    if (state.justEvaluated) {
      expressionEl.textContent = `${state.lastExpr} =`;
      const primary = currentPrimaryResult();
      screenEl.textContent = primary;

      if (state.fractionResult && state.fractionResult !== primary) {
        altValueEl.textContent =
          state.displayMode === "frac"
            ? `≈ ${state.decimalResult}`
            : `= ${state.fractionResult}`;
      } else if (state.displayMode === "frac" && state.fractionResult) {
        altValueEl.textContent = `= ${state.decimalResult}`;
      } else {
        altValueEl.textContent = "\u00a0";
      }
    } else {
      expressionEl.textContent = state.lastExpr ? `Ans = ${currentPrimaryResult()}` : "\u00a0";
      screenEl.textContent = state.expr || "0";
      altValueEl.textContent = "\u00a0";
    }

    screenEl.scrollLeft = screenEl.scrollWidth;
    expressionEl.scrollLeft = expressionEl.scrollWidth;
  }

  function renderHistory() {
    historyListEl.innerHTML = "";
    if (state.history.length === 0) {
      const empty = document.createElement("li");
      empty.className = "history-empty";
      empty.textContent = "No calculations yet.";
      historyListEl.appendChild(empty);
      return;
    }

    state.history.forEach((item) => {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "history-item";

      const exprSpan = document.createElement("span");
      exprSpan.className = "history-expr";
      exprSpan.textContent = `${item.expr} =`;

      const resSpan = document.createElement("span");
      resSpan.className = "history-res";
      resSpan.textContent =
        state.displayMode === "frac" && item.fraction ? item.fraction : item.result;

      btn.appendChild(exprSpan);
      btn.appendChild(resSpan);
      btn.addEventListener("click", () => {
        state.error = null;
        state.justEvaluated = false;
        const val =
          state.displayMode === "frac" && item.fraction ? item.fraction : item.result;
        state.expr = state.expr ? `${state.expr}${val}` : val;
        updateDisplay();
      });

      li.appendChild(btn);
      historyListEl.appendChild(li);
    });
  }

  function resetAll() {
    state.expr = "";
    state.lastExpr = "";
    state.decimalResult = "0";
    state.fractionResult = null;
    state.justEvaluated = false;
    state.error = null;
    updateDisplay();
  }

  function startsWithOperator(token) {
    return ["+", "−", "×", "÷", "^", "/", "!", " mod "].some((op) =>
      token.startsWith(op)
    );
  }

  function appendToken(token) {
    if (state.error) {
      state.error = null;
      state.expr = "";
    }

    if (state.justEvaluated) {
      if (startsWithOperator(token)) {
        const seed =
          state.fractionResult && token === "/"
            ? `(${state.fractionResult})`
            : currentPrimaryResult();
        state.expr = seed;
      } else {
        state.expr = "";
      }
      state.justEvaluated = false;
    }

    if (!state.expr && token === ".") {
      state.expr = "0.";
    } else {
      state.expr += token;
    }
    updateDisplay();
  }

  function appendFunction(fnName) {
    if (state.error) {
      state.error = null;
      state.expr = "";
    }
    if (state.justEvaluated) {
      state.expr = "";
      state.justEvaluated = false;
    }
    state.expr += `${fnName}(`;
    updateDisplay();
  }

  function backspace() {
    if (state.error) {
      resetAll();
      return;
    }
    if (state.justEvaluated) {
      state.expr = currentPrimaryResult();
      state.justEvaluated = false;
    }
    if (state.expr.endsWith(" mod ")) {
      state.expr = state.expr.slice(0, -5);
    } else {
      state.expr = state.expr.slice(0, -1);
    }
    updateDisplay();
  }

  function toggleSign() {
    if (state.error) return;

    if (state.justEvaluated) {
      const val = currentPrimaryResult();
      if (val === "0") return;
      state.expr = val.startsWith("-") ? val.slice(1) : `-${val}`;
      state.justEvaluated = false;
      updateDisplay();
      return;
    }

    if (!state.expr) {
      state.expr = "-";
      updateDisplay();
      return;
    }

    const match = state.expr.match(/(.*?)(\(-)?(\d+(?:\.\d*)?|\.\d+)$/);
    if (!match) {
      state.expr = state.expr.startsWith("-") ? state.expr.slice(1) : `-(${state.expr})`;
      updateDisplay();
      return;
    }

    const [, prefix, negParen, num] = match;
    if (negParen) {
      state.expr = `${prefix}${num}`;
    } else if (prefix.endsWith("-")) {
      state.expr = `${prefix.slice(0, -1)}${num}`;
    } else {
      state.expr = `${prefix}(-${num}`;
    }
    updateDisplay();
  }

  class ApiValidationError extends Error {}

  async function postJson(url, body) {
    try {
      const response = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const contentType = response.headers.get("content-type") || "";
      if (contentType.includes("application/json")) {
        const data = await response.json();
        if (!response.ok) {
          throw new ApiValidationError(data.error || "Calculation error.");
        }
        return data;
      }
    } catch (err) {
      if (err instanceof ApiValidationError || !window.LocalCalculatorEngine) {
        throw err;
      }
    }

    if (url === "/api/evaluate") {
      return window.LocalCalculatorEngine.evaluateExpression(body.expression, body.angle_unit);
    }
    if (url === "/api/convert") {
      return window.LocalCalculatorEngine.toggleFractionDecimal(body.value);
    }
    throw new Error("Unsupported endpoint.");
  }

  async function evaluate() {
    if (state.busy) return;
    const rawExpr = state.expr.trim();
    if (!rawExpr) {
      return;
    }

    state.busy = true;
    try {
      const data = await postJson("/api/evaluate", {
        expression: rawExpr,
        angle_unit: state.angleUnit,
      });

      state.error = null;
      state.lastExpr = rawExpr;
      state.decimalResult = data.result;
      state.fractionResult = data.fraction;
      state.justEvaluated = true;

      state.history.unshift({
        expr: rawExpr,
        result: data.result,
        fraction: data.fraction,
      });
      if (state.history.length > 25) {
        state.history.pop();
      }
      renderHistory();
    } catch (err) {
      state.error = err.message;
      state.lastExpr = rawExpr;
    } finally {
      state.busy = false;
      updateDisplay();
    }
  }

  async function convertCurrentValue() {
    if (state.busy || state.error) return;

    if (state.justEvaluated && state.fractionResult) {
      state.displayMode = state.displayMode === "dec" ? "frac" : "dec";
      updateDisplay();
      renderHistory();
      return;
    }

    const target = state.justEvaluated ? currentPrimaryResult() : state.expr.trim();
    if (!target) return;

    state.busy = true;
    try {
      const data = await postJson("/api/convert", { value: target });
      const showingFrac = target.includes("/");
      const nextVal = showingFrac ? data.decimal : data.fraction;

      if (state.justEvaluated) {
        state.decimalResult = data.decimal;
        state.fractionResult = data.fraction;
        state.displayMode = showingFrac ? "dec" : "frac";
      } else {
        state.expr = nextVal;
      }
      state.error = null;
    } catch (err) {
      state.error = err.message;
    } finally {
      state.busy = false;
      updateDisplay();
      renderHistory();
    }
  }

  keypadEl.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;

    if (button.dataset.fn) {
      const fnName = state.secondMode && button.dataset.fn2 ? button.dataset.fn2 : button.dataset.fn;
      appendFunction(fnName);
      return;
    }

    if (button.dataset.power) {
      const exp = state.secondMode && button.dataset.power2 ? button.dataset.power2 : button.dataset.power;
      appendToken(`^${exp}`);
      return;
    }

    if (button.dataset.insert !== undefined) {
      const tok =
        state.secondMode && button.dataset.insert2 !== undefined
          ? button.dataset.insert2
          : button.dataset.insert;
      appendToken(tok);
      return;
    }

    switch (button.dataset.action) {
      case "second":
        state.secondMode = !state.secondMode;
        updateDisplay();
        break;
      case "angle":
        state.angleUnit = state.angleUnit === "deg" ? "rad" : "deg";
        updateDisplay();
        break;
      case "format":
        state.displayMode = state.displayMode === "dec" ? "frac" : "dec";
        updateDisplay();
        renderHistory();
        break;
      case "convert":
        convertCurrentValue();
        break;
      case "clear":
        resetAll();
        break;
      case "sign":
        toggleSign();
        break;
      case "backspace":
        backspace();
        break;
      case "equals":
        evaluate();
        break;
    }
  });

  historyToggleBtn.addEventListener("click", () => {
    const isHidden = historyPanel.hidden;
    historyPanel.hidden = !isHidden;
    historyToggleBtn.setAttribute("aria-expanded", String(isHidden));
  });

  clearHistoryBtn.addEventListener("click", () => {
    state.history = [];
    renderHistory();
  });

  document.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const { key } = event;

    if (/^[0-9]$/.test(key) || ["(", ")", ".", "^", "!"].includes(key)) {
      appendToken(key);
    } else if (key === "+") {
      appendToken("+");
    } else if (key === "-") {
      appendToken("−");
    } else if (key === "*") {
      appendToken("×");
    } else if (key === "/") {
      event.preventDefault();
      appendToken("/");
    } else if (key === "%") {
      appendToken(" mod ");
    } else if (key === "Enter" || key === "=") {
      event.preventDefault();
      evaluate();
    } else if (key === "Backspace") {
      backspace();
    } else if (key === "Escape" || key === "Delete") {
      resetAll();
    }
  });

  renderHistory();
  updateDisplay();
})();
