from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QScrollArea, QToolTip, QVBoxLayout, QWidget)


def label(text, role=None):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    if role:
        item.setProperty("role", role)
    return item


def card():
    frame = QFrame()
    frame.setObjectName("surface")
    return frame


def scroll(widget):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setWidget(widget)
    return area


def missing_texture(cell):
    """One seamless repeat of the black and violet missing-texture pattern."""
    tile = QPixmap(2 * cell, 2 * cell)
    tile.fill(QColor("#100b16"))
    painter = QPainter(tile)
    violet = QColor("#b02cff")
    painter.fillRect(0, 0, cell, cell, violet)
    painter.fillRect(cell, cell, cell, cell, violet)
    painter.end()
    return tile


def section(layout, text):
    row = QWidget()
    title = QHBoxLayout(row)
    title.setContentsMargins(0, 0, 0, 0)
    title.setSpacing(9)
    mark = QLabel()
    mark.setPixmap(missing_texture(5))
    mark.setFixedSize(10, 10)
    title.addWidget(mark)
    title.addWidget(label(text, "section"), 1)
    layout.addWidget(row)


class CampusCover(QFrame):
    def __init__(self):
        super().__init__()
        self.art = QPixmap(str(Path(__file__).parent / "ui_assets" / "vector.jpg"))
        self.checker = missing_texture(26)
        self.setMinimumHeight(232)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 19, 20, 20)
        layout.setSpacing(2)
        layout.addWidget(label("СТУДЕНЧЕСКИЙ ГОРОДОК", "eyebrow"))
        self.title = label("Вектор", "coverTitle")
        layout.addWidget(self.title)
        self.description = label("", "coverInfo")
        layout.addWidget(self.description)
        layout.addStretch()
        self.start = QPushButton("Написать в ERIS   ↗")
        self.start.setObjectName("send")
        layout.addWidget(self.start, alignment=Qt.AlignmentFlag.AlignLeft)

    def paintEvent(self, event):
        p = QPainter(self)
        r = self.rect()
        p.fillRect(r, QColor("#211825"))
        if not self.art.isNull():
            # Crop around the architecture on the right, at every window size.
            scaled = self.art.scaled(r.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                     Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap((r.width()-scaled.width())//2, (r.height()-scaled.height())//2, scaled)
        fade = QLinearGradient(0, 0, r.width(), 0)
        fade.setColorAt(0, QColor(17, 15, 23, 249))
        fade.setColorAt(.32, QColor(20, 14, 29, 215))
        fade.setColorAt(.72, QColor(23, 15, 33, 20))
        p.fillRect(r, fade)
        # A stepped portion of the facade loses its texture. Keep the text area clear.
        cell = self.checker.width() // 2
        columns_by_row = (8, 8, 7, 5, 6, 4, 3, 5, 4)
        for row, y in enumerate(range(0, r.height(), cell)):
            columns = min(columns_by_row[row % len(columns_by_row)], r.width() // (3 * cell))
            left = r.width() - columns * cell
            strip = QRect(left, y, columns * cell, cell)
            offset = QPoint((columns % 2) * cell, (row % 2) * cell)
            p.drawTiledPixmap(strip, self.checker, offset)
        p.setPen(QColor("#705977"))
        p.drawRect(r.adjusted(0, 0, -1, -1))
        p.end()


class InfoRow(QFrame):
    def __init__(self, title, detail, copy=None):
        super().__init__()
        self.setObjectName("infoRow")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        text = QVBoxLayout()
        text.setSpacing(3)
        text.addWidget(label(title, "rowTitle"))
        desc = label(detail, "caption")
        desc.setWordWrap(True)
        desc.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        text.addWidget(desc)
        layout.addLayout(text, 1)
        if copy:
            btn = QPushButton(str(copy))
            btn.setAccessibleName(f"Скопировать: {copy}")
            btn.setToolTip("Скопировать в буфер обмена")
            def copy_value():
                QApplication.clipboard().setText(str(copy))
                btn.setToolTip("Скопировано")
                QToolTip.showText(btn.mapToGlobal(btn.rect().bottomLeft()), "Скопировано", btn)
            btn.clicked.connect(copy_value)
            layout.addWidget(btn)


class ServiceTile(QPushButton):
    def __init__(self, title, subtitle):
        super().__init__()
        self.setObjectName("serviceTile")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(title)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 13, 14, 12)
        top = QHBoxLayout()
        name = label(title, "rowTitle")
        name.setWordWrap(True)
        top.addWidget(name, 1)
        top.addWidget(label("↗", "accent"))
        layout.addLayout(top)
        description = label(subtitle, "caption")
        description.setWordWrap(True)
        layout.addWidget(description)
        for child in self.findChildren(QLabel):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setMinimumHeight(84)


def nav_icon(index):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QIcon, QPen, QPolygonF
    pix = QPixmap(40, 40)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(2, 2)
    p.setPen(QPen(QColor("#c4aad3"), 1.4, Qt.PenStyle.SolidLine,
                  Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    paths = {
        3: [[(2,9),(10,3),(18,9)],[(4,9),(4,17),(16,17),(16,9)],[(8,17),(8,12),(12,12),(12,17)]],
        0: [[(3,3),(17,3),(17,13),(9,13),(5,17),(5,13),(3,13),(3,3)],[(7,7),(13,7)]],
        4: [[(3,4),(7,4),(10,6),(13,4),(17,4),(17,15),(13,15),(10,17),(7,15),(3,15),(3,4)],[(10,6),(10,17)]],
        5: [[(4,3),(16,3),(16,17),(4,17),(4,3)],[(7,7),(13,7)],[(7,11),(11,11)]],
        1: [[(3,3),(3,17),(17,17)],[(7,13),(7,9)],[(11,13),(11,5)],[(15,13),(15,8)]],
        7: [[(8,3),(12,3),(13,5),(12,9),(8,9),(7,5),(8,3)],[(3,17),(4,13),(7,11),(13,11),(16,13),(17,17)]],
        8: [[(4,2),(14,2),(17,5),(17,17),(4,17),(4,2)],[(7,10),(9,12),(14,7)]],
        6: [[(3,4),(17,4),(17,16),(3,16),(3,4)],[(6,8),(14,8)],[(6,12),(12,12)]],
        2: [[(2,4),(18,4),(18,14),(2,14),(2,4)],[(10,14),(10,17)],[(6,17),(14,17)]],
    }
    for line in paths[index]:
        p.drawPolyline(QPolygonF([QPointF(x,y) for x,y in line]))
    p.end()
    return QIcon(pix)
