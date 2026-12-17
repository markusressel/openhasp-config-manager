from dataclasses import dataclass
from typing import List

from openhasp_config_manager.openhasp_client.model.configuration.debug_config import DebugConfig
from openhasp_config_manager.openhasp_client.model.configuration.gui_config import GuiConfig
from openhasp_config_manager.openhasp_client.model.configuration.hasp_config import HaspConfig
from openhasp_config_manager.openhasp_client.model.configuration.http_config import HttpConfig
from openhasp_config_manager.openhasp_client.model.configuration.mqtt_config import MqttConfig
from openhasp_config_manager.openhasp_client.model.configuration.telnet_config import TelnetConfig
from openhasp_config_manager.openhasp_client.model.configuration.wifi_config import WifiConfig
from openhasp_config_manager.openhasp_client.model.openhasp_config_manager_config import OpenhaspConfigManagerConfig


@dataclass
class Config:
    openhasp_config_manager: OpenhaspConfigManagerConfig
    wifi: WifiConfig
    mqtt: MqttConfig
    http: HttpConfig
    gui: GuiConfig
    hasp: HaspConfig
    debug: DebugConfig
    telnet: TelnetConfig


def is_masked_password(password: str) -> bool:
    """:return: whether a password is the mask openHASP shows instead of it (`********`), e.g. in a downloaded `config.json`"""
    return bool(password) and set(password) == {"*"}


def masked_passwords(config: Config) -> List[str]:
    """
    :return: the keys of `config.json` whose password is masked (`mqtt.pass`, `http.pass`): openhasp-config-manager logs in
        with them, which fails with the mask
    """
    passwords = {"mqtt.pass": config.mqtt.password, "http.pass": config.http.password}
    return [key for key, password in passwords.items() if is_masked_password(password)]


def masked_password_message(key: str) -> str:
    """:return: what to do about a masked password (see `masked_passwords`)"""
    return (
        f"The password '{key}' in config.json is masked (********), as openHASP writes it into a downloaded config.json: "
        f"replace it with the real password"
    )
