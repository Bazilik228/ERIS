"""Student-facing pages for the Vector campus."""
import sqlite3
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QButtonGroup, QDialog, QDialogButtonBox, QFormLayout, QComboBox, QHBoxLayout, QLayout, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout, QWidget)

from knowledge_base import load_json, normalize, render_answer
from campus_map import CampusColumns, CampusMap
from portal_widgets import InfoRow, ServiceTile, card, label, scroll, section
from portal_store import snapshot, STATES
from tickets import get_tickets
import resident_store as store


def when(value):
    try:
        return datetime.fromisoformat(value).strftime("%d.%m.%Y в %H:%M")
    except (ValueError, TypeError):
        return "время неизвестно"


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()


class CampusPages:
    def load_campus(self):
        self.campus = {}
        self.articles = []
        self.buildings = []
        try:
            self.campus = load_json("dormitories.json")
            self.buildings = self.campus["buildings"]
            self.articles = [(row, render_answer(row["answer"], self.campus))
                             for row in load_json("knowledge_base.json")]
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def begin_chat(self, draft=""):
        self.open_page(0)
        if draft and not self.message.text().strip():
            self.fill_message(draft)

    def build_home(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 22)
        layout.setSpacing(16)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        heading = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(label("Мой кампус", "heading"))
        self.home_description = label("", "description")
        titles.addWidget(self.home_description)
        heading.addLayout(titles, 1)
        layout.addLayout(heading)
        repair = QPushButton("Сообщить о поломке  ↗")
        repair.setObjectName("send")
        repair.clicked.connect(self.open_repair)
        heading.addWidget(repair, alignment=Qt.AlignmentFlag.AlignVCenter)

        map_panel = card()
        map_layout = QVBoxLayout(map_panel)
        map_layout.setContentsMargins(15, 13, 15, 15)
        map_layout.addWidget(label("Корпуса", "section"))
        self.campus_map = CampusMap()
        self.campus_map.names = {b["id"]: b for b in self.buildings}
        self.campus_map.selected.connect(self.select_campus_building)
        map_layout.addWidget(self.campus_map, 1)
        self.building = QComboBox(page)
        self.building.hide()  # Shared selection model for announcements and profile edits.
        self.building_buttons = QButtonGroup(page)
        self.building_buttons.idClicked.connect(self.building.setCurrentIndex)
        row = QHBoxLayout()
        for index, place in enumerate(self.buildings):
            self.building.addItem(place["name"], place["id"])
            button = QPushButton()
            button.setProperty("buildingChoice", True)
            button.setCheckable(True)
            button.setAccessibleName("Выбрать корпус " + place["name"])
            self.building_buttons.addButton(button, index)
            row.addWidget(button, 1)
        map_layout.addLayout(row)
        if self.resident:
            self.building.setCurrentIndex(self.building.findData(self.resident.building))

        detail_panel = card()
        details = QVBoxLayout(detail_panel)
        details.setContentsMargins(14, 13, 14, 14)
        details.setSpacing(8)
        self.campus_title = label("Корпус", "section")
        details.addWidget(self.campus_title)
        self.building_info = QVBoxLayout()
        self.building_info.setSpacing(5)
        details.addLayout(self.building_info)
        details.addWidget(label("Объявления корпуса", "rowTitle"))
        self.board = QVBoxLayout()
        details.addLayout(self.board)
        details.addStretch()
        layout.addWidget(CampusColumns(map_panel, detail_panel))

        layout.addWidget(label("Помощь", "section"))
        tiles = QHBoxLayout()
        for title, detail, action in (
                ("Написать ERIS", "Задать вопрос о кампусе", self.begin_chat),
                ("Мои заявки", "Статусы и переписка", lambda: self.open_page(5)),
                ("Найти контакт", "Службы, правила и расписания", lambda: self.open_page(4))):
            button = ServiceTile(title, detail)
            button.clicked.connect(lambda checked=False, callback=action: callback())
            tiles.addWidget(button, 1)
        layout.addLayout(tiles)
        self.building.currentIndexChanged.connect(self.change_building)
        self.change_building()
        self.set_chat_residence()
        layout.addStretch()
        return scroll(page)

    def select_campus_building(self, key):
        index = self.building.findData(key)
        if index >= 0:
            self.building.setCurrentIndex(index)

    def change_building(self):
        index = self.building.currentIndex()
        clear(self.building_info)
        self.campus_map.set_selection(self.building.currentData())
        home = self.resident.building if self.resident else None
        residence = self.home_dorm()
        context = f'Мой корпус — «{residence["name"]}»' if residence else "Студгородок «Вектор»"
        if residence and self.resident.floor:
            context += f"  ·  этаж {self.resident.floor}"
        self.home_description.setText(context)
        for position, place in enumerate(self.buildings):
            button = self.building_buttons.button(position)
            home_marker = " · Мой" if place["id"] == home else ""
            button.setText(place["name"] + home_marker)
            button.setToolTip(f'{place["name"]} · этажей: {place["floors"]}')
            button.setChecked(position == index)
        if not (0 <= index < len(self.buildings)):
            self.campus_title.setText("Корпус не выбран")
            self.building_info.addWidget(label("Не удалось загрузить сведения о корпусах.", "caption"))
            return
        b = self.buildings[index]
        self.refresh_board()
        self.campus_title.setText(f'Корпус «{b["name"]}»')
        self.building_info.addWidget(InfoRow("Wi-Fi корпуса", "Название сети для подключения", b["wifi"]))
        duty = self.campus.get("services", {}).get("duty")
        if duty:
            self.building_info.addWidget(InfoRow(duty["name"], duty["schedule"], duty["phone"]))
        self.building_info.addWidget(InfoRow("Комендант", b["manager"], b["phone"]))

    def open_repair(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Сообщить о поломке")
        dialog.setMinimumWidth(410)
        layout = QVBoxLayout(dialog)
        layout.addWidget(label("Заявка на ремонт", "section"))
        layout.addWidget(label(self.chat_building.text(), "description"))
        form = QFormLayout()
        issue = QComboBox()
        issue.addItems(["Не работает розетка", "Течёт кран", "Не работает Wi-Fi",
                        "Нет горячей воды", "Не работает отопление",
                        "Сломалась мебель", "Не работает стиральная машина", "Другая проблема"])
        zone, floor = QComboBox(), QComboBox()
        for source, target in [(self.zone, zone), (self.floor, floor)]:
            target.addItems([source.itemText(i) for i in range(source.count())])
            target.setCurrentIndex(source.currentIndex())
        form.addRow("Что случилось", issue)
        form.addRow("Место", zone)
        form.addRow("Этаж", floor)
        layout.addLayout(form)
        buttons = QDialogButtonBox()
        buttons.addButton("Отмена", QDialogButtonBox.ButtonRole.RejectRole)
        go = buttons.addButton("Перейти к описанию", QDialogButtonBox.ButtonRole.AcceptRole)
        go.setObjectName("send")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.zone.setCurrentIndex(zone.currentIndex())
            self.floor.setCurrentIndex(floor.currentIndex())
            subject = issue.currentText()
            self.repair_subject = subject
            draft = f"Оформите заявку. {subject}. " if subject != "Другая проблема" else "Оформите заявку. "
            self.open_page(0)
            self.fill_message(draft + self.message.text().strip())

    def build_guide(self):
        page, layout, _ = self.page("Справочник", "Контакты, расписания и ответы по студгородку «Вектор».")
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Найти, например «прачечная» или «электрик»")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Поиск по справочнику")
        self.scope = QComboBox()
        self.scope.addItems(["Все разделы", "Службы", "Расписание", "Вопросы"])
        bar.addWidget(self.search, 1)
        bar.addWidget(self.scope)
        layout.addLayout(bar)
        self.matches = label("", "caption")
        layout.addWidget(self.matches)
        content = QWidget()
        self.results = QVBoxLayout(content)
        self.results.setContentsMargins(0, 0, 8, 0)
        self.results.setSpacing(5)
        self.results.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(scroll(content), 1)
        self.scope.currentIndexChanged.connect(self.update_guide)
        self.search.textChanged.connect(self.update_guide)
        self.update_guide()
        return page

    def update_guide(self):
        clear(self.results)
        rows = []
        for service in self.campus.get("services", {}).values():
            detail = service.get("employee") or service.get("schedule") or "Внутренний номер службы"
            rows.append(("Службы", service["name"], detail, service["phone"], ""))
        names = {"laundry": "Прачечная", "administration": "Администрация", "maintenance": "Ремонтные работы"}
        for key, hours in self.campus.get("schedules", {}).items():
            rows.append(("Расписание", names.get(key, key), hours, None, "часы график время"))
        for article, answer in self.articles:
            rows.append(("Вопросы", article["question"], answer, None, " ".join(article["keywords"])))
        query = normalize(self.search.text()).split()
        group = self.scope.currentText()
        count = 0
        previous = None
        for kind, title, detail, number, keywords in rows:
            searchable = normalize(" ".join((title, detail, number or "", keywords)))
            if (group != "Все разделы" and kind != group) or not all(word in searchable for word in query):
                continue
            if previous != kind:
                section(self.results, kind)
                previous = kind
            self.results.addWidget(InfoRow(title, detail, number))
            count += 1
        self.matches.setText(f"Найдено: {count}" if count else "Совпадений нет. Измените запрос или напишите в ERIS.")
        if not count and not self.desk:
            button = QPushButton("Спросить у ERIS")
            button.clicked.connect(lambda: self.begin_chat(self.search.text()))
            self.results.addWidget(button)

    def build_tracker(self):
        page, layout, _ = self.page("Мои заявки", "Проверьте статус по номеру, который выдал ERIS.")
        bar = QHBoxLayout()
        self.lookup = QLineEdit()
        self.lookup.setPlaceholderText("Вставьте номер заявки")
        self.lookup.setClearButtonEnabled(True)
        self.lookup.setAccessibleName("Номер заявки")
        find = QPushButton("Проверить")
        find.setObjectName("send")
        bar.addWidget(self.lookup, 1)
        bar.addWidget(find)
        layout.addLayout(bar)
        self.detail_box = card()
        self.detail = QVBoxLayout(self.detail_box)
        layout.addWidget(self.detail_box)
        self.detail_box.hide()
        section(layout, "Заявки моего профиля")
        self.recent = QListWidget()
        self.recent.setAccessibleName("Сохранённые номера заявок")
        self.recent.itemClicked.connect(lambda item: self.track(item.data(Qt.ItemDataRole.UserRole)))
        self.recent.itemActivated.connect(lambda item: self.track(item.data(Qt.ItemDataRole.UserRole)))
        layout.addWidget(self.recent, 1)
        self.no_recent = label("", "caption")
        self.no_recent.setWordWrap(True)
        layout.addWidget(self.no_recent)
        layout.addStretch()
        self.lookup.returnPressed.connect(self.track)
        find.clicked.connect(lambda: self.track())
        return scroll(page)

    def saved_ids(self):
        return store.owned(self.profile)

    def refresh_recent(self):
        self.recent.clear()
        places, histories = snapshot()
        unread = store.unread(self.profile)
        for number in self.saved_ids():
            place = places.get(number, ("", "", ""))
            steps = histories.get(number, [])
            state = STATES.get(steps[-1][0] if steps else "pending", "")
            title = place[2] or place[0] or "Обращение"
            badge = f"   ·   Новых сообщений: {unread[number]}" if number in unread else ""
            item = QListWidgetItem(f"{title}   ·   {state}{badge}\n{number}")

            item.setData(Qt.ItemDataRole.UserRole, number)
            self.recent.addItem(item)
        self.recent.setVisible(bool(self.recent.count()))
        self.no_recent.setText("Выберите заявку, чтобы открыть карточку и переписку." if self.recent.count() else
                               "Здесь появится номер после регистрации первого обращения. Старую заявку можно найти по её полному номеру.")
        if self.lookup.text().strip():
            self.track()

    def track(self, number=None):
        number = (number or self.lookup.text()).strip().lower()
        self.lookup.setText(number)
        self.detail_box.show()
        clear(self.detail)
        try:
            match = next((t for t in get_tickets() if isinstance(t, dict) and t.get("id") == number), None)
            owner = store.owner(number)
            if owner and owner != self.profile:
                match = None
            if not match:
                self.detail.addWidget(label("Заявка не найдена. Проверьте полный номер." if number else
                                            "Введите номер из ответа ERIS.", "description"))
                return
            places, histories = snapshot()
        except (OSError, ValueError, sqlite3.Error):
            self.detail.addWidget(label("Не удалось прочитать данные заявки.", "caption"))
            return
        history = histories.get(number, [])
        state = history[-1][0] if history else match.get("status", "pending")
        self.detail.addWidget(label(STATES.get(state, state), "section"))
        building, zone, subject = places.get(number, ("Место не указано", "", ""))
        if subject:
            self.detail.addWidget(label(subject, "rowTitle"))
        self.detail.addWidget(label(" · ".join(v for v in (building, zone) if v), "description"))
        for key, stamp in [(match.get("status", "pending"), match.get("created_at")), *history]:
            self.detail.addWidget(label(f"{when(stamp)}    {STATES.get(key, key)}", "caption"))
        if owner == self.profile:
            discuss = QPushButton("Переписка со специалистом")
            discuss.clicked.connect(lambda: self.correspondence(number))
            self.detail.addWidget(discuss, alignment=Qt.AlignmentFlag.AlignLeft)
        copy = QPushButton("Скопировать номер")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(number))
        self.detail.addWidget(copy, alignment=Qt.AlignmentFlag.AlignLeft)
