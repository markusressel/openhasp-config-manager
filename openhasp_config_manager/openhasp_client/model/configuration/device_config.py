from dataclasses import dataclass

from openhasp_config_manager.const import FONT_CHARSET_KEY, MAX_FILE_NAME_LENGTH_KEY, PLATE_FILE_NAME_MAX
from openhasp_config_manager.openhasp_client.model.configuration.screen_config import ScreenConfig


@dataclass
class DeviceConfig:
    ip: str
    screen: ScreenConfig
    # the longest file name the plate accepts (the flattened path), lower than the default on e.g. an ESP8266
    max_file_name_length: int = PLATE_FILE_NAME_MAX
    # the character set the firmware of the plate is built for, which decides the characters of its fonts (`plate_glyphs.py`)
    font_charset: str = "latin1"


def max_file_name_length(section: dict) -> int:
    """
    :param section: the `openhasp_config_manager` section of a device's config.json
    :return: the longest file name the plate accepts: `device.max_file_name_length`, `PLATE_FILE_NAME_MAX` if it isn't set
    :raises ValueError: if it is set to something else than a positive whole number
    """
    value = section.get("device", {}).get(MAX_FILE_NAME_LENGTH_KEY, PLATE_FILE_NAME_MAX)
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(
            f"openhasp_config_manager.device.{MAX_FILE_NAME_LENGTH_KEY} must be a positive whole number, not {value!r}"
        )
    return value


def font_charset(section: dict) -> str:
    """
    :param section: the `openhasp_config_manager` section of a device's config.json
    :return: the character set the firmware of the plate is built for: `device.font_charset`, latin1 if it isn't set
    :raises ValueError: if the characters of the fonts of that character set are not known
    """
    from openhasp_config_manager.plate_glyphs import DEFAULT_FONT_CHARSET, check_charset

    try:
        return check_charset(section.get("device", {}).get(FONT_CHARSET_KEY, DEFAULT_FONT_CHARSET))
    except ValueError as ex:
        raise ValueError(f"openhasp_config_manager.device.{ex}") from None
