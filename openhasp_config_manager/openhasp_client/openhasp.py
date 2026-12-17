import asyncio
import logging
from typing import AsyncIterator, Dict, List, Any, Callable, Tuple, Optional, Awaitable

import orjson

from openhasp_config_manager.openhasp_client.image_processor import ImageFit, OpenHaspImageProcessor
from openhasp_config_manager.openhasp_client.logs import LogItem, follow_logs
from openhasp_config_manager.openhasp_client.model.configuration.gui_config import GuiConfig
from openhasp_config_manager.openhasp_client.model.configuration.hasp_config import HaspConfig
from openhasp_config_manager.openhasp_client.model.configuration.http_config import HttpConfig
from openhasp_config_manager.openhasp_client.model.configuration.mqtt_config import MqttConfig
from openhasp_config_manager.openhasp_client.model.device import Device
from openhasp_config_manager.openhasp_client.mqtt_client import MqttClient
from openhasp_config_manager.openhasp_client.telnet_client import OpenHaspTelnetClient
from openhasp_config_manager.openhasp_client.webservice_client import WebserviceClient


# how long a plate may take to restart, and how often it is asked whether it is back
RESTART_TIMEOUT_SECONDS = 60
RESTART_POLL_SECONDS = 1


class OpenHaspClient:
    LOGGER = logging.getLogger(__name__)

    def __init__(self, device: Device):
        """
        :param device: the device this client can communicate with
        """
        self._device = device

        self._image_processor = OpenHaspImageProcessor()

        self._webservice_client = WebserviceClient(
            url=device.config.openhasp_config_manager.device.ip,
            username=self._device.config.http.user,
            password=self._device.config.http.password,
        )

        self._mqtt_client = MqttClient(
            host=device.config.mqtt.host,
            port=device.config.mqtt.port,
            mqtt_user=device.config.mqtt.user,
            mqtt_password=device.config.mqtt.password,
        )

        self._telnet_client = OpenHaspTelnetClient(
            host=device.config.openhasp_config_manager.device.ip,
            port=device.config.telnet.port,
            baudrate=device.config.debug.baud,
            user=device.config.http.user,
            password=device.config.http.password,
        )

    async def set_text(self, obj: str, text: str):
        """
        Set the text of an object
        :param obj: the object to set the text for
        :param text: the text to set
        """
        await self.set_object_properties(obj, {"text": text})

    async def set_image(
        self,
        obj: str,
        image,
        access_host: str = None,
        listen_host: str = "0.0.0.0",
        listen_port: int = 0,
        access_port: int = None,
        timeout: int = 10,
        size: Tuple[int | None, int | None] = (None, None),
        fitscreen: bool = False,
        image_server=None,
        fit: ImageFit = ImageFit.COVER,
    ):
        """
        Sets the image of an object.
        If the image is a URL, it will be fetched first.
        The image will then be converted to RGB565 and
        served by a webserver for the plate to fetch it.

        :param obj: the object to set the image for
        :param image: the image to set, can be a URL or anything that can be opened by PIL.Image.open, f.ex. a file path
        :param access_host: the address at which the device this webserver is running on is accessible to the plate (required if image_server is None)
        :param access_port: the port to bind the webserver to, defaults to 0 (random free port)
        :param listen_host: the address to bind the webserver to
        :param timeout: the timeout in seconds to wait for the image to be fetched by the plate
        :param size: the size of the image
        :param fitscreen: if True, the image will be resized to fit the screen
        :param image_server: optional persistent ImageServer instance to use instead of creating a temporary one
        :param fit: how the image is made `size`, if the aspect ratios differ
        """
        if image_server is None and access_host is None:
            raise ValueError("Either image_server or access_host must be provided")
        if access_port is None:
            access_port = listen_port

        import tempfile
        import os
        from openhasp_config_manager.openhasp_client.image_server import ImageServer

        fd, temp_path = tempfile.mkstemp(suffix=".bin")
        os.close(fd)

        try:
            with open(temp_path, "wb") as f:
                await self._image_processor.image_to_rgb565(
                    in_image=image,
                    out_image=f,
                    size=size,
                    fitscreen=fitscreen,
                    fit=fit,
                )

            if image_server is not None:
                # Persistent mode
                future = asyncio.Future()
                access_url = image_server.register_image(temp_path, delete_on_serve=True, future=future)

                # set the object properties to point to the image url, the plate will download the image immediately
                await self.set_object_properties(
                    obj=obj,
                    properties={"src": access_url},
                )

                try:
                    await asyncio.wait_for(future, timeout)
                except asyncio.TimeoutError:
                    self.LOGGER.debug("Timeout reached waiting for plate to fetch image. Continuing.")
            else:
                # Legacy / CLI mode: Create a temporary server
                server = ImageServer(
                    listen_host=listen_host, listen_port=listen_port, access_host=access_host, access_port=access_port
                )
                await server.start()

                future = asyncio.Future()
                access_url = server.register_image(temp_path, delete_on_serve=True, future=future)

                # set the object properties to point to the image url, the plate will download the image immediately
                await self.set_object_properties(
                    obj=obj,
                    properties={"src": access_url},
                )

                try:
                    await asyncio.wait_for(future, timeout)
                except asyncio.TimeoutError:
                    self.LOGGER.warning(f"Timeout reached after {timeout} seconds. Server stopped.")
                finally:
                    await server.stop()
        except Exception:
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise

    async def set_object_properties(self, obj: str, properties: Dict[str, Any]):
        """
        Set the property state of on object
        :param obj: object to set a state for
        :param properties: properties to set
        """
        for prop, value in properties.items():
            keyword = f"{obj}.{prop}"
            # intentionally do not set the keyword parameter,
            # to avoid empty values being interpreted as a
            # "get the current value" request.
            await self.command(
                params=f"{keyword}={value}",
            )

    async def get_object_property(self, obj: str, prop: str, timeout: float = 1.0) -> Optional[Any]:
        """
        Get the value of an object property.
        Note that this function will subscribe to the corresponding MQTT topic and wait for the device to publish the current value.
        :param obj: the object to get the property for
        :param prop: the keyword of the property to get
        :param timeout: the timeout in seconds to wait for the device to respond
        :return: the current value of the property
        """
        command_keyword = f"{obj}.{prop}"
        # the plate publishes every property of an object on the same topic: a late reply to an earlier request
        # (e.g. one that timed out) must not be taken for this one
        raw_state = await self.get_state(
            command=command_keyword,
            state=obj,
            timeout=timeout,
            accept=lambda data: isinstance(data, dict) and prop in data,
        )
        return raw_state[prop] if isinstance(raw_state, dict) and prop in raw_state else raw_state

    async def get_command_state(self, command: str, prop: Optional[str] = None, timeout: float = 1.0) -> Optional[Any]:
        """
        Get the current state of a command.
        Note that this function will subscribe to the corresponding MQTT topic and wait for the device to publish the current value.
        :param command: the command to get the state for
        :param prop: (optional) the specific property to get from the command state, if the command state is a dict
        :param timeout: the timeout in seconds to wait for the device to respond
        :return: the current value of the command
        """
        raw_state = await self.get_state(command=command, timeout=timeout)
        return raw_state[prop] if isinstance(raw_state, dict) and prop in raw_state else raw_state

    async def get_state(
        self,
        command: str,
        state: str = None,
        timeout: float = 1.0,
        accept: Optional[Callable[[Any], bool]] = None,
    ) -> Optional[Any]:
        """
        Get the value of an object property.
        Note that this function will subscribe to the corresponding MQTT topic and wait for the device to publish the current value.
        :param command: the command to get the state for, can be an object property command like "p1b2.text" or a general command like "backlight",
        :param state: (optional) the state keyword to get the value for, defaults to the value of the `command` parameter e.g. "backlight" for "backlight" command (because the state topic is the same as the command keyword), but can be set to a different value for commands where the state topic differs from the command keyword, e.g. "p1b2" for "p1b2.text" command (because the state topic is "p1b2" and not "p1b2.text")
        :param timeout: the timeout in seconds to wait for the device to respond
        :param accept: (optional) whether a received payload (parsed like the result) is the answer; other payloads on the
            state topic are ignored
        :return: the current value of the property
        """
        if state is None:
            state = command

        command_keyword = command
        listen_path = f"state/{state}"
        future = asyncio.get_event_loop().create_future()

        async def _callback(event_topic: str, event_payload: bytes):
            if future.done():
                return
            try:
                # OpenHASP state payloads are usually JSON: {"text": "12345", "val": 10, ...}
                data = orjson.loads(event_payload)
            except Exception:
                # If it's not JSON, just return the raw payload
                data = event_payload.decode("utf-8")
            if accept is None or accept(data):
                future.set_result(data)

        await self.listen_event(
            path=listen_path,
            callback=_callback,
        )

        async def _request():
            # the plate answers at once: the answer would be lost if the subscription weren't active yet
            await self._mqtt_client.wait_until_subscribed()
            await self.command(keyword=command_keyword)
            return await future

        try:
            return await asyncio.wait_for(_request(), timeout=timeout)
        except asyncio.TimeoutError:
            self.LOGGER.warning(f"Timeout: Device did not respond to {listen_path} within {timeout}s")
            return None
        finally:
            # one callback per request: without this, every request would leave its callback behind
            await self.cancel_callback(callback=_callback)

    async def set_idle_state(self, state: str):
        """
        Forces the given idle state
        :param state: one of "off", "short", "long"
        """
        return await self.command(
            keyword="idle",
            params=state,
        )

    async def set_backlight(self, state: bool = None, brightness: int = None):
        """
        Sets the backlight state and brightness
        :param state: (optional)True to turn on, False to turn off
        :param brightness: (optional) the brightness level in 0..255
        """
        params = {
            "state": state,
            "brightness": brightness,
        }
        # remove None values
        params = {k: v for k, v in params.items() if v is not None}
        if not params:
            raise ValueError("At least one of 'state' or 'brightness' must be set")

        return await self.command(
            keyword="backlight",
            params=params,
        )

    async def get_backlight(self) -> Dict[str, Any]:
        """
        Gets the current backlight state and brightness
        :return: a dict containing the current backlight state and brightness
        """
        return await self.get_command_state(command="backlight")

    async def wakeup(self):
        """
        Wakes up the display
        """
        return await self.set_idle_state(state="off")

    async def set_page(self, index: int):
        """
        Set the current page
        :param index: the index of the page to set
        """
        return await self.command(keyword="page", params=f"{index}")

    async def next_page(self):
        """
        Set the next page
        """
        return await self.command(keyword="page", params="next")

    async def previous_page(self):
        """
        Set the previous page
        """
        return await self.command(keyword="page", params="prev")

    async def clear_current_page(self):
        """
        Clear the current page
        """
        return await self.command(
            keyword="clearpage",
        )

    async def clear_page(self, page: int):
        """
        Clear the given page
        :param page: the page index to clear
        """
        return await self.command(keyword="clearpage", params=page)

    async def clear_all_pages(self):
        """
        Clear all pages
        """
        return await self.command(keyword="clearpage", params="all")

    async def restore_from_files(self):
        """
        Rebuild all pages from the files on the plate, like the plate does when it starts, without restarting it:
        clear all pages, load the startup layout (the `pages` file of the hasp config of the plate, which a deployment doesn't
        change), show its start page, then run `boot.cmd` and `online.cmd`. Files that are not on the plate are skipped.
        Values sent to the plate at runtime (e.g. by Home Assistant) are lost until they are sent again.
        """
        files = await self.get_files()
        hasp = await self.get_hasp_config()
        await self.clear_all_pages()
        if hasp.pages_file is not None and hasp.pages_file in files:
            await self.command(keyword="run", params=f"/{hasp.pages_file}")
        if hasp.startpage is not None:
            await self.set_page(hasp.startpage)
        for script in ["boot.cmd", "online.cmd"]:
            if script in files:
                await self.command(keyword="run", params=f"/{script}")

    async def set_hidden(self, obj: str, hidden: bool):
        """
        Set the "hidden" property of an object
        :param obj: the object to set the property for
        :param hidden: True to hide the object, False to show it
        """
        return await self.set_object_properties(
            obj=obj,
            properties={
                "hidden": "1" if hidden else "0",
            },
        )

    async def listen_state(self, obj: str, callback: Callable[[str, bytes], Awaitable[None]]):
        """
        Listen to OpenHASP state events
        :param obj: object to listen to
        :param callback: callback to call when a matching event is received
        """

        async def _callback(event_topic: str, event_payload: bytes):
            await callback(event_topic, event_payload)

        await self.listen_event(
            path=f"state/{obj}",
            callback=_callback,
        )

    async def listen_event(self, path: str, callback: Callable[[str, bytes], Awaitable[None]]):
        """
        Listen to OpenHASP events related to this device
        :param path: MQTT subpath to listen to
        :param callback: callback to call when a matching event is received
        """
        topic = f"hasp/{self._device.config.mqtt.name}/{path}"
        await self._mqtt_client.subscribe(topic, callback)

    def add_connection_listener(self, listener: Callable[[bool, Optional[Exception]], None]):
        """
        Get notified when the connection used by listen_event (and listen_state) connects to the MQTT broker,
        or fails to connect or loses the connection.
        :param listener: called with (connected, the error if not connected)
        """
        self._mqtt_client.add_connection_listener(listener)

    def remove_connection_listener(self, listener: Callable[[bool, Optional[Exception]], None]):
        self._mqtt_client.remove_connection_listener(listener)

    async def cancel_callback(self, callback: Callable = None):
        """
        Cancel a callback which was previously registered, f.ex. via listen_event (or listen_state)
        :param callback: the specific callback to cancel
        """
        await self._mqtt_client.cancel_callback(callback=callback)

    async def command(self, keyword: str = None, params: Any = None):
        """
        Execute a command on a device
        See: https://www.openhasp.com/0.7.0/commands/mqtt/#issuing-commands

        :param keyword: (optional) keyword of the command
        :param params: parameters for the command
        """
        topic = f"hasp/{self._device.config.mqtt.name}/command"
        if keyword is not None:
            topic += f"/{keyword}"
        await self._mqtt_client.publish(topic=topic, payload=params)

    async def jsonl(self, jsonl: str | dict):
        """
        Send a JSONL string to the device.
        See: https://www.openhasp.com/0.7.0/commands/?h=jsonl#jsonl
        :param jsonl: the JSONL string (or object) to send
        """
        await self.command(keyword="jsonl", params=jsonl)

    async def clear_object(self, obj: str):
        """
        Delete the children from the object on the device.
        See: https://www.openhasp.com/0.7.0/design/objects/#common-methods
        :param obj: the object to clear, f.ex. "p1b2"
        """
        await self.command(keyword=f"{obj}.clear")

    async def clear_object_id(self, page: int, obj: int):
        """
        Delete the children from the object on a specific page.
        See: https://www.openhasp.com/0.7.0/design/objects/#common-methods
        :param page: the page index
        :param obj: the object index
        """
        object_id = self.compute_object_id(page, obj)
        await self.clear_object(object_id)

    async def delete_object(self, obj: str):
        """
        Delete the object and its children from the page.
        See: https://www.openhasp.com/0.7.0/design/objects/#common-methods
        :param obj: the object to delete, f.ex. "p1b2"
        """
        await self.command(keyword=f"{obj}.delete")

    async def delete_object_id(self, page: int, obj: int):
        """
        Delete the object and its children from the page.
        See: https://www.openhasp.com/0.7.0/design/objects/#common-methods
        :param page: the page index
        :param obj: the object index
        """
        object_id = self.compute_object_id(page, obj)
        await self.delete_object(object_id)

    async def bring_object_to_front(self, obj: str):
        """
        Bring an object to the front of the page.
        See: https://www.openhasp.com/0.7.0/design/objects/#common-methods
        :param obj: the object to bring to the front, f.ex. "p1b2"
        """
        await self.command(keyword=f"{obj}.to_front")

    async def bring_object_to_front_id(self, page: int, obj: int):
        """
        Bring an object to the front of a specific page.
        See: https://www.openhasp.com/0.7.0/design/objects/#common-methods
        :param page: the page index
        :param obj: the object index
        """
        object_id = self.compute_object_id(page, obj)
        await self.bring_object_to_front(object_id)

    async def bring_object_to_back(self, obj: str):
        """
        Bring an object to the back of the page.
        See: https://www.openhasp.com/0.7.0/design/objects/#common-methods
        :param obj: the object to bring to the back, f.ex. "p1b2"
        """
        await self.command(keyword=f"{obj}.to_back")

    async def bring_object_to_back_id(self, page: int, obj: int):
        """
        Bring an object to the back of a specific page.
        See: https://www.openhasp.com/0.7.0/design/objects/#common-methods
        :param page: the page index
        :param obj: the object index
        """
        object_id = self.compute_object_id(page, obj)
        await self.bring_object_to_back(object_id)

    async def get_files(self) -> List[str]:
        """
        Retrieve a list of all file on the device
        :return: a list of all files on the device
        """
        return await self._webservice_client.get_files()

    async def get_file_content(self, file_name: str) -> Optional[bytes]:
        return await self._webservice_client.get_file_content(file_name)

    async def delete_file(self, file_name: str):
        """
        Delete a file on the device
        :param file_name: the name of the file
        :raises FileInUseError: if the plate uses the file, e.g. a TrueType font of an object (the command `clearfont` would release
            the fonts, but it crashes the plate)
        """
        await self._webservice_client.delete_file(file_name)

    async def reboot(self):
        """
        Request a reboot
        """
        await self._webservice_client.reboot()

    async def wait_for_restart(self, timeout: float = RESTART_TIMEOUT_SECONDS) -> bool:
        """
        Wait until the plate restarted after `reboot`: until its web server went away and answers again.
        :return: whether it answers again within the timeout
        """
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        offline = False
        while loop.time() < deadline:
            try:
                await self.get_files()
                if offline:
                    return True
            except Exception:
                # gone, or still starting (e.g. an empty answer)
                offline = True
            await asyncio.sleep(RESTART_POLL_SECONDS)
        return False

    async def get_hasp_config(self) -> HaspConfig:
        """
        Get the "HASP" configuration of the plate (a deployment doesn't send it, so it can differ from the local `config.json`)
        :return: the configuration
        """
        return await self._webservice_client.get_hasp_config()

    async def set_hasp_config(self, config: HaspConfig):
        """
        Set the "HASP" configuration
        :param config: the configuration to set
        """
        await self._webservice_client.set_hasp_config(config)

    async def get_http_config(self) -> HttpConfig:
        """
        Get the HTTP configuration
        :return: the HTTP configuration
        """
        return await self._webservice_client.get_http_config()

    async def set_http_config(self, config: HttpConfig):
        """
        Set the HTTP configuration
        :param config: the configuration to set
        """
        await self._webservice_client.set_http_config(config)

    async def get_mqtt_config(self) -> MqttConfig:
        return await self._webservice_client.get_mqtt_config()

    async def set_mqtt_config(self, config: MqttConfig):
        """
        Set the MQTT configuration
        :param config: the configuration to set
        :return:
        """
        await self._webservice_client.set_mqtt_config(config)

    async def get_gui_config(self) -> GuiConfig:
        """
        Get the GUI configuration
        :return: the GUI configuration
        """
        return await self._webservice_client.get_gui_config()

    async def set_gui_config(self, config: GuiConfig):
        """
        Set the GUI configuration
        :param config: the configuration to set
        :return:
        """
        await self._webservice_client.set_gui_config(config)

    async def upload_files(self, files: Dict[str, bytes]):
        """
        Upload a collection of files
        :param files: "target file name"->"file content" mapping
        """
        await self._webservice_client.upload_files(files)

    async def upload_file(self, name: str, content: bytes):
        """
        Upload a single file
        :param name: the target name of the file on the device
        :param content: the file content
        """
        self.LOGGER.info(f"Uploading '{name}'...")
        await self._webservice_client.upload_file(name, content)

    async def take_screenshot(self) -> bytes:
        """
        Requests a screenshot from the device.
        :return:
        """
        return await self._webservice_client.take_screenshot()

    async def shell(self):
        await self._telnet_client.shell()

    async def apply_gui_settings(self, settings: Dict[str, int]):
        """
        Apply GUI settings (e.g. `idle1`) to the running plate with the `config/gui` command, which doesn't change what is saved on the
        plate and doesn't need a restart. Only some settings can be used like this, see `uploader.LIVE_GUI_SETTINGS`.
        """
        await self.command(keyword="config/gui", params=orjson.dumps(settings).decode())

    async def set_ansi_colors(self, enabled: bool):
        """
        Turns the colors of the log lines (`debug.ansi`) on or off, which is how the plate tells the level of a log line. Takes effect at once.
        See: https://www.openhasp.com/0.7.0/commands/mqtt/#configuration
        """
        await self.command(keyword="config/debug", params=orjson.dumps({"ansi": int(enabled)}).decode())

    def follow_logs(self, reconnect: bool = True) -> AsyncIterator[LogItem]:
        """
        Streams the log of the plate (over its telnet server, which only allows one connection at a time).
        :param reconnect: connect again when the connection is lost or can't be made, see `logs.follow_logs`
        """
        return follow_logs(self._telnet_client.log_connection, reconnect=reconnect)

    @staticmethod
    def compute_object_id(page: int, obj: int) -> str:
        """
        Creates an object ID for a given page and object index.
        :param page: the page index
        :param obj: the object index
        :return: the object ID in the format "p{page}b{obj}"
        """
        return f"p{page}b{obj}" if page >= 0 else obj
