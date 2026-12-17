"""MQTT client for ESP32 telemetry ingestion.

Subscribes to:
    pv/{site_id}/{device_id}/telemetry
    pv/{site_id}/{device_id}/status

Publishing to .../alerts is supported. The client runs in a background thread
and degrades gracefully (no broker -> logged warning, API still works).
"""

from __future__ import annotations

import json
import logging
import threading
from typing import Callable, Optional

from backend.app.core.config import get_settings

logger = logging.getLogger("mqtt")
_settings = get_settings()

_client = None
_lock = threading.Lock()
_message_handlers: list[Callable[[str, str, dict], None]] = []


def register_handler(fn: Callable[[str, str, dict], None]) -> None:
    _message_handlers.append(fn)


def _on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
    except Exception:
        logger.warning("Malformed MQTT payload on %s", msg.topic)
        return
    parts = msg.topic.split("/")
    site_id = parts[1] if len(parts) > 1 else "unknown"
    device_id = parts[2] if len(parts) > 2 else "unknown"
    for fn in _message_handlers:
        try:
            fn(device_id, site_id, payload)
        except Exception as e:
            logger.exception("handler error: %s", e)


def start_mqtt() -> Optional[object]:
    global _client
    import os
    if os.environ.get("VERCEL") == "1" or os.environ.get("APP_ENV") == "test":
        return None
    with _lock:
        if _client is not None:
            return _client
        try:
            import paho.mqtt.client as mqtt
        except Exception:
            logger.warning("paho-mqtt not installed; MQTT ingestion disabled.")
            return None
        c = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"pv-platform-{_settings.app_env}",
        )
        if _settings.mqtt_username:
            c.username_pw_set(_settings.mqtt_username, _settings.mqtt_password or None)
        c.on_message = _on_message
        c.reconnect_delay_set(min_delay=2, max_delay=30)
        try:
            c.connect(_settings.mqtt_broker_host, _settings.mqtt_broker_port, 60)
            c.subscribe(f"pv/{_settings.mqtt_site_id}/+/telemetry")
            c.subscribe(f"pv/{_settings.mqtt_site_id}/+/status")
            c.loop_start()
            _client = c
            logger.info("MQTT connected to %s:%s", _settings.mqtt_broker_host, _settings.mqtt_broker_port)
            return _client
        except Exception as e:
            logger.warning("MQTT connect failed (%s); running without broker.", e)
            return None


def publish_alert(site_id: str, device_id: str, alert: dict) -> None:
    if _client is None:
        return
    _client.publish(f"pv/{site_id}/{device_id}/alerts", json.dumps(alert), qos=1)
