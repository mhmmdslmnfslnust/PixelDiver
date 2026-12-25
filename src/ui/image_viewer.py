from PIL.ImageQt import ImageQt

from PySide6.QtCore import Qt, QPoint, QRectF
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QWidget

MIN_ZOOM = 1.0
MAX_ZOOM = 20.0
ZOOM_STEP = 1.15


class ImageViewer(QWidget):
    """
    Displays an image, fit to the widget by default. Scroll to zoom in
    (useful for checking individual pixels when tracing by hand), drag
    to pan once zoomed in, and double-click to reset.
    """

    def __init__(self, placeholder=""):
        super().__init__()

        self.placeholder = placeholder

        self._pixmap = None
        self._zoom = 1.0
        self._pan = QPoint(0, 0)

        self._dragging = False
        self._drag_start = QPoint()
        self._pan_start = QPoint()

        self.setMinimumSize(400, 400)
        self.setMouseTracking(True)

        self.setToolTip(
            "Scroll to zoom, drag to pan, double-click to reset."
        )

    ####################################################

    def set_image(self, filename):

        self._pixmap = QPixmap(filename)
        self._reset_view()
        self.update()

    ####################################################

    def set_pil_image(self, image):

        qt_image = ImageQt(image)

        self._pixmap = QPixmap.fromImage(qt_image)
        self._reset_view()
        self.update()

    ####################################################

    def clear_image(self):

        self._pixmap = None
        self._reset_view()
        self.update()

    ####################################################

    def _reset_view(self):

        self._zoom = 1.0
        self._pan = QPoint(0, 0)

    ####################################################

    def _base_scale(self):
        """The fit-to-widget scale, before the user's zoom is applied."""

        if self._pixmap is None or self._pixmap.isNull():
            return 1.0

        if self._pixmap.width() == 0 or self._pixmap.height() == 0:
            return 1.0

        return min(
            self.width() / self._pixmap.width(),
            self.height() / self._pixmap.height(),
        )

    ####################################################
    # Interaction
    ####################################################

    def wheelEvent(self, event):

        if self._pixmap is None or self._pixmap.isNull():
            return

        factor = ZOOM_STEP if event.angleDelta().y() > 0 else 1 / ZOOM_STEP

        self._zoom = max(MIN_ZOOM, min(self._zoom * factor, MAX_ZOOM))

        if self._zoom == MIN_ZOOM:
            self._pan = QPoint(0, 0)

        self.update()

    ####################################################

    def mousePressEvent(self, event):

        if event.button() == Qt.LeftButton and self._pixmap is not None:
            self._dragging = True
            self._drag_start = event.position().toPoint()
            self._pan_start = QPoint(self._pan)

    ####################################################

    def mouseMoveEvent(self, event):

        if self._dragging:
            delta = event.position().toPoint() - self._drag_start
            self._pan = self._pan_start + delta
            self.update()

    ####################################################

    def mouseReleaseEvent(self, event):

        self._dragging = False

    ####################################################

    def mouseDoubleClickEvent(self, event):

        self._reset_view()
        self.update()

    ####################################################
    # Painting
    ####################################################

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.fillRect(self.rect(), Qt.white)
        painter.setPen(Qt.gray)
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))

        if self._pixmap is None or self._pixmap.isNull():
            painter.drawText(
                self.rect(), Qt.AlignmentFlag.AlignCenter, self.placeholder
            )
            return

        scale = self._base_scale() * self._zoom

        width = self._pixmap.width() * scale
        height = self._pixmap.height() * scale

        center_x = self.width() / 2 + self._pan.x()
        center_y = self.height() / 2 + self._pan.y()

        target_rect = QRectF(
            center_x - width / 2,
            center_y - height / 2,
            width,
            height,
        )

        # Nearest-neighbor, not smoothed: this is a pixel art tool, soft
        # interpolation would hide the very thing being inspected.
        painter.setRenderHint(QPainter.SmoothPixmapTransform, False)
        painter.drawPixmap(target_rect, self._pixmap, QRectF(self._pixmap.rect()))

    ####################################################

    def resizeEvent(self, event):

        self.update()
        super().resizeEvent(event)
