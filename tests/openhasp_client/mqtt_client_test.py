import asyncio
from types import SimpleNamespace

from aiomqtt import Topic

from openhasp_config_manager.openhasp_client.mqtt_client import MqttClient
from tests import TestBase


class TestMqttClient(TestBase):
    async def test_subscription(self):
        mqtt_client = MqttClient("localhost", 1883, "test", "test")

        async def callback(topic, payload):
            pass

        await mqtt_client.subscribe(topic="test", callback=callback)

        assert mqtt_client._callbacks == {"test": [callback]}

        await mqtt_client.cancel_callback(callback=callback)

    async def test_cancel_subscription(self):
        mqtt_client = MqttClient("localhost", 1883, "test", "test")

        async def callback(topic, payload):
            pass

        await mqtt_client.subscribe(topic="test", callback=callback)
        await mqtt_client.cancel_callback(callback=callback)

        assert mqtt_client._callbacks == {"test": []}

    async def test_connection_listener(self):
        # GIVEN
        connected = asyncio.Event()
        events = []

        class _FakeClient:
            def __init__(self, fail: bool):
                self._fail = fail

            async def __aenter__(self):
                if self._fail:
                    raise ConnectionRefusedError("refused")
                return self

            async def __aexit__(self, *exc):
                pass

            async def subscribe(self, topic):
                pass

            @property
            def messages(self):
                return self._messages()

            async def _messages(self):
                await asyncio.Event().wait()
                yield  # pragma: no cover

        attempts = []

        class _MqttClient(MqttClient):
            def _create_mqtt_client(self):
                attempts.append(1)
                return _FakeClient(fail=len(attempts) == 1)

        mqtt_client = _MqttClient("localhost", 1883, "test", "test")
        mqtt_client._reconnect_interval_seconds = 0

        def listener(is_connected, error):
            events.append((is_connected, None if error is None else str(error)))
            if is_connected:
                connected.set()

        mqtt_client.add_connection_listener(listener)

        async def callback(topic, payload):
            pass

        # WHEN
        await mqtt_client.subscribe(topic="test", callback=callback)
        await asyncio.wait_for(connected.wait(), timeout=1)

        # THEN
        assert events == [(False, "refused"), (True, None)]
        await asyncio.wait_for(mqtt_client.wait_until_subscribed(), timeout=1)

        mqtt_client.remove_connection_listener(listener)
        await mqtt_client.cancel_callback(callback=callback)
        # the last callback closes the connection
        assert not mqtt_client._subscribed.is_set()

    async def test_a_callback_that_subscribes_another_topic_does_not_break_the_message_handling(self):
        # e.g. a request for the state of another object, started while a message is handled
        mqtt_client = MqttClient("localhost", 1883, "test", "test")
        received = []

        async def other(topic, payload):
            pass

        async def callback(topic, payload):
            received.append(topic)
            mqtt_client._callbacks["hasp/plate/state/p2b2"] = [other]
            mqtt_client._callbacks.pop("hasp/plate/state/p1b1")

        mqtt_client._callbacks = {"hasp/plate/state/p1b1": [callback], "hasp/#": [callback]}

        await mqtt_client._handle_message(SimpleNamespace(topic=Topic("hasp/plate/state/p1b1"), payload=b"{}"))

        # both callbacks of the time the message arrived got it
        assert received == ["hasp/plate/state/p1b1", "hasp/plate/state/p1b1"]

    async def test_a_failing_callback_does_not_stop_the_others(self):
        mqtt_client = MqttClient("localhost", 1883, "test", "test")
        received = []

        async def failing(topic, payload):
            raise ValueError("broken")

        async def callback(topic, payload):
            received.append(topic)

        mqtt_client._callbacks = {"hasp/#": [failing, callback]}

        await mqtt_client._handle_message(SimpleNamespace(topic=Topic("hasp/plate/state/p1b1"), payload=b"{}"))

        assert received == ["hasp/plate/state/p1b1"]
