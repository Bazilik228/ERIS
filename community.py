"""News board and ticket correspondence shared by the two desktop windows."""

import sqlite3
from datetime import datetime
from html import escape

from PySide6.QtCore import QDateTime, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QLayout,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from access import AccessDialog
from resident_agent import residence
import resident_store as store
from campus import clear, when
from campus_map import ReplyTexture
from portal_store import STATES, snapshot
from portal_widgets import InfoRow, card, label, scroll, section


def deadline(epoch):
    return datetime.fromtimestamp(epoch).strftime("%d.%m в %H:%M")


class TicketDialog(QDialog):
    def __init__(self, parent, number, actor, place):
        super().__init__(parent)
        self.number, self.actor = number, actor
        self.setWindowTitle("Переписка по заявке")
        self.resize(600, 490)
        self.previous = None
        self.read_through = 0
        layout = QVBoxLayout(self)
        layout.addWidget(label("Переписка по заявке", "section"))
        details = label(place + "\n" + number, "caption")
        details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        details.setWordWrap(True)
        layout.addWidget(details)
        self.state = label("", "accent")
        layout.addWidget(self.state)
        self.feed = QTextBrowser()
        self.feed.setStyleSheet("background:#1c1720; border:1px solid #49334f; padding:8px;")
        layout.addWidget(self.feed, 1)
        self.body = QLineEdit()
        self.body.setMaxLength(1000)
        self.body.setPlaceholderText("Сообщение без личных данных")
        layout.addWidget(self.body)
        row = QHBoxLayout()
        self.send = QPushButton("Отправить")
        self.confirm = QPushButton("Ремонт подтверждаю")
        self.reopen = QPushButton("Проблема осталась")
        for btn in (self.send, self.confirm, self.reopen):
            row.addWidget(btn)
        self.send.clicked.connect(lambda: self.submit())
        self.confirm.clicked.connect(lambda: self.submit("confirm"))
        self.reopen.clicked.connect(lambda: self.submit("reopen"))
        self.body.returnPressed.connect(self.enter)
        layout.addLayout(row)
        self.notice = label("", "caption")
        layout.addWidget(self.notice)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1400)
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.refresh)

    def enter(self):
        if self.send.isVisible():
            self.submit()
        elif self.reopen.isVisible():
            self.submit("reopen")

    def submit(self, action=None):
        try:
            store.post(self.number, self.actor, self.body.text(), action)
        except (ValueError, sqlite3.Error, OSError) as exc:
            self.notice.setText(str(exc))
            return
        self.notice.clear()
        self.body.clear()
        self.refresh()

    def refresh(self):
        try:
            messages, history = store.thread_view(self.number, self.actor)
            if (messages and messages[-1][0] > self.read_through and self.isVisible()
                    and self.isActiveWindow() and not self.isMinimized() and not self.parentWidget().isMinimized()):
                store.mark_read(self.number, self.actor, messages[-1][0])
                self.read_through = messages[-1][0]
            if (messages, history) == self.previous:
                return
            state = history[-1][0] if history else "pending"
            self.state.setText(STATES.get(state, state))
            entries = []
            for _, author, body, date in messages:
                name = "Специалист" if author == "desk" else "Жилец"
                entries.append(
                    f'<p><b style="color:#d8b0ef">{name}</b> · {when(date)}<br>{escape(body)}</p>'
                )
            self.feed.setHtml("".join(entries) or "<p>Здесь появятся сообщения по заявке.</p>")
            self.feed.verticalScrollBar().setValue(self.feed.verticalScrollBar().maximum())
            review = state == "done" and self.actor != "desk"
            self.confirm.setVisible(review)
            self.reopen.setVisible(review)
            self.send.setVisible(state not in ("done", "closed"))
            self.body.setVisible(self.send.isVisibleTo(self) or review)
            self.body.setPlaceholderText(
                "Что осталось исправить?" if review else "Сообщение без личных данных"
            )
            self.previous = (messages, history)
        except (ValueError, sqlite3.Error, OSError):
            self.notice.setText("Не удалось обновить переписку. Повторяем подключение…")


class CommunityPages:
    def home_dorm(self):
        if self.resident:
            return next((d for d in self.buildings if d["id"] == self.resident.building), None)

    def set_chat_residence(self):
        dorm = self.home_dorm()
        self.floor.clear()
        self.floor.addItem("Этаж не указан")
        self.chat_building.setText("Корпус не указан")
        if dorm:
            self.chat_building.setText("Корпус " + dorm["name"])
            self.floor.addItems([f"{n}-й этаж" for n in range(1, dorm["floors"] + 1)])
            self.floor.setCurrentIndex(self.resident.floor)

    def edit_account(self):
        if self.worker is not None:
            return
        dialog = AccessDialog(self, self.resident)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.resident = dialog.user
            self.identity.setText(self.resident.name)
            index = self.building.findData(self.resident.building)
            if index == self.building.currentIndex():
                self.change_building()
            else:
                self.building.setCurrentIndex(index)
            self.set_chat_residence()
            self.refresh_account()
            if self.thread_id is None and not self.message.text():
                self.display_thread()
        dialog.deleteLater()

    def update_live(self):
        try:
            page = self.pages.currentIndex()
            if self.desk:
                counts = store.unread("desk")
            else:
                self.refresh_replies()
                counts = {row[0]: row[4] for row in self.reply_rows if row[4]}
            count = sum(counts.values())
            button = self.navigation.button(2 if self.desk else 5)
            name = "Диспетчерская" if self.desk else "Мои заявки"
            button.setText(f"{name} · {count}" if count else name)
            if page == 3:
                self.refresh_board()
            if page == 6:
                self.refresh_editor()
            if page == 2 and self.desk:
                self.refresh_tickets()
            if page == 7:
                self.refresh_account()
            if page == 5:
                ids = store.owned(self.profile)
                _, histories = snapshot()
                states = [(n, histories.get(n, [])) for n in ids]
                key = (self.profile, counts, states)
                if self.tracker_state != key:
                    self.refresh_recent()
                    self.tracker_state = key
        except (OSError, sqlite3.Error):
            self.status.setText("Не удалось обновить локальные данные.")

    def build_reply_banner(self):
        self.reply_banner = card()
        self.reply_banner.setObjectName("bulletin")
        row = QHBoxLayout(self.reply_banner)
        row.setContentsMargins(10, 8, 12, 8)
        row.addWidget(ReplyTexture())
        text = QVBoxLayout()
        self.reply_heading = label("", "accent")
        self.reply_heading.setWordWrap(True)
        self.reply_excerpt = label("", "description")
        self.reply_excerpt.setWordWrap(True)
        text.addWidget(self.reply_heading)
        text.addWidget(self.reply_excerpt)
        row.addLayout(text, 1)
        self.reply_button = QPushButton("Открыть переписку")
        self.reply_button.clicked.connect(self.open_banner_reply)
        row.addWidget(self.reply_button)
        self.reply_banner.hide()
        return self.reply_banner

    def open_banner_reply(self):
        if self.reply_rows and self.reply_rows[0][4]:
            self.correspondence(self.reply_rows[0][0])

    def refresh_replies(self):
        rows = store.reply_inbox(self.profile)
        if rows == self.reply_rows and self.newest_reply is not None:
            return
        self.reply_rows = rows
        unread = sum(row[4] for row in rows)
        self.reply_banner.setVisible(bool(unread))
        newest = max((row[1] for row in rows), default=0)
        if unread:
            number, latest, body, date, count, subject = rows[0]
            topic = subject or "Заявка " + number[:8]
            self.reply_heading.setText(f"Специалист ответил · {topic}   |   Непрочитано: {unread}")
            excerpt = " ".join(body.split())
            self.reply_excerpt.setText(excerpt[:95] + ("…" if len(excerpt) > 95 else ""))
            if self.newest_reply is not None and latest > self.newest_reply and not self.isActiveWindow():
                QApplication.alert(self)
        self.newest_reply = newest

    def build_account(self):
        page, layout, heading = self.page("Мой кабинет", "Мои данные и история обращений.")
        self.edit_button = QPushButton("Изменить профиль")
        self.edit_button.clicked.connect(self.edit_account)
        heading.addWidget(self.edit_button)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.account_body = QVBoxLayout()
        layout.addLayout(self.account_body)
        layout.addStretch()
        return scroll(page)

    def refresh_account(self):
        ids = store.owned(self.profile)
        places, histories = snapshot()
        counts = store.unread(self.profile)
        chats = store.threads(self.profile)
        tickets = []
        for number in ids:
            history = histories.get(number)
            state = history[-1][0] if history else "pending"
            name = places.get(number, ("", "", ""))[2] or "Обращение " + number[:8]
            tickets.append((number, state, name, counts.get(number, 0)))
        alias = self.resident.name
        dorm = self.home_dorm()
        building = residence(self.resident, dorm) if dorm else "Выберите корпус в профиле"
        key = (alias, building, tickets, chats, self.reply_rows)
        if key == self.account_state:
            return
        self.account_state = key
        clear(self.account_body)
        self.account_body.addWidget(InfoRow(alias, "@" + self.resident.login + "  ·  " + building))
        section(self.account_body, "Уведомления от специалистов")
        if not self.reply_rows:
            self.account_body.addWidget(label("Здесь появятся ответы по вашим заявкам.", "caption"))
        for number, _, body, date, count, subject in self.reply_rows:
            block = card()
            content = QVBoxLayout(block)
            content.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
            topic = subject or "Заявка " + number[:8]
            badge = f"Новых сообщений: {count}" if count else "Прочитано"
            content.addWidget(label(f"{topic}   ·   {badge}   ·   {when(date)}", "accent"))
            excerpt = " ".join(body.split())
            preview = label(excerpt[:160] + ("…" if len(excerpt) > 160 else ""), "description")
            preview.setWordWrap(True)
            content.addWidget(preview)
            view = QPushButton("Открыть переписку")
            view.clicked.connect(lambda checked=False, n=number: self.correspondence(n))
            content.addWidget(view, alignment=Qt.AlignmentFlag.AlignLeft)
            self.account_body.addWidget(block)
        section(self.account_body, "Мои обращения")
        if not tickets:
            self.account_body.addWidget(label("Пока нет зарегистрированных заявок.", "caption"))
        for number, state, name, unread in tickets[:4]:
            badge = f"  ·  Новых: {unread}" if unread else ""
            btn = QPushButton(f"{name}   ·   {STATES.get(state, state)}{badge}")
            btn.clicked.connect(lambda checked=False, n=number: self.open_ticket(n))
            self.account_body.addWidget(btn)
        all_tickets = QPushButton("Все мои заявки")
        all_tickets.clicked.connect(lambda: self.open_page(5))
        self.account_body.addWidget(all_tickets)
        section(self.account_body, "Последние диалоги")
        for thread, title in chats[:4]:
            btn = QPushButton(title)
            btn.clicked.connect(lambda checked=False, n=thread: self.open_conversation(n))
            self.account_body.addWidget(btn)
        new = QPushButton("Начать новый диалог")
        new.clicked.connect(lambda: self.open_conversation(None))
        self.account_body.addWidget(new)

    def open_conversation(self, thread):
        self.open_page(0)
        if self.worker is None:
            self.threads.setCurrentIndex(max(0, self.threads.findData(thread)))

    def render_news(self, layout, rows, editing):
        clear(layout)
        names = {b["id"]: b["name"] for b in self.buildings}
        if not rows:
            layout.addWidget(label("Активных объявлений пока нет.", "caption"))
        for number, building, title, body, expires in rows:
            panel = card()
            panel.setObjectName("bulletin")
            content = QVBoxLayout(panel)
            scope = "Весь кампус" if building == "*" else "Корпус " + names.get(building, building)
            content.addWidget(label(scope + "   ·   До " + deadline(expires), "accent"))
            headline = label(title, "rowTitle")
            headline.setWordWrap(True)
            content.addWidget(headline)
            text = label(body)
            text.setWordWrap(True)
            content.addWidget(text)
            if editing:
                btn = QPushButton("Снять объявление")
                btn.clicked.connect(lambda checked=False, n=number: self.remove_news(n))
                content.addWidget(btn, alignment=Qt.AlignmentFlag.AlignLeft)
            layout.addWidget(panel)

    def refresh_board(self):
        rows = store.announcements(self.building.currentData() or "")
        if rows != self.board_rows:
            self.render_news(self.board, rows, False)
            self.board_rows = rows

    def build_editor(self):
        page, layout, _ = self.page(
            "Объявления", "Жители выбранного корпуса увидят новость на главной странице."
        )
        panel = card()
        form = QFormLayout(panel)
        self.news_scope = QComboBox()
        self.news_scope.addItem("Весь кампус", "*")
        for b in self.buildings:
            self.news_scope.addItem("Корпус " + b["name"], b["id"])
        self.news_title = QLineEdit()
        self.news_title.setMaxLength(100)
        self.news_title.setPlaceholderText("Например, отключение горячей воды")
        self.news_body = QLineEdit()
        self.news_body.setMaxLength(1000)
        self.news_body.setPlaceholderText("Что произошло и как поступить жильцам")
        self.expiry = QDateTimeEdit(QDateTime.currentDateTime().addSecs(4 * 3600))
        self.expiry.setCalendarPopup(True)
        self.expiry.setDisplayFormat("dd.MM.yyyy HH:mm")
        for title, widget in [
            ("Для кого", self.news_scope),
            ("Заголовок", self.news_title),
            ("Текст", self.news_body),
            ("Показывать до", self.expiry),
        ]:
            form.addRow(title, widget)
        publish = QPushButton("Опубликовать")
        publish.setObjectName("send")
        publish.clicked.connect(self.publish_news)
        form.addRow("", publish)
        self.news_notice = label("", "caption")
        form.addRow("", self.news_notice)
        layout.addWidget(panel)
        section(layout, "Сейчас опубликованы")
        content = QWidget()
        self.news_list = QVBoxLayout(content)
        self.news_list.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(scroll(content), 1)
        return page

    def refresh_editor(self):
        rows = store.announcements()
        if self.editor_rows != rows:
            self.render_news(self.news_list, rows, True)
            self.editor_rows = rows

    def publish_news(self):
        try:
            store.publish(
                self.news_scope.currentData(),
                self.news_title.text(),
                self.news_body.text(),
                self.expiry.dateTime().toSecsSinceEpoch(),
            )
        except (ValueError, OSError, sqlite3.Error) as exc:
            self.news_notice.setText(str(exc))
            return
        self.news_title.clear()
        self.news_body.clear()
        self.news_notice.setText("Объявление опубликовано.")
        self.refresh_editor()

    def remove_news(self, number):
        try:
            store.withdraw(number)
            self.refresh_editor()
        except sqlite3.Error:
            self.news_notice.setText("Не удалось снять объявление.")

    def correspondence(self, number):
        try:
            places, _ = snapshot()
            place = " · ".join(v for v in places.get(number, ()) if v)
            dialog = TicketDialog(self, number, "desk" if self.desk else self.profile, place)
            dialog.exec()
            dialog.timer.stop()
            dialog.deleteLater()
            if self.desk:
                self.refresh_tickets()
            else:
                self.refresh_recent()
                self.update_live()
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.status.setText(str(exc))

    def load_threads(self, selected=None):
        rows = store.threads(self.profile)
        self.threads.blockSignals(True)
        self.threads.clear()
        self.threads.addItem("Новый диалог", None)
        for key, title in rows:
            self.threads.addItem(title, key)
        if selected is None and rows:
            selected = rows[0][0]
        self.threads.setCurrentIndex(max(0, self.threads.findData(selected)))
        self.threads.blockSignals(False)
        self.display_thread()

    def display_thread(self):
        self.thread_id = self.threads.currentData()
        self.message.clear()
        self.repair_subject = None
        while self.messages.count() > 1:
            self.messages.takeAt(0).widget().deleteLater()
        turns = store.transcript(self.profile, self.thread_id)
        if not turns:
            dorm = self.home_dorm()
            greeting = f"Здравствуйте, {self.resident.name}! "
            if dorm:
                greeting += f"В вашем профиле указан {residence(self.resident, dorm)}. "
            self.add_message("ERIS", greeting + "Чем помочь в общежитии?")
        for author, text, ticket in turns:
            self.add_message(author, text, author == "Вы")
            if ticket:
                self.ticket_link(ticket)

    def ticket_link(self, number):
        btn = QPushButton("Открыть заявку   →")
        btn.clicked.connect(lambda: self.open_ticket(number))
        self.messages.insertWidget(self.messages.count() - 1, btn, alignment=Qt.AlignmentFlag.AlignLeft)
