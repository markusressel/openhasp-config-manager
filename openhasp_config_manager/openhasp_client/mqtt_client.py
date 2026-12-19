import asyncio
import json
import logging
import uuid
from typing import Callable, List, Dict, Optional, Awaitable

from aiomqtt import Client, Message

_LOGGER = logging.getLogger(__name__)


class MqttClient:
    def __init__(self, host: str, port: int, mqtt_user: str, mqtt_password: str):
        self._mqtt_client_id = "openhasp-config-manager"
        self._host = host
        self._port = port
        self._mqtt_user = mqtt_user
        self._mqtt_password = mqtt_password
        self._reconnect_interval_seconds = 5

        self._mqtt_client_task: Optional[asyncio.Task] = None
        self._callbacks: Dict[str, List[Callable[[str, bytes], Awaitable[None]]]] = {}
        self._connection_listeners: List[Callable[[bool, Optional[Exception]], None]] = []
        self.__mqtt_client: Optional[Client] = None
        # set while the connection started by `subscribe` is subscribed to the broker
        self._subscribed = asyncio.Event()

    async def publish(self, topic: str, payload: str | Dict | List = None):
        """
        Publish a message to a topic
        :param topic: topic to publish to
        :param payload: payload to publish
        """
        if isinstance(payload, dict) or isinstance(payload, list):
            payload = json.dumps(payload)

        if self.__mqtt_client is not None:
            await self.__mqtt_client.publish(topic, payload=payload)
        else:
            async with self._create_mqtt_client() as client:
                await client.publish(topic, payload=payload)

    async def subscribe(self, topic: str, callback: Callable[[str, bytes], Awaitable[None]]):
        """
        Subscribe to a topic and call the callback when a message is received
        :param topic: topic to subscribe to
        :param callback: function to call when a message is received
        """
        if topic not in self._callbacks:
            self._callbacks[topic] = []
        if callback not in self._callbacks[topic]:
            self._callbacks[topic].append(callback)

        if self._mqtt_client_task is None:
            await self._start_mqtt_client_task()

    async def wait_until_subscribed(self):
        """
        Wait until the connection started by `subscribe` receives messages. A request whose answer is awaited with
        `subscribe` must only be sent after that, otherwise the answer can arrive before the subscription.
        """
        await self._subscribed.wait()

    async def cancel_callback(self, topic: str = None, callback: Callable = None):
        """
        Cancel a single subscription callback or all callbacks for a specific topic
        :param topic: the topic to cancel all callbacks for
        :param callback: the specific callback to cancel
        """
        if topic is None and callback is None:
            raise ValueError("Must specify either topic, callback or both")

        if topic is not None and callback is not None:
            self._callbacks[topic] = list(filter(lambda x: x != callback, self._callbacks[topic]))

        elif topic is not None and topic in self._callbacks:
            self._callbacks.pop(topic)
        else:
            for topic in self._callbacks.keys():
                self._callbacks[topic] = list(filter(lambda x: x != callback, self._callbacks[topic]))

        if not any(self._callbacks.values()):
            await self._stop_mqtt_client_task()

    def add_connection_listener(self, listener: Callable[[bool, Optional[Exception]], None]):
        """
        Get notified when the subscription connection (started by `subscribe`) connects to the broker,
        or fails to connect or loses the connection (it reconnects on its own).
        :param listener: called with (connected, the error if not connected)
        """
        self._connection_listeners.append(listener)

    def remove_connection_listener(self, listener: Callable[[bool, Optional[Exception]], None]):
        self._connection_listeners.remove(listener)

    def _notify_connection(self, connected: bool, error: Optional[Exception]):
        for listener in list(self._connection_listeners):
            listener(connected, error)

    def _create_mqtt_client(self) -> Client:
        return Client(
            hostname=self._host,
            port=self._port,
            username=self._mqtt_user,
            password=self._mqtt_password,
            identifier=f"{self._mqtt_client_id}-{uuid.uuid4()}",
        )

    async def _start_mqtt_client_task(self):
        self._mqtt_client_task = asyncio.ensure_future(self._mqtt_client_task_function())

    async def _stop_mqtt_client_task(self):
        if self._mqtt_client_task is not None:
            self._mqtt_client_task.cancel()
            self._mqtt_client_task = None
            self._subscribed.clear()

    async def _mqtt_client_task_function(self):
        while True:
            try:
                async with self._create_mqtt_client() as client:
                    self.__mqtt_client = client
                    try:
                        await client.subscribe("hasp/#")
                        self._subscribed.set()
                        self._notify_connection(True, None)
                        async for message in client.messages:
                            await self._handle_message(message)
                    finally:
                        self._subscribed.clear()
                        self.__mqtt_client = None
            except asyncio.CancelledError:
                break
            except Exception as ex:
                self._notify_connection(False, ex)
                _LOGGER.warning(f"Error: {ex}; Reconnecting in {self._reconnect_interval_seconds} seconds ...")
                await asyncio.sleep(self._reconnect_interval_seconds)

    async def _handle_message(self, message: Message):
        # convert topic to string to avoid exposing the aiomqtt.Topic class to the caller
        topic = str(message.topic)
        for callback in self._callbacks_for(message):
            try:
                await callback(topic, message.payload)
            except Exception:
                # one broken callback must not drop the connection the others depend on
                _LOGGER.exception(f"Error in the callback for {topic}")

    def _callbacks_for(self, message: Message) -> List[Callable[[str, bytes], Awaitable[None]]]:
        """
        The callbacks subscribed to the topic of the message, as a new list: a callback awaited while handling it can let
        other tasks subscribe or cancel (e.g. a request awaiting its answer), and a changed dict would stop the iteration
        with a RuntimeError, which drops the connection.
        """
        return [callback
                for subscribed_topic, callbacks in self._callbacks.items() if message.topic.matches(subscribed_topic)
                for callback in callbacks]
