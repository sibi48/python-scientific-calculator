"""Unit and HTTP integration tests for the Python Scientific Calculator server."""

import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from calculator_engine import (
    CalculationError,
    calculate,
    evaluate_expression,
    toggle_fraction_decimal,
)
from server import create_server


class CalculateUnitTests(unittest.TestCase):
    def test_basic_operations(self) -> None:
        self.assertEqual(calculate("12", "8", "add"), "20")
        self.assertEqual(calculate("12", "8", "subtract"), "4")
        self.assertEqual(calculate("12", "8", "multiply"), "96")
        self.assertEqual(calculate("12", "8", "divide"), "1.5")
        self.assertEqual(calculate("2", "10", "power"), "1024")
        self.assertEqual(calculate("10", "3", "mod"), "1")
        self.assertEqual(calculate("27", "3", "nth_root"), "3")

    def test_decimal_precision(self) -> None:
        self.assertEqual(calculate("0.1", "0.2", "add"), "0.3")
        self.assertEqual(calculate("1.5", "0.5", "add"), "2")
        self.assertEqual(calculate("-5", "5", "add"), "0")
        self.assertEqual(calculate("-0", "1", "multiply"), "0")

    def test_fractions_and_conversions(self) -> None:
        res = evaluate_expression("1/2 + 1/3")
        self.assertEqual(res["fraction"], "5/6")
        self.assertEqual(res["result"], "0.833333333333")

        res2 = evaluate_expression("3/4 * 2/5")
        self.assertEqual(res2["fraction"], "3/10")
        self.assertEqual(res2["result"], "0.3")

        self.assertEqual(
            toggle_fraction_decimal("0.125"),
            {"decimal": "0.125", "fraction": "1/8"},
        )
        self.assertEqual(
            toggle_fraction_decimal("3/8"),
            {"decimal": "0.375", "fraction": "3/8"},
        )

    def test_powers_and_roots(self) -> None:
        self.assertEqual(evaluate_expression("2^10")["result"], "1024")
        self.assertEqual(evaluate_expression("2^-3")["fraction"], "1/8")
        self.assertEqual(evaluate_expression("2^-3")["result"], "0.125")
        self.assertEqual(evaluate_expression("(9/16)^(1/2)")["fraction"], "3/4")
        self.assertEqual(evaluate_expression("(-8)^(1/3)")["result"], "-2")
        self.assertEqual(evaluate_expression("cbrt(-27)")["result"], "-3")
        self.assertEqual(evaluate_expression("root(81, 4)")["result"], "3")
        self.assertEqual(evaluate_expression("sqrt(9/16)")["fraction"], "3/4")

    def test_scientific_functions_and_implicit_multiplication(self) -> None:
        self.assertEqual(evaluate_expression("sin(30)", angle_unit="deg")["result"], "0.5")
        self.assertEqual(evaluate_expression("cos(90)", angle_unit="deg")["result"], "0")
        self.assertEqual(evaluate_expression("sin(pi/6)", angle_unit="rad")["result"], "0.5")
        self.assertEqual(evaluate_expression("asin(0.5)", angle_unit="deg")["result"], "30")
        self.assertEqual(evaluate_expression("log(1000)")["result"], "3")
        self.assertEqual(evaluate_expression("ln(e)")["result"], "1")
        self.assertEqual(evaluate_expression("log2(8)")["result"], "3")
        self.assertEqual(evaluate_expression("5!")["result"], "120")
        self.assertEqual(evaluate_expression("(2 + 3)!")["result"], "120")
        self.assertEqual(evaluate_expression("abs(-7)")["result"], "7")
        self.assertEqual(evaluate_expression("10 mod 3")["result"], "1")
        self.assertEqual(evaluate_expression("2(3 + 4)")["result"], "14")
        self.assertEqual(evaluate_expression("2cos(0)", angle_unit="deg")["result"], "2")

    def test_error_cases(self) -> None:
        with self.assertRaisesRegex(CalculationError, "divide by zero"):
            calculate("5", "0", "divide")
        with self.assertRaisesRegex(CalculationError, "Unsupported operation"):
            calculate("5", "2", "unknown")
        with self.assertRaisesRegex(CalculationError, "Tangent is undefined"):
            evaluate_expression("tan(90)", angle_unit="deg")
        with self.assertRaisesRegex(CalculationError, "Square root of a negative"):
            evaluate_expression("sqrt(-4)")
        with self.assertRaisesRegex(CalculationError, "positive numbers"):
            evaluate_expression("ln(0)")
        with self.assertRaisesRegex(CalculationError, "non-negative integer"):
            evaluate_expression("(-3)!")
        with self.assertRaisesRegex(CalculationError, "out of range"):
            evaluate_expression("1e400")


class ServerIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def _post_json(self, path: str, payload: dict) -> tuple[int, dict]:
        data = json.dumps(payload).encode("utf-8")
        req = Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_serves_ui_and_assets(self) -> None:
        for path, expected_snippet in [
            ("/", "Python Scientific Calculator"),
            ("/styles.css", ".calculator"),
            ("/app.js", "/api/evaluate"),
        ]:
            with urlopen(f"{self.base_url}{path}") as resp:
                self.assertEqual(resp.status, 200)
                body = resp.read().decode("utf-8")
                self.assertIn(expected_snippet, body)

    def test_health_endpoint(self) -> None:
        with urlopen(f"{self.base_url}/health") as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(json.loads(resp.read().decode("utf-8")), {"status": "ok"})

    def test_evaluate_endpoint(self) -> None:
        status, body = self._post_json(
            "/api/evaluate",
            {"expression": "sin(30) + 1/4", "angle_unit": "deg"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["result"], "0.75")

        status, frac_body = self._post_json(
            "/api/evaluate",
            {"expression": "1/2 + 1/3", "angle_unit": "deg"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(frac_body["fraction"], "5/6")

    def test_convert_endpoint(self) -> None:
        status, body = self._post_json("/api/convert", {"value": "0.75"})
        self.assertEqual(status, 200)
        self.assertEqual(body, {"decimal": "0.75", "fraction": "3/4"})

    def test_calculate_endpoint_divide_by_zero(self) -> None:
        with self.assertRaises(HTTPError) as ctx:
            self._post_json(
                "/api/calculate",
                {"left": "7", "right": "0", "operation": "divide"},
            )
        self.assertEqual(ctx.exception.code, 400)
        body = json.loads(ctx.exception.read().decode("utf-8"))
        self.assertIn("divide by zero", body["error"])


if __name__ == "__main__":
    unittest.main()
