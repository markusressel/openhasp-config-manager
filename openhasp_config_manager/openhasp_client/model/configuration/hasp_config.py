from dataclasses import dataclass
from typing import Optional


@dataclass
class HaspConfig:
    startpage: int
    startdim: int
    theme: int
    color1: str
    color2: str
    font: str
    pages: str

    @property
    def pages_file(self) -> Optional[str]:
        """
        :return: the name of the file on the plate that `pages` names, e.g. `pages.jsonl` for `L:/pages.jsonl`, `/pages.jsonl` and
            `pages.jsonl`; None if `pages` is empty
        """
        return pages_file_name(self.pages)


def pages_file_name(pages: Optional[str]) -> Optional[str]:
    """
    :param pages: the value of `hasp.pages`, a file on the flash of the plate: `L:/pages.jsonl` (with the drive letter of
        LVGL), `/pages.jsonl` or `pages.jsonl`
    :return: the name of the file, `pages.jsonl`; None if `pages` is empty
    """
    name = (pages or "").strip().removeprefix("L:").lstrip("/")
    return name or None
