"""Dora node entrypoint for Han's Robot E05-L Pro PAOS ToolEndpoint."""

from __future__ import annotations

import argparse
import asyncio
import time
import uuid
from pathlib import Path
from typing import Any

import pyarrow as pa
from dora import Node
from forge_common import get_logger
from forge_msgs import ToolMessage, ToolMessageSizeError
from forge_tool import ToolProtocolError
from forge_tool.dora import tool_envelope_to_message, tool_message_to_envelope

from .config import HansNodeConfig, load_config
from .driver import HansE05Robot
from .registration import GatewayLeaseAnnouncer
from .service import HansE05Service
from .tools import create_arm_binding

logger = get_logger(__name__)

TOOL_INPUT_ID = "tool_in"
TOOL_OUTPUT_ID = "tool_out"
_EXECUTION_MESSAGE_TYPES = frozenset(
    (
        "tool.invoke.request",
        "tool.status.request",
        "tool.result.request",
        "tool.control.request",
    )
)


class HansEndpointRuntime:
    """Drives DoraToolEndpointBinding, Gateway lease, and Action completion events on the Dora thread."""

    def __init__(self, node: Any, config: HansNodeConfig, service: HansE05Service) -> None:
        self._node = node
        self._config = config
        self._service = service
        self._endpoint_instance_id = str(uuid.uuid4())
        self._runner = asyncio.Runner()
        self._last_lease_state: str | None = None

        async def _send_batch(batch: pa.RecordBatch) -> None:
            self._node.send_output(TOOL_OUTPUT_ID, batch)

        self._binding = create_arm_binding(
            service,
            endpoint_id=config.endpoint_id,
            endpoint_instance_id=self._endpoint_instance_id,
            event_sink=_send_batch,
        )
        self._announcer = (
            GatewayLeaseAnnouncer(
                self._binding.handler.descriptor,
                endpoint_instance_id=self._endpoint_instance_id,
                response_timeout_ms=config.registration.response_timeout_ms,
                initial_backoff_ms=config.registration.initial_backoff_ms,
                max_backoff_ms=config.registration.max_backoff_ms,
            )
            if config.registration.enabled
            else None
        )

    def _send_envelope(self, envelope: Any) -> None:
        msg = tool_envelope_to_message(envelope, max_message_bytes=self._binding.max_message_bytes)
        self._node.send_output(TOOL_OUTPUT_ID, msg.to_arrow())

    def drive_tick(self) -> None:
        if self._announcer is not None:
            now = time.monotonic()
            request = self._announcer.poll(now)
            if request is not None:
                try:
                    self._send_envelope(request)
                except Exception as exc:  # noqa: BLE001
                    self._announcer.send_failed(request, now=now, error=exc)
                    logger.warning("[hans_e05] register send failed: %s", exc)

        for emitter, event in self._service.drain_pending_events():
            try:
                self._runner.run(emitter.emit(event))
            except Exception as exc:  # noqa: BLE001
                logger.warning("[hans_e05] failed emitting terminal event %s: %s", event.type, exc)

    def handle_tool_input(self, value: object) -> None:
        try:
            message = ToolMessage.from_arrow(value, max_payload_json_bytes=self._binding.max_message_bytes)
        except (ToolMessageSizeError, TypeError, ValueError) as exc:
            logger.warning("[hans_e05] rejected malformed tool_in message: %s", exc)
            return

        if message.message_type == "endpoint.registry.response":
            self._handle_registry_response(message)
            return

        if message.message_type not in _EXECUTION_MESSAGE_TYPES:
            logger.warning("[hans_e05] ignoring unsupported tool_in type=%s", message.message_type)
            return

        try:
            batches = self._runner.run(self._binding.dispatch_input(value))
        except ToolProtocolError as exc:
            logger.warning("[hans_e05] unroutable tool request code=%s: %s", exc.code, exc.message)
            return
        except Exception:  # noqa: BLE001
            logger.exception("[hans_e05] tool request dispatch failed")
            return

        for batch in batches:
            self._node.send_output(TOOL_OUTPUT_ID, batch)

    def _handle_registry_response(self, message: ToolMessage) -> None:
        if self._announcer is None:
            return
        try:
            envelope = tool_message_to_envelope(message, max_message_bytes=self._binding.max_message_bytes)
            handled = self._announcer.handle_response(envelope, now=time.monotonic())
        except (ToolProtocolError, TypeError, ValueError) as exc:
            logger.warning("[hans_e05] rejected registry response: %s", exc)
            return
        if handled:
            state = self._announcer.state
            if state != self._last_lease_state:
                self._last_lease_state = state
                logger.info("[hans_e05] gateway lease state=%s", state)

    def shutdown(self) -> None:
        if self._announcer is not None:
            request = self._announcer.stop(time.monotonic())
            if request is not None:
                try:
                    self._send_envelope(request)
                except Exception:  # noqa: BLE001
                    logger.exception("[hans_e05] best-effort unregister failed")
        self._service.shutdown()
        self._runner.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Han's Robot E05-L Pro PAOS Forge ToolEndpoint node")
    parser.add_argument("--config", type=Path, required=True, help="Path to hans_e05.yaml")
    args = parser.parse_args(argv)

    config = load_config(args.config)
    driver = HansE05Robot(
        ip=config.robot.ip,
        port=config.robot.port,
        rbt_id=config.robot.rbt_id,
        timeout=config.robot.socket_timeout_s,
    )
    service = HansE05Service(config, driver)

    node = Node()
    runtime = HansEndpointRuntime(node, config, service)
    logger.info(
        "[hans_e05] started endpoint=%s robot=%s:%s allow_motion=%s allow_io=%s",
        config.endpoint_id,
        config.robot.ip,
        config.robot.port,
        config.safety.allow_motion,
        config.safety.allow_io,
    )

    try:
        for event in node:
            etype = event["type"]
            if etype in {"STOP", "ERROR", "CLOSE"}:
                break
            if etype != "INPUT":
                continue
            event_id = event["id"]
            if event_id == TOOL_INPUT_ID:
                runtime.handle_tool_input(event["value"])
            elif event_id == "tick":
                runtime.drive_tick()
    finally:
        runtime.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
