"""
Images of the plate, for tools that can't look at the GUI (e.g. an LLM that edits the config files): the GUI writes the
page of each open device next to its state file (`PlateView.render`), and the `preview` command renders pages of the files
on disk (`render_pages`).
"""
from typing import Dict, Iterable, Optional

from PyQt6.QtCore import QBuffer, QIODevice
from PyQt6.QtGui import QColor, QImage, QPainter

from openhasp_config_manager.gui.domain.draft.page_objects import get_navigable_page_indices, get_page_objects
from openhasp_config_manager.gui.domain.draft.session import PlateSession
from openhasp_config_manager.gui.plate.host import PlateHost
from openhasp_config_manager.openhasp_client.model.device import Device


def render_plate(host: PlateHost, scale: float = 1) -> QImage:
    """
    :param scale: the size of the image, 1 is the native resolution of the plate
    :return: the objects of the plate, in its resolution times `scale`
    """
    plate = host.plate
    image = QImage(round(plate.width() * scale), round(plate.height() * scale), QImage.Format.Format_RGB32)
    image.fill(QColor("black"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.scale(scale, scale)
    host.scene().render(painter, plate, plate)
    painter.end()
    return image


def png_bytes(image: QImage) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


def render_pages(
    session: PlateSession, device: Device, pages: Optional[Iterable[int]] = None, scale: float = 1
) -> Dict[int, QImage]:
    """
    :param session: the draft of the device, loaded
    :param pages: the pages to render, all pages with objects by default
    :param scale: see `render_plate`
    :return: page -> the plate showing it, like the preview does in Interact mode
    """
    host = PlateHost()
    host.set_device(device)
    objects = session.working_objects
    host.set_group_objects(lambda: [obj for component in objects.values() for obj in component])
    result = {}
    for page in get_navigable_page_indices(objects) if pages is None else pages:
        host.set_objects(get_page_objects(objects, index=page))
        result[page] = render_plate(host, scale)
    host.deleteLater()
    return result
