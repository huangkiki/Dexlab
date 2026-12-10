"""Runnable headless RoboAPI → controller → MuJoCo → scorer closed-loop example (#279).

Supports either a real RoboAPI server (reading ``POKE_ROBOAPI_KEY`` from the
environment) or ``--mock`` with a deterministic local HTTP mock server to test
passing grasp-and-hold execution and structured failure modes without network
access or credentials.
"""

from __future__ import annotations

import argparse
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from dexlab.roboapi_closed_loop import (
    EpisodeBudget,
    RoboApiTaskBinding,
    run_closed_loop_episode,
)
from dexlab.roboapi_poke import DEFAULT_BASE_URL, RoboApiClient


def _interp_rows(
    start: list[float],
    end: list[float],
    steps: int,
) -> list[list[float]]:
    rows: list[list[float]] = []
    for i in range(1, steps + 1):
        alpha = i / float(steps)
        row = [start[j] + alpha * (end[j] - start[j]) for j in range(3)]
        row.extend([0.0, 1.0, 0.0, 0.0])
        row.append(start[7] + alpha * (end[7] - start[7]))
        rows.append(row)
    return rows


def build_mock_chunk(
    *,
    mode: str,
    turn: int,
    state: list[float],
    target_xy: tuple[float, float] = (0.0, -0.05),
) -> list[list[float]]:
    """Deterministic multi-turn action chunks for local mock-server verification."""
    tx, ty = target_xy
    if mode == "bad_quat":
        return [[state[0], state[1], state[2], 0.0, 0.0, 0.0, 0.0, 1.0]]
    if mode == "bad_gripper":
        return [[state[0], state[1], state[2], 0.0, 1.0, 0.0, 0.0, 1.8]]
    if mode == "out_of_workspace":
        return [[0.0, 0.0, 0.05, 0.0, 1.0, 0.0, 0.0, 1.0]]
    if mode == "excessive_jump":
        return [[state[0] + 0.15, state[1], state[2], 0.0, 1.0, 0.0, 0.0, 1.0]]
    if mode == "noop":
        return [[state[0], state[1], state[2], 0.0, 1.0, 0.0, 0.0, 1.0] for _ in range(15)]
    if mode == "grasp_hold":
        if turn == 1:
            # Move above cube and descend to grasp height (flange z = 0.183 => pad center z = 0.020 m)
            above = [tx, ty, 0.27, 0.0, 1.0, 0.0, 0.0, 1.0]
            grasp = [tx, ty, 0.183, 0.0, 1.0, 0.0, 0.0, 1.0]
            return _interp_rows(state, above, 10) + _interp_rows(above, grasp, 10)
        if turn == 2:
            # Close Robotiq 2F-85 on the 40 mm cube, settle, then lift to z = 0.33 m (clearance > 120 mm)
            grasp_open = [tx, ty, 0.183, 0.0, 1.0, 0.0, 0.0, 1.0]
            grasp_closed = [tx, ty, 0.183, 0.0, 1.0, 0.0, 0.0, 0.0]
            lifted = [tx, ty, 0.33, 0.0, 1.0, 0.0, 0.0, 0.0]
            return (
                _interp_rows(grasp_open, grasp_closed, 8)
                + [list(grasp_closed) for _ in range(6)]
                + _interp_rows(grasp_closed, lifted, 16)
            )
        # Turn 3+: hold steadily above table
        hold = [tx, ty, 0.33, 0.0, 1.0, 0.0, 0.0, 0.0]
        return [list(hold) for _ in range(42)]
    raise ValueError(f"Unknown mock mode: {mode}")


class LocalMockPokeServer:
    """In-process HTTP server implementing the Poke RoboAPI contract for testing."""

    def __init__(
        self,
        *,
        mode: str = "grasp_hold",
        target_xy: tuple[float, float] = (0.0, -0.05),
        fail_http_status: int | None = None,
        schema_override: dict[str, Any] | None = None,
    ):
        self.mode = mode
        self.target_xy = target_xy
        self.fail_http_status = fail_http_status
        self.schema_override = schema_override
        self.calls: list[tuple[str, dict[str, Any]]] = []

        outer = self

        class _MockHandler(BaseHTTPRequestHandler):
            def _send(self, status: int, payload: Any, request_id: str | None = None) -> None:
                body = json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                if request_id:
                    self.send_header("X-Request-ID", request_id)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _body(self) -> dict[str, Any]:
                length = int(self.headers.get("Content-Length", "0"))
                return json.loads(self.rfile.read(length) or b"{}")

            def do_GET(self) -> None:
                if self.path == "/models":
                    self._send(200, {"data": [{"id": "mock-grasp-policy-v1"}]})
                elif self.path.startswith("/models/") and self.path.endswith("/schema"):
                    schema = outer.schema_override or {
                        "id": "vision-input-v1",
                        "model": "mock-grasp-policy-v1",
                        "inputs": {
                            "type": "object",
                            "required": ["state"],
                            "properties": {
                                "state": {"type": "array", "minItems": 8, "maxItems": 8}
                            },
                        },
                        "text": {"max_chars": 4096, "non_empty": True},
                    }
                    self._send(200, schema)
                else:
                    self._send(404, {"error": {"message": "not found"}})

            def do_POST(self) -> None:
                payload = self._body()
                if self.path == "/sessions":
                    outer.calls.append(("create_session", payload))
                    self._send(
                        200,
                        {
                            "id": "session_mock_001",
                            "model": payload["model"],
                            "status": "open",
                            "next_turn": 1,
                        },
                    )
                    return
                if self.path == "/chat/completions":
                    outer.calls.append(("chat_completion", payload))
                    if outer.fail_http_status is not None:
                        self._send(
                            outer.fail_http_status,
                            {"error": {"message": f"injected HTTP {outer.fail_http_status}"}},
                        )
                        return
                    turn = int(payload["metadata"]["turn"])
                    user_msg = payload["messages"][-1]
                    text_part = next(
                        part["text"] for part in user_msg["content"] if part["type"] == "text"
                    )
                    state = json.loads(text_part)["state"]
                    actions = build_mock_chunk(
                        mode=outer.mode,
                        turn=turn,
                        state=state,
                        target_xy=outer.target_xy,
                    )
                    tool_call_id = f"call_mock_{turn:024x}"
                    response = {
                        "id": f"chatcmpl-mock-{turn}",
                        "choices": [
                            {
                                "index": 0,
                                "finish_reason": "tool_calls",
                                "message": {
                                    "role": "assistant",
                                    "content": None,
                                    "tool_calls": [
                                        {
                                            "id": tool_call_id,
                                            "type": "function",
                                            "function": {
                                                "name": "execute_actions",
                                                "arguments": json.dumps({"output": actions}),
                                            },
                                        }
                                    ],
                                },
                            }
                        ],
                        "metadata": {
                            "session_id": payload["metadata"]["session_id"],
                            "turn": str(turn),
                            "next_turn": str(turn + 1),
                        },
                    }
                    self._send(200, response, request_id=f"reqmock{turn:025x}")
                    return
                if self.path.startswith("/sessions/") and self.path.endswith("/close"):
                    outer.calls.append(("close_session", payload))
                    self._send(
                        200,
                        {
                            "id": "session_mock_001",
                            "status": "closed",
                            "reason": payload.get("reason"),
                            "messages": payload.get("messages", []),
                        },
                    )
                    return
                self._send(404, {"error": {"message": "not found"}})

            def log_message(self, *_: Any) -> None:
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _MockHandler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        port = self._server.server_address[1]
        return f"http://127.0.0.1:{port}"

    def __enter__(self) -> LocalMockPokeServer:
        self._thread.start()
        return self

    def __exit__(self, *_: Any) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--model", default="mock-grasp-policy-v1")
    parser.add_argument("--instruction", default="Grasp the red cube and hold it above the table")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--max-turns", type=int, default=3)
    parser.add_argument("--max-steps", type=int, default=92)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument(
        "--mock",
        choices=("grasp_hold", "noop", "bad_quat", "bad_gripper", "out_of_workspace", "excessive_jump"),
        default=None,
        help="Run against a deterministic local mock Poke server instead of a remote endpoint",
    )
    args = parser.parse_args(argv)

    binding = RoboApiTaskBinding()
    budget = EpisodeBudget(max_turns=args.max_turns, max_control_steps=args.max_steps)

    if args.mock is not None:
        with LocalMockPokeServer(mode=args.mock) as mock_server:
            client = RoboApiClient("sk-local-mock-never-persisted", base_url=mock_server.base_url)
            manifest = run_closed_loop_episode(
                client=client,
                model_id=args.model,
                instruction=args.instruction,
                output_dir=args.output_dir,
                binding=binding,
                budget=budget,
                seed=args.seed,
                evaluation_tier="local_unverified",
            )
    else:
        api_key = os.environ.get("POKE_ROBOAPI_KEY")
        if not api_key:
            raise SystemExit("Set POKE_ROBOAPI_KEY or pass --mock <mode> for offline testing")
        client = RoboApiClient(api_key, base_url=args.base_url)
        manifest = run_closed_loop_episode(
            client=client,
            model_id=args.model,
            instruction=args.instruction,
            output_dir=args.output_dir,
            binding=binding,
            budget=budget,
            seed=args.seed,
            evaluation_tier="local_unverified",
        )

    print(
        json.dumps(
            {
                "task_id": manifest["task_id"],
                "evaluation_tier": manifest["evaluation_tier"],
                "execution": manifest["execution"],
                "score": manifest["score"],
                "manifest_path": str(args.output_dir / "manifest.json"),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
