import os
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QEvent, QSettings, Qt, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QComboBox,
    QFrame,
    QDialog,
    QMessageBox,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from access import AccessDialog
from journal_panel import JournalPanel
from resident_agent import name_question, resident_message
from main import build_report
from tickets import get_tickets
from campus import CampusPages
from community import CommunityPages
import resident_store as store
from portal_store import STATES, NEXT, advance, snapshot
from portal_widgets import label, missing_texture, nav_icon


CATEGORIES = {
    "question": "Вопрос",
    "request": "Заявка",
    "complaint": "Жалоба",
    "unknown": "Неопознанное обращение",
}
TOPICS = {
    "internet": "Интернет",
    "electricity": "Электрика",
    "plumbing": "Сантехника",
    "appliances": "Бытовая техника",
    "administration": "Администрация",
    "furniture": "Мебель",
    "heating": "Отопление",
    "emergency": "Аварийная ситуация",
    "human_support": "Связь с сотрудником",
    "unknown": "Тема уточняется",
}
EXAMPLES = {
    "Wi-Fi": "Как подключиться к Wi-Fi в общежитии?",
    "Поломка": "На общей кухне течёт кран. Можно вызвать сантехника?",
    "Позвать сотрудника": "Соедините меня с ответственным сотрудником, пожалуйста.",
}
METRICS = (
    "Всего обработано",
    "Передано сотруднику",
    "Вопросы",
    "Заявки",
    "Жалобы",
    "Неопознанные обращения",
)

STYLE = """
QLabel[role="metric"] { font-size: 35px; font-weight: 700; color: #f1e8ff; }
QLabel[role="caption"], QLabel[role="accent"] { font-size: 13px; }
QLabel[role="accent"] { font-weight: 700; }
QLabel#brand { font-weight: 800; }
QScrollArea#chatHistory, QWidget#dialogue { background: transparent; border: 0; }
QLabel#messageBody { color: #f1eafb; }
QPushButton { font-weight: 600; }
QPushButton[nav="true"] { background: transparent; border: 1px solid transparent; text-align: left; }
QPushButton[nav="true"]:hover, QPushButton[nav="true"]:focus { border-color: #796585; }
QLineEdit { padding: 11px 13px; }
QLineEdit:focus { border-color: #d3a9e3; }
QTableWidget { border: 0; selection-background-color: #493451; selection-color: #fff; }
QTableWidget::item { padding: 6px 9px; }
QHeaderView::section { border: 0; padding: 9px; font-size: 13px; font-weight: 700; }
QScrollBar:vertical { width: 8px; background: transparent; margin: 0; }
QScrollBar::handle:vertical { background: #66536e; border-radius: 4px; min-height: 28px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QWidget { font-family: "Segoe UI", "DejaVu Sans", sans-serif; font-size: 14px; color: #eee9ef; }
QMainWindow, QDialog, QWidget#workspace, QScrollArea, QScrollArea > QWidget > QWidget { background: #100e12; }
QScrollArea { border: 0; }
QFrame#rail { background: #19161b; border-right: 1px solid #383039; }
QLabel#brand { font-size: 22px; color: #f9f4f9; }
QLabel[role="heading"] { font-size: 31px; font-weight: 750; color: #f5f0f3; }
QLabel[role="coverTitle"] { font-size: 52px; font-weight: 800; color: #fcf4ff; }
QLabel[role="coverInfo"] { color: #e3d1ea; font-size: 15px; }
QLabel[role="eyebrow"] { color: #cbb0d7; font-size: 10px; font-weight: 750; letter-spacing: 1px; }
QLabel[role="section"] { font-size: 19px; font-weight: 700; }
QLabel[role="rowTitle"] { font-size: 15px; font-weight: 700; }
QLabel[role="description"], QLabel[role="caption"] { color: #c1b6c4; }
QLabel[role="accent"] { color: #d3a9e3; }
QFrame#surface, QFrame#ticketPanel, QFrame#metricCard, QFrame#infoRow {
 background: #1d191f; border: 1px solid #39313c; border-radius: 5px;
}
QFrame#bulletin { background: #261b30; border: 1px solid #63416e; border-left: 4px solid #b02cff; border-radius: 4px; }
QFrame#metricCard[featured="true"] { background: #332539; border-color: #684c73; }
QFrame#bubble { background: #29242c; border: 1px solid #403645; border-radius: 7px; }
QFrame#bubble[author="user"] { background: #392b43; border-color: #5a4168; }
QPushButton, QComboBox { border: 1px solid #524459; background: #2c2531; padding: 8px 11px; border-radius: 4px; color: #f3eaf5; }
QPushButton:hover, QComboBox:hover { background: #3b2e43; border-color: #a77cbd; }
QPushButton:focus, QComboBox:focus, QListWidget:focus { border: 1px solid #dcb4ec; }
QPushButton[nav="true"] { color: #cfc3d1; padding: 10px 8px; }
QPushButton[nav="true"]:checked { background: #32203f; color: #f7e9fd; border: 1px solid #70438b; border-left: 3px solid #b02cff; }
QPushButton#send { background: #d8b3e4; color: #241429; border-color: #dfc5e8; }
QPushButton#send:hover { background: #edd0f4; }
QPushButton:disabled { color: #998e9d; background: #302b32; border-color: #443b47; }
QPushButton[buildingChoice="true"] { text-align: left; min-height: 31px; background: #261b32; border-color: #534063; }
QPushButton[buildingChoice="true"]:checked { background: #3d2950; color: #fff3ff; border-color: #ba8aea; }
QPushButton[buildingChoice="true"]:focus { border-color: #e2baff; }
QPushButton#serviceTile { background: #231d27; border: 1px solid #4a3c50; padding: 0; border-radius: 5px; }
QPushButton#serviceTile:hover, QPushButton#serviceTile:focus { background: #302635; border-color: #c497d4; }
QLineEdit, QListWidget, QComboBox QAbstractItemView { background: #221e25; color: #eee7f1; border: 1px solid #514456; border-radius: 4px; selection-background-color: #62416e; }
QListWidget::item { padding: 11px; }
QHeaderView::section { background: #312934; color: #e4d6e8; }
QTableWidget { background: #1d191f; alternate-background-color: #262029; }
"""


class MessageWorker(QThread):
    answered = Signal(str, str)
    failed = Signal()

    def __init__(self, message, parent):
        super().__init__(parent)
        self.message = message
        self.resident = parent.resident
        self.dorm = parent.home_dorm()

    def run(self):
        try:
            category, answer = resident_message(self.message, self.resident, self.dorm)
        except Exception:
            self.failed.emit()
        else:
            self.answered.emit(category, answer)


class MessageBubble(QFrame):
    def __init__(self, author, message, from_user):
        super().__init__()
        self.setObjectName("bubble")
        self.setProperty("author", "user" if from_user else "eris")
        content = QVBoxLayout(self)
        content.setContentsMargins(13, 9, 13, 11)
        content.setSpacing(5)
        self.name = label(author, "accent")
        content.addWidget(self.name)
        self.body = label(message)
        self.body.setObjectName("messageBody")
        self.body.setWordWrap(True)
        self.body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        content.addWidget(self.body)

    def fit(self, viewport_width):
        self.name.ensurePolished()
        self.body.ensurePolished()
        max_width = max(120, min(590, int(viewport_width * 0.8)))
        metrics = self.body.fontMetrics()
        text_width = max((metrics.horizontalAdvance(line) for line in self.body.text().splitlines()), default=0)
        width = min(max_width, max(text_width, self.name.sizeHint().width()) + 30)
        self.setFixedWidth(width)
        body_width = width - 26
        body_height = self.body.heightForWidth(body_width) + 4
        self.body.setFixedHeight(body_height)
        self.setFixedHeight(self.name.sizeHint().height() + body_height + 25)


class ErisWindow(CommunityPages, CampusPages, QMainWindow):
    def __init__(self, desk=False, resident=None):
        super().__init__()
        self.desk = desk
        self.load_campus()
        if not desk and resident is None:
            raise ValueError("Сначала войдите в кабинет.")
        self.resident = resident
        self.profile = resident.id if resident else "desk"
        self.logging_out = False
        self.reply_rows = []
        self.newest_reply = None
        self.board_rows = self.editor_rows = self.queue_view = None
        self.account_state = self.tracker_state = None
        self.worker = None
        self.repair_subject = None
        self.setWindowTitle("E.R.I.S. · Поддержка общежития")
        self.setMinimumSize(720, 540)
        self.resize(1280, 850)

        workspace = QWidget()
        workspace.setObjectName("workspace")
        self.setCentralWidget(workspace)
        shell = QHBoxLayout(workspace)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        shell.addWidget(self.build_sidebar())

        self.pages = QStackedWidget()
        self.pages.addWidget(self.build_chat())
        self.pages.addWidget(self.build_summary())
        self.pages.addWidget(self.build_tickets())
        self.pages.addWidget(self.build_home())
        self.pages.addWidget(self.build_guide())
        self.pages.addWidget(self.build_tracker())
        self.pages.addWidget(self.build_editor())
        self.pages.addWidget(self.build_account())
        if not self.desk:
            self.load_threads()
        if self.desk:
            self.journal = JournalPanel()
            self.pages.addWidget(self.journal)
            shell.addWidget(self.pages, 1)
        else:
            body = QVBoxLayout()
            body.setSpacing(0)
            banner = QHBoxLayout()
            banner.setContentsMargins(24, 14, 24, 0)
            banner.addWidget(self.build_reply_banner())
            body.addLayout(banner)
            body.addWidget(self.pages, 1)
            shell.addLayout(body, 1)
        self.navigation.idClicked.connect(self.open_page)
        self.open_page(2 if desk else 3)
        self.live = QTimer(self)
        self.live.timeout.connect(self.update_live)
        self.live.start(1800)
        self.update_live()

    def build_sidebar(self):
        sidebar = QFrame()
        sidebar.setObjectName("rail")
        sidebar.setFixedWidth(192)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(18, 24, 18, 22)
        layout.setSpacing(9)

        mark = QLabel()
        texture = missing_texture(18)
        mark.setPixmap(texture)
        mark.setFixedSize(texture.size())
        self.setWindowIcon(QIcon(texture))
        brand = label("E.R.I.S.")
        brand.setObjectName("brand")
        identity = QHBoxLayout()
        identity.setSpacing(10)
        identity.addWidget(mark)
        identity.addWidget(brand, 1)
        layout.addLayout(identity)
        layout.addWidget(label("Студгородок «Вектор»", "caption"))
        layout.addSpacing(23)

        self.navigation = QButtonGroup(self)
        if self.desk:
            entries = [(2, "Диспетчерская"), (6, "Объявления"), (8, "Журнал событий"), (1, "Сводка"), (4, "Справочник")]
        else:
            entries = [(3, "Мой кампус"), (7, "Мой кабинет"), (0, "Диалог с ERIS"), (5, "Мои заявки"), (4, "Справочник"), (1, "Сводка")]
        for index, title in entries:
            button = QPushButton(title)
            button.setIcon(nav_icon(index))
            button.setCheckable(True)
            button.setProperty("nav", True)
            self.navigation.addButton(button, index)
            layout.addWidget(button)

        layout.addStretch()
        layout.addWidget(label("РАБОЧЕЕ МЕСТО" if self.desk else "ПОРТАЛ ЖИТЕЛЯ", "eyebrow"))
        self.logout = QPushButton("Выйти")
        self.logout.setToolTip("Выйти из кабинета и вернуться к экрану входа")
        if not self.desk:
            self.identity = label(self.resident.name, "accent")
            self.identity.setWordWrap(True)
            layout.addWidget(self.identity)
            layout.addWidget(self.logout)
            self.logout.clicked.connect(self.sign_out)
        self.status = label("Диспетчерская" if self.desk else "Локальное устройство", "caption")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        return sidebar

    def page(self, title, description):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 22)
        layout.setSpacing(16)
        heading = QHBoxLayout()
        text = QVBoxLayout()
        text.setSpacing(4)
        text.addWidget(label(title, "heading"))
        subtitle = label(description, "description")
        subtitle.setWordWrap(True)
        text.addWidget(subtitle)
        heading.addLayout(text, 1)
        layout.addLayout(heading)
        return page, layout, heading

    def build_chat(self):
        page, layout, _ = self.page("Диалоги с ERIS", "Спросите о своём корпусе или сообщите о проблеме.")
        thread_bar = QHBoxLayout()
        self.threads = QComboBox()
        self.threads.setAccessibleName("История диалогов")
        self.threads.setMinimumWidth(80)
        self.threads.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.new_chat = QPushButton("Новый диалог")
        self.new_chat.clicked.connect(lambda: self.threads.setCurrentIndex(0))
        self.threads.currentIndexChanged.connect(self.display_thread)
        thread_bar.addWidget(self.threads, 1)
        thread_bar.addWidget(self.new_chat)
        layout.addLayout(thread_bar)
        surface = QFrame()
        surface.setObjectName("surface")
        chat = QVBoxLayout(surface)
        chat.setContentsMargins(14, 14, 14, 14)
        chat.setSpacing(11)
        self.history = QScrollArea()
        self.history.setObjectName("chatHistory")
        self.history.setWidgetResizable(True)
        self.history.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.history.setAccessibleName("История диалога")
        dialogue = QWidget()
        dialogue.setObjectName("dialogue")
        self.messages = QVBoxLayout(dialogue)
        self.messages.setContentsMargins(4, 3, 10, 7)
        self.messages.setSpacing(12)
        self.messages.addStretch()
        self.history.setWidget(dialogue)
        self.history.viewport().installEventFilter(self)
        chat.addWidget(self.history, 1)

        location = QHBoxLayout()
        self.chat_building = label("Корпус", "caption")
        location.addWidget(self.chat_building)
        self.zone = QComboBox()
        self.zone.setAccessibleName("Место проблемы")
        self.zone.addItems(["Место не указано", "Комната", "Общая кухня", "Санузел", "Коридор", "Прачечная", "Входная группа"])
        location.addWidget(self.zone)
        self.floor = QComboBox()
        self.floor.setAccessibleName("Этаж обращения")
        location.addWidget(self.floor)
        location.addStretch()
        chat.addLayout(location)
        suggestions = QHBoxLayout()
        for title, message in EXAMPLES.items():
            button = QPushButton(title)
            button.clicked.connect(lambda checked=False, text=message: self.fill_message(text))
            suggestions.addWidget(button)
        suggestions.addStretch()
        chat.addLayout(suggestions)

        composer = QHBoxLayout()
        self.message = QLineEdit()
        self.message.setAccessibleName("Обращение")
        self.message.setPlaceholderText("Введите обращение…")
        self.message.returnPressed.connect(self.send_message)
        composer.addWidget(self.message, 1)
        self.send_button = QPushButton("Отправить")
        self.send_button.setObjectName("send")
        self.send_button.clicked.connect(self.send_message)
        composer.addWidget(self.send_button)
        chat.addLayout(composer)
        layout.addWidget(surface, 1)

        return page

    def build_summary(self):
        page, layout, heading = self.page("Сводка", "Статистика по завершённым обращениям из журнала событий.")
        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self.refresh_summary)
        heading.addWidget(refresh, alignment=Qt.AlignmentFlag.AlignVCenter)
        self.summary_notice = label("", "description")
        self.summary_notice.setWordWrap(True)
        self.summary_notice.hide()
        layout.addWidget(self.summary_notice)

        grid = QGridLayout()
        grid.setSpacing(12)
        self.metric_values = {}
        for index, metric in enumerate(METRICS):
            card = QFrame()
            card.setObjectName("metricCard")
            card.setProperty("featured", index < 2)
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(16, 11, 16, 12)
            card_layout.setSpacing(3)
            title = label(metric, "caption")
            title.setWordWrap(True)
            card_layout.addWidget(title)
            value = label("—", "metric")
            card_layout.addWidget(value)
            self.metric_values[metric] = value
            grid.addWidget(card, index // 2, index % 2)
        layout.addLayout(grid)
        layout.addStretch()
        return page

    def build_tickets(self):
        page, layout, heading = self.page("Диспетчерская", "Локальная очередь обращений студгородка.")
        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self.refresh_tickets)
        heading.addWidget(refresh, alignment=Qt.AlignmentFlag.AlignVCenter)
        panel = QFrame()
        panel.setObjectName("ticketPanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(12, 12, 12, 12)
        self.tickets_notice = label("", "description")
        self.tickets_notice.setWordWrap(True)
        panel_layout.addWidget(self.tickets_notice)
        filters = QHBoxLayout()
        self.desk_building = QComboBox()
        self.desk_building.addItem("Все корпуса", "")
        for b in self.buildings:
            self.desk_building.addItem("Корпус " + b["name"], "Корпус " + b["name"])
        self.desk_state = QComboBox()
        self.desk_state.addItem("Все статусы", "")
        for code, title in STATES.items():
            self.desk_state.addItem(title, code)
        self.desk_inbox = QComboBox()
        for title, value in [("Все обращения", ""), ("Непрочитанные", "unread"), ("Ждут ответа", "waiting")]:
            self.desk_inbox.addItem(title, value)
        for control in (self.desk_building, self.desk_state, self.desk_inbox):
            filters.addWidget(control)
            control.currentIndexChanged.connect(self.refresh_tickets)
        self.queue_search = QLineEdit()
        self.queue_search.setAccessibleName("Поиск по очереди заявок")
        self.queue_search.setPlaceholderText("Номер заявки, тема или место")
        self.queue_search.setClearButtonEnabled(True)
        self.queue_search.textChanged.connect(self.refresh_tickets)
        panel_layout.addWidget(self.queue_search)
        panel_layout.addLayout(filters)
        self.tickets = QTableWidget(0, 4)
        self.tickets.setAccessibleName("Очередь заявок")
        self.tickets.setHorizontalHeaderLabels(("Создана", "Тема", "Место", "Статус"))
        self.tickets.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tickets.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tickets.setAlternatingRowColors(True)
        self.tickets.setShowGrid(False)
        self.tickets.verticalHeader().hide()
        self.tickets.verticalHeader().setDefaultSectionSize(40)
        header = self.tickets.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        panel_layout.addWidget(self.tickets, 1)
        self.ticket_id = label("", "caption")
        self.ticket_id.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.tickets.itemSelectionChanged.connect(self.show_ticket_id)
        panel_layout.addWidget(self.ticket_id)
        self.step = QPushButton("Взять в работу")
        self.step.setEnabled(False)
        self.step.clicked.connect(self.step_ticket)
        actions = QHBoxLayout()
        self.discuss = QPushButton("Переписка")
        self.discuss.setEnabled(False)
        self.discuss.clicked.connect(self.open_selected_thread)
        self.tickets.itemDoubleClicked.connect(lambda *_: self.open_selected_thread())
        actions.addWidget(self.discuss)
        actions.addWidget(self.step)
        actions.addStretch()
        panel_layout.addLayout(actions)
        layout.addWidget(panel, 1)
        return page

    @Slot(int)
    def open_page(self, index):
        nav = self.navigation.button(index)
        if nav is None:
            return
        nav.setChecked(True)
        self.pages.setCurrentIndex(index)
        if index == 0:
            self.message.setFocus()
        elif index == 1:
            self.refresh_summary()
        elif index == 2:
            self.refresh_tickets()
        elif index == 5:
            self.refresh_recent()
        elif index == 3:
            self.refresh_board()
        elif index == 6:
            self.refresh_editor()
        elif index == 7:
            self.refresh_replies()
            self.refresh_account()

    def fill_message(self, message):
        self.message.setText(message)
        self.message.setFocus()

    def add_message(self, author, message, from_user=False):
        bubble = MessageBubble(author, message, from_user)
        alignment = Qt.AlignmentFlag.AlignRight if from_user else Qt.AlignmentFlag.AlignLeft
        self.messages.insertWidget(self.messages.count() - 1, bubble, alignment=alignment)
        bubble.fit(self.history.viewport().width())
        scrollbar = self.history.verticalScrollBar()
        QTimer.singleShot(0, lambda: scrollbar.setValue(scrollbar.maximum()))

    def eventFilter(self, watched, event):
        if watched is self.history.viewport() and event.type() == QEvent.Type.Resize:
            for index in range(self.messages.count() - 1):
                widget = self.messages.itemAt(index).widget()
                if isinstance(widget, MessageBubble):
                    widget.fit(event.size().width())
        return super().eventFilter(watched, event)

    @Slot()
    def send_message(self):
        message = self.message.text().strip()
        if not message or self.worker is not None:
            return

        self.message.clear()
        if message.lower() == "/report":
            self.open_page(1)
            return

        self.sent_body = message[:1000]
        if store.personal(message) and not name_question(message):
            self.sent_body = "Сообщение с личными данными скрыто."
        if len(message) > 1000:
            self.sent_body = "Длинное сообщение отклонено."
        try:
            self.thread_id = store.start_turn(self.profile, self.thread_id, self.sent_body)
        except (sqlite3.Error, OSError, ValueError):
            self.message.setText(message)
            self.status.setText("Не удалось сохранить сообщение. Повторите отправку.")
            return
        for control in (self.threads, self.new_chat, self.logout, self.edit_button):
            control.setEnabled(False)
        self.add_message("Вы", self.sent_body, from_user=True)
        self.send_button.setEnabled(False)
        self.storage_failed = False
        self.status.setText("ERIS обрабатывает обращение…")
        location = self.zone.currentText()
        if self.floor.currentIndex() > 0:
            location += " · " + self.floor.currentText()
        subject = self.repair_subject if self.repair_subject and self.repair_subject in message else ""
        self.sent_place = (self.chat_building.text(), location, subject)
        self.zone.setCurrentIndex(0)
        self.floor.setCurrentIndex(self.resident.floor)
        self.repair_subject = None
        self.worker = MessageWorker(message, self)
        self.worker.answered.connect(self.show_answer)
        self.worker.failed.connect(self.show_processing_error)
        self.worker.finished.connect(self.finish_processing)
        self.worker.start()

    @Slot(str, str)
    def show_answer(self, category, answer):
        author = f"ERIS · {CATEGORIES.get(category, category)}"
        self.add_message(author, answer)
        match = re.search(r"^Номер заявки:\s*([0-9a-fA-F-]{36})$", answer, re.MULTILINE)
        number = match.group(1).lower() if match else None
        try:
            store.answer(self.thread_id, author, answer, number, self.profile, self.sent_place, self.sent_body)
        except (OSError, sqlite3.Error):
            self.add_message("ERIS", "Ответ получен, но сохранить его в кабинете не удалось.")
            self.storage_failed = True
        if number:
            self.ticket_link(number)

    def open_ticket(self, number):
        self.lookup.setText(number)
        self.open_page(5)

    @Slot()
    def show_processing_error(self):
        self.show_answer("unknown", "Не удалось обработать обращение. Попробуйте ещё раз.")

    @Slot()
    def finish_processing(self):
        self.worker.deleteLater()
        self.worker = None
        self.send_button.setEnabled(True)
        for control in (self.threads, self.new_chat, self.logout, self.edit_button):
            control.setEnabled(True)
        if not self.storage_failed:
            draft = self.message.text()
            self.load_threads(self.thread_id)
            self.message.setText(draft)
        self.status.setText("Локальное устройство")
        current_page = self.pages.currentIndex()
        if current_page in (1, 2, 5):
            self.open_page(current_page)

    @Slot()
    def refresh_summary(self):
        if self.worker is not None:
            self.summary_notice.setText("Сводка обновится после обработки обращения.")
            self.summary_notice.show()
            return

        report = build_report()
        values = {}
        for line in report.splitlines():
            key, separator, value = line.partition(": ")
            if separator and value.isdecimal():
                values[key] = value
        for metric, display in self.metric_values.items():
            display.setText(values.get(metric, "—"))
        if values:
            other_count = values.get("Другие категории")
            self.summary_notice.setText(f"Другие категории: {other_count}" if other_count else "")
        else:
            self.summary_notice.setText(report)
        self.summary_notice.setVisible(bool(self.summary_notice.text()))

    @Slot()
    def refresh_tickets(self):
        if self.worker is not None:
            self.tickets_notice.setText("Очередь обновится после обработки обращения.")
            return

        selected = self.tickets.selectedItems()
        previous = selected[0].data(Qt.ItemDataRole.UserRole) if selected else None
        try:
            tickets = get_tickets()
            places, histories = snapshot()
            unread = store.unread("desk")
            waiting = store.waiting_for_staff()
            if any(not isinstance(ticket, dict) for ticket in tickets):
                raise ValueError("invalid ticket")
        except (OSError, ValueError, sqlite3.Error):
            self.tickets_notice.setText("Не удалось прочитать очередь заявок.")
            return

        rows = []
        words = self.queue_search.text().casefold().replace("ё", "е").split()
        for ticket in reversed(tickets):
            number = ticket.get("id")
            steps = histories.get(number, [])
            state = steps[-1][0] if steps else ticket.get("status", "pending")
            building, location, subject = places.get(number, ("", "", ""))
            topic = str(ticket.get("topic") or "")
            searchable = " ".join((str(number), subject, TOPICS.get(topic, topic), building, location))
            searchable = searchable.casefold().replace("ё", "е")
            if not all(word in searchable for word in words):
                continue
            if self.desk_building.currentData() and building != self.desk_building.currentData():
                continue
            if self.desk_state.currentData() and state != self.desk_state.currentData():
                continue
            inbox = self.desk_inbox.currentData()
            if inbox == "unread" and number not in unread:
                continue
            if inbox == "waiting" and (number not in waiting or state in ("closed","done")):
                continue
            rows.append((ticket, state, places.get(number), unread.get(number, 0), number in waiting))
        self.tickets_notice.setText(f"Показано: {len(rows)} из {len(tickets)}")
        if rows == self.queue_view:
            return
        self.queue_view = rows
        self.tickets.setRowCount(0)
        self.tickets.setRowCount(len(rows))
        for row, (ticket, status, place_data, count, awaits) in enumerate(rows):
            created_at = ticket.get("created_at")
            try:
                created_at = datetime.fromisoformat(created_at).strftime("%d.%m.%Y %H:%M")
            except (TypeError, ValueError):
                created_at = "—"
            topic = str(ticket.get("topic") or "")
            number = ticket.get("id")
            building, location, subject = place_data or ("Не указано", "", "")
            place = " · ".join(part for part in (building, location) if part)
            topic_label = subject or TOPICS.get(topic, topic) or "Тема уточняется"
            fields = (
                created_at, topic_label, place,
                (STATES.get(status, status) or "—") + (f" · ✉ {count}" if count else ""),
            )
            for column, value in enumerate(fields):
                item = QTableWidgetItem(str(value))
                tooltip = str(value)
                if column == 3 and awaits and status not in ("done", "closed"):
                    tooltip += " · Жилец ждёт ответа"
                item.setToolTip(tooltip)
                item.setData(Qt.ItemDataRole.UserRole, ticket.get("id"))
                item.setData(Qt.ItemDataRole.UserRole + 1, status)
                self.tickets.setItem(row, column, item)
            if number == previous:
                self.tickets.selectRow(row)
        self.show_ticket_id()

    def open_selected_thread(self):
        items = self.tickets.selectedItems()
        if items:
            self.correspondence(items[0].data(Qt.ItemDataRole.UserRole))

    @Slot()
    def show_ticket_id(self):
        current = self.tickets.selectedItems()
        ticket_id = current[0].data(Qt.ItemDataRole.UserRole) if current else None
        self.ticket_id.setText(f"Номер заявки: {ticket_id}" if ticket_id else "")
        state = current[0].data(Qt.ItemDataRole.UserRole + 1) if current else None
        self.discuss.setEnabled(bool(ticket_id) and store.owner(ticket_id) is not None)
        self.step.setEnabled(state in NEXT)
        self.step.setText("Отметить выполненной" if state == "active" else "Взять в работу")

    def step_ticket(self):
        items = self.tickets.selectedItems()
        if not items:
            return
        number = items[0].data(Qt.ItemDataRole.UserRole)
        state = items[0].data(Qt.ItemDataRole.UserRole + 1)
        try:
            advance(number, state)
        except (OSError, sqlite3.Error):
            self.tickets_notice.setText("Не удалось сохранить статус. Повторите ещё раз.")
            return
        self.refresh_tickets()
        for row in range(self.tickets.rowCount()):
            if self.tickets.item(row, 0).data(Qt.ItemDataRole.UserRole) == number:
                self.tickets.selectRow(row)
                break

    def sign_out(self):
        if self.worker is None:
            self.logging_out = True
            self.close()

    def closeEvent(self, event):
        if self.worker is not None:
            self.status.setText("Дождитесь завершения обращения.")
            event.ignore()
            return
        self.live.stop()
        if self.desk and self.journal.process.state() != self.journal.process.ProcessState.NotRunning:
            self.journal.process.kill()
            self.journal.process.waitForFinished(1500)
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    desk = "--desk" in sys.argv
    if os.environ.get("ERIS_PORTABLE") == "1":
        ini_path = Path(__file__).resolve().parent / "data" / "settings.ini"
        prefs = QSettings(str(ini_path), QSettings.Format.IniFormat)
    else:
        prefs = QSettings("VectorCampus", "ERIS")
    try:
        store.initialize(prefs.value("tickets", [], type=list))
        while True:
            user = None
            if not desk:
                login = AccessDialog()
                if login.exec() != QDialog.DialogCode.Accepted:
                    return 0
                user = login.user
            window = ErisWindow(desk=desk, resident=user)
            window.show()
            code = app.exec()
            if not window.logging_out:
                return code
            window.deleteLater()
    except (OSError, sqlite3.Error, ValueError, KeyError) as exc:
        QMessageBox.critical(None, "Ошибка запуска ERIS", f"Проверьте файлы в папке data.\n{exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
