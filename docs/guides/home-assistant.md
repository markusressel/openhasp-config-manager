# Home Assistant and AppDaemon

A plate reports touches and state changes over MQTT, and takes commands the same way. The usual way to connect it to
Home Assistant is the [openHASP custom component](https://github.com/HASwitchPlate/openHASP-custom-component). It works,
but it has limits for larger setups:

- Most changes of its configuration need a restart of Home Assistant, or at least a reload.
- It is built around service calls, which make complex logic hard to write.
- With [AppDaemon](https://github.com/AppDaemon/appdaemon), it needs a lot of boilerplate code.

This page shows two ways around these limits.

## Option A: the OpenHaspClient in AppDaemon

openhasp-config-manager contains `OpenHaspClient`, a Python client that connects to the MQTT broker of a plate itself.
It doesn't need Home Assistant's MQTT integration at all, so it also works in any other Python program. See
[Using it from Python](python.md#the-api-client).

To use it in AppDaemon, add the package to the `requirements.txt` in your AppDaemon folder. The AppDaemon Docker
container installs it from PyPI when it starts:

```text
openhasp-config-manager
```

Then import the client in your app:

```python
from openhasp_config_manager.openhasp_client.openhasp import OpenHaspClient
```

AppDaemon itself is not a dependency of the package, and AppDaemon pins older versions of some libraries, so install
the package into AppDaemon's environment rather than the other way around.

`openhasp_config_manager.ad` has more for AppDaemon: `OpenHaspController`, a class that manages the state of a plate,
sends commands and listens to its events. Its
[README](https://github.com/markusressel/openhasp-config-manager/blob/main/openhasp_config_manager/ad/README.md) has
examples.

## Option B: an MQTT-to-event bridge

Instead of the custom component, an automation can turn every MQTT message of the plates into a Home Assistant
**event**. Any automation or AppDaemon app can listen to these events, and a change of their logic needs no restart of
Home Assistant.

The automation below sends the event `custom.openhasp.mqtt_event` for each message on the topic `hasp/#`, with the topic
and the payload of the message. Its `queued` mode with a high `max` makes sure that no button press is lost when many
messages come at once:

```yaml
alias: OpenHASP MQTT to Event Bridge
description: "Sends an event for each message received on the hasp/# topic, which can then be consumed by other automations or appdaemon."
trigger:
  - platform: mqtt
    topic: hasp/#
action:
  - event: custom.openhasp.mqtt_event
    event_data:
      topic: "{{ trigger.topic }}"
      payload: "{{ trigger.payload }}"
mode: queued
max: 10000
```

Add it to Home Assistant under *Settings > Automations & scenes*, in its YAML editor.
