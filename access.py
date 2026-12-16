"""Entry and profile editing for the student window."""

import sqlite3

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

import accounts
from knowledge_base import load_json
from portal_widgets import label, missing_texture


class ResidenceFields(QWidget):
    def __init__(self, user=None):
        super().__init__()
        self.dorms = load_json("dormitories.json")["buildings"]
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(10)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Вымышленное имя или ник")
        self.dorm = QComboBox()
        for b in self.dorms:
            self.dorm.addItem(b["name"], b["id"])
        self.floor = QComboBox()
        self.dorm.setPlaceholderText("Выберите корпус")
        self.dorm.setCurrentIndex(-1)
        self.dorm.currentIndexChanged.connect(self.update_floors)
        self.update_floors(-1)
        form.addRow("Как вас называть", self.name)
        form.addRow("Мой корпус", self.dorm)
        form.addRow("Этаж", self.floor)
        if user:
            self.name.setText(user.name)
            self.dorm.setCurrentIndex(self.dorm.findData(user.building))
            self.floor.setCurrentIndex(user.floor)

    def update_floors(self, index):
        self.floor.clear()
        self.floor.addItem("Не указывать")
        if index >= 0:
            self.floor.addItems([str(n) for n in range(1, self.dorms[index]["floors"] + 1)])

    def values(self):
        return self.name.text(), self.dorm.currentData(), self.floor.currentIndex()


class AccessDialog(QDialog):
    def __init__(self, parent=None, user=None):
        super().__init__(parent)
        self.user = user
        self.editing = user is not None
        self.setWindowTitle("ERIS · Кабинет жильца")
        self.setWindowIcon(QIcon(missing_texture(16)))
        self.setFixedWidth(435)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(11)
        brand = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(missing_texture(10))
        brand.addWidget(logo)
        brand.addWidget(label("E.R.I.S.    /    Студгородок «Вектор»", "accent"), 1)
        layout.addLayout(brand)
        self.title = label("Мой профиль", "heading")
        layout.addWidget(self.title)
        self.auth = QWidget()
        form = QFormLayout(self.auth)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(10)
        self.login = QLineEdit()
        self.login.setPlaceholderText("Например, lumen7")
        form.addRow("Логин", self.login)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Пароль", self.password)
        layout.addWidget(self.auth)
        self.auth.setVisible(not self.editing)
        self.details = ResidenceFields(user)
        layout.addWidget(self.details)
        self.legacy = QComboBox()
        self.legacy.addItem("Начать с пустого кабинета", None)
        for key, title in accounts.demo_histories().items():
            self.legacy.addItem(f"Перенести чаты и заявки «{title}»", key)
        self.legacy.setAccessibleName("История учебных профилей")
        self.legacy.hide()
        layout.addWidget(self.legacy)
        self.info = label("Корпус и этаж подставятся в новые заявки.", "caption")
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.error = label("", "accent")
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)
        self.submit = QPushButton("Сохранить профиль")
        self.submit.setDefault(True)
        self.submit.setObjectName("send")
        self.submit.clicked.connect(self.save)
        layout.addWidget(self.submit)
        self.toggle = QPushButton()
        self.toggle.setAutoDefault(False)
        layout.addWidget(self.toggle)
        if self.editing:
            self.toggle.setText("Отмена")
            self.toggle.clicked.connect(self.reject)
        else:
            self.toggle.clicked.connect(lambda: self.mode(not self.creating))
            with accounts.session() as db:
                exists = db.execute("SELECT 1 FROM accounts LIMIT 1").fetchone()
            self.mode(not exists)

    def mode(self, creating):
        self.creating = creating
        self.title.setText("Создать кабинет" if creating else "Вход в кабинет")
        self.submit.setText("Создать и войти" if creating else "Войти")
        self.toggle.setText("У меня уже есть кабинет" if creating else "Создать кабинет")
        self.info.setText(
            "ERIS будет обращаться к вам по имени и учитывать ваш корпус."
            if creating
            else "Войдите в кабинет, созданный на этом компьютере."
        )
        self.password.clear()
        self.password.setPlaceholderText("От 8 символов" if creating else "Введите пароль")
        self.details.setVisible(creating)
        name_label = self.details.layout().labelForField(self.details.name)
        width = name_label.sizeHint().width() if creating else 0
        self.auth.layout().labelForField(self.login).setMinimumWidth(width)
        self.legacy.setVisible(creating and self.legacy.count() > 1)
        self.error.hide()
        self.login.setFocus()
        self.adjustSize()

    def save(self):
        try:
            if self.editing:
                self.user = accounts.edit(self.user, *self.details.values())
            elif self.creating:
                self.user = accounts.register(
                    self.login.text(),
                    self.password.text(),
                    *self.details.values(),
                    legacy=self.legacy.currentData(),
                )
            else:
                self.user = accounts.sign_in(self.login.text(), self.password.text())
        except (ValueError, sqlite3.Error, OSError) as exc:
            self.error.setText(
                str(exc) if isinstance(exc, ValueError) else "Проверьте доступ к папке data."
            )
            self.error.show()
            return
        self.password.clear()
        self.accept()
