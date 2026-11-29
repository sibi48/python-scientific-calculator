"""Localhost HTTP server and API for the Python Scientific Calculator app."""

from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from typing import Any

from calculator_engine import (
    CalculationError,
    calculate,
    evaluate_expression,
    format_decimal,
    toggle_fraction_decimal,
)


ROOT_DIR = Path(__file__).resolve().parent
STATIC_DIR = ROOT_DIR / "static"


class CalculatorHandler(SimpleHTTPRequestHandler):
    """Serves static calculator UI assets and handles calculation API routes."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any] | None:
        content_length = self.headers.get("Content-Length")
        if not content_length or not content_length.isdigit():
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing or invalid Content-Length."})
            return None

        length = int(content_length)
        if length > 16384:
            self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Payload too large."})
            return None

        raw_body = self.rfile.read(length)
        try:
            data = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})
            return None

        if not isinstance(data, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "JSON body must be an object."})
            return None

        return data

    def do_GET(self) -> None:
        clean_path = self.path.split("?", 1)[0]
        if clean_path == "/health":
            self._send_json(HTTPStatus.OK, {"status": "ok"})
            return
        if clean_path == "/":
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self) -> None:
        clean_path = self.path.split("?", 1)[0]
        if clean_path not in {"/api/calculate", "/api/evaluate", "/api/convert"}:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found."})
            return

        data = self._read_json_body()
        if data is None:
            return

        try:
            if clean_path == "/api/calculate":
                result = calculate(data.get("left"), data.get("right"), str(data.get("operation", "")))
                self._send_json(HTTPStatus.OK, {"result": result})
                return

            if clean_path == "/api/evaluate":
                expression = str(data.get("expression", ""))
                angle_unit = str(data.get("angle_unit", "deg")).lower()
                payload = evaluate_expression(expression, angle_unit=angle_unit)
                self._send_json(HTTPStatus.OK, payload)
                return

            payload = toggle_fraction_decimal(data.get("value", ""))
            self._send_json(HTTPStatus.OK, payload)
        except CalculationError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    def log_message(self, format: str, *args: Any) -> None:
        print(f"[{self.log_date_time_string()}] {self.address_string()} - {format % args}")


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    """Create and return a configured ThreadingHTTPServer instance."""
    return ThreadingHTTPServer((host, port), CalculatorHandler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Python Scientific Calculator web server.")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    args = parser.parse_args()

    server = create_server(args.host, args.port)
    actual_host, actual_port = server.server_address
    print(f"Calculator server running at http://{actual_host}:{actual_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down calculator server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
