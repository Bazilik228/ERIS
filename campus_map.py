"""Drawable campus overview. Building positions are schematic."""
from PySide6.QtCore import QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QHBoxLayout, QWidget

from portal_widgets import missing_texture


class CampusMap(QWidget):
    selected = Signal(str)
    # Front corner, width, height, depth, window columns.
    buildings = {
        "A": [(50, 206, 98, 110, 36, 7)],
        "B": [(246, 216, 112, 65, 44, 8), (358, 198, 60, 53, 29, 4)],
        "C": [(507, 196, 74, 151, 53, 5)],
    }

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(232)
        self.setMouseTracking(True)
        self.setAccessibleName("Схема корпусов Вектора. Для выбора с клавиатуры используйте кнопки под схемой.")
        self.names = {}
        self.current_id = None
        self.hit_areas = []

    def set_selection(self, key):
        self.current_id = key
        self.update()

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.fillRect(self.rect(), QColor("#15101d"))
            scale = min(self.width() / 663, self.height() / 254)
            painter.translate((self.width() - 663 * scale) / 2, (self.height() - 254 * scale) / 2)
            painter.scale(scale, scale)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QColor("#221832"))
            for x in range(-170, 850, 23):
                painter.drawLine(x, 0, x + 170, 254)
                painter.drawLine(x, 0, x - 170, 254)
            painter.setPen(QPen(QColor("#64447c"), 2))
            painter.drawPolyline(QPolygonF([QPointF(x, y) for x, y in
                [(50, 224), (175, 237), (319, 237), (405, 224), (490, 224), (562, 206)]]))
            self.hit_areas = []
            for key, volumes in self.buildings.items():
                if key not in self.names:
                    continue
                chosen = key == self.current_id
                for volume in reversed(volumes):
                    self.draw_volume(painter, volume, chosen, self.names[key]["floors"])
                x, y, w, h, depth, _ = volumes[0]
                self.hit_areas.append((key, QRectF(x, y-h-depth/2, sum(v[2] for v in volumes)+depth, h+depth/2+27)))
                tag = QRectF(x+8, y+7, 85, 23)
                painter.setPen(QColor("#ad79d1" if chosen else "#694f81"))
                painter.setBrush(QColor("#422952" if chosen else "#251a34"))
                painter.drawRoundedRect(tag, 4, 4)
                painter.setPen(QColor("#f0defb"))
                painter.drawText(tag, Qt.AlignmentFlag.AlignCenter, self.names[key]["name"])

    @staticmethod
    def draw_volume(painter, volume, chosen, floors):
        x, y, w, h, depth, columns = volume
        top = y-h
        shift = depth//2
        painter.setPen(QColor("#c597ec" if chosen else "#7b6694"))
        for color, corners in (
            ("#39264b" if chosen else "#241a32",
             [(x+w,y),(x+w+depth,y-shift),(x+w+depth,top-shift),(x+w,top)]),
            ("#695185" if chosen else "#4b395e",
             [(x,top),(x+depth,top-shift),(x+w+depth,top-shift),(x+w,top)]),
            ("#48335d" if chosen else "#2f243f",
             [(x,top),(x+w,top),(x+w,y),(x,y)]),
        ):
            painter.setBrush(QColor(color))
            painter.drawPolygon(QPolygonF([QPointF(u,v) for u,v in corners]))
        for floor in range(floors):
            window_y = top+7+floor*(h-12)/floors
            for column in range(columns):
                window_x = x+7+column*(w-11)/columns
                lit = (column+floor*2)%7 < 2
                color = "#d4a9f5" if chosen and lit else "#9173aa" if lit else "#604f72"
                painter.fillRect(QRectF(window_x, window_y, 5, 3), QColor(color))

    def building_at(self, position):
        scale = min(self.width() / 663, self.height() / 254)
        point = QPointF((position.x()-(self.width()-663*scale)/2)/scale,
                        (position.y()-(self.height()-254*scale)/2)/scale)
        return next((key for key, area in self.hit_areas if area.contains(point)), None)

    def mouseMoveEvent(self, event):
        if self.building_at(event.position()):
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        key = self.building_at(event.position())
        if key and event.button() == Qt.MouseButton.LeftButton:
            self.selected.emit(key)
        super().mousePressEvent(event)


class CampusColumns(QWidget):
    """Stack both panels at small window sizes so all actions stay reachable."""
    def __init__(self, map_panel, detail_panel):
        super().__init__()
        self.columns = QHBoxLayout(self)
        self.columns.setContentsMargins(0, 0, 0, 0)
        self.columns.setSpacing(14)
        self.columns.addWidget(map_panel, 2)
        self.columns.addWidget(detail_panel, 1)
        self.columns.setDirection(QHBoxLayout.Direction.TopToBottom)

    def resizeEvent(self, event):
        self.columns.setDirection(QHBoxLayout.Direction.LeftToRight if event.size().width() >= 790
                                  else QHBoxLayout.Direction.TopToBottom)
        super().resizeEvent(event)


class ReplyTexture(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(39, 48)
        self.tile = missing_texture(12)

    def paintEvent(self, event):
        with QPainter(self) as painter:
            widths = (36, 24, 12, 24)
            for row, width in enumerate(widths):
                painter.drawTiledPixmap(QRect(0, row*12, width, 12), self.tile,
                                        QPointF(0, (row % 2)*12).toPoint())
