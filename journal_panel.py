"""Dispatcher controls for the same verifier used by the command line."""
from datetime import datetime
from pathlib import Path
import sys

from PySide6.QtCore import QProcess, QProcessEnvironment, Qt
from PySide6.QtWidgets import QApplication, QFileDialog, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from event_log import LOG_PATH
from portal_widgets import card, label


class JournalPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.target = Path(LOG_PATH)
        self.report = ""
        self.before = None
        self.process = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING", "utf-8")
        self.process.setProcessEnvironment(env)
        self.process.finished.connect(self.complete)
        self.process.errorOccurred.connect(self.process_error)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 22)
        layout.setSpacing(14)
        layout.addWidget(label("Журнал событий", "heading"))
        desc = label("Проверка хэшей событий и связей между соседними записями.", "description")
        desc.setWordWrap(True)
        layout.addWidget(desc)
        panel = card()
        content = QVBoxLayout(panel)
        content.setContentsMargins(18, 18, 18, 18)
        bar = QHBoxLayout()
        self.run_button = QPushButton("Проверить журнал")
        self.run_button.setObjectName("send")
        self.run_button.clicked.connect(lambda: self.start(LOG_PATH))
        self.select_button = QPushButton("Проверить копию…")
        self.select_button.clicked.connect(self.choose)
        bar.addWidget(self.run_button)
        bar.addWidget(self.select_button)
        bar.addStretch()
        content.addLayout(bar)
        self.source = label(str(self.target), "caption")
        self.source.setWordWrap(True)
        content.addWidget(self.source)
        self.summary = label("Проверка ещё не запускалась.", "section")
        self.summary.setWordWrap(True)
        content.addWidget(self.summary)
        self.detail = label("", "description")
        self.detail.setWordWrap(True)
        self.detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        content.addWidget(self.detail)
        self.copy = QPushButton("Скопировать результат")
        self.copy.setEnabled(False)
        self.copy.clicked.connect(lambda: QApplication.clipboard().setText(self.report))
        content.addWidget(self.copy, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(panel)
        layout.addStretch()

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите копию журнала", str(Path(LOG_PATH).parent),
                                               "Журналы (*.jsonl);;Все файлы (*)")
        if path:
            self.start(path)

    def start(self, path):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return
        self.target = Path(path).resolve()
        self.source.setText(str(self.target))
        self.copy.setEnabled(False)
        try:
            self.before = self.target.stat()
            if self.before.st_size == 0:
                self.result("Журнал пуст", "В файле пока нет событий для проверки.")
                return
        except FileNotFoundError:
            self.result("Файл не найден", "Проверьте путь. Рабочий журнал появится после первого обращения.")
            return
        except OSError as exc:
            self.result("Не удалось открыть журнал", str(exc))
            return
        self.summary.setText("Идёт проверка…")
        self.detail.clear()
        self.run_button.setEnabled(False)
        self.select_button.setEnabled(False)
        interpreter = Path(sys.executable)
        if interpreter.name.lower() == "pythonw.exe":
            interpreter = interpreter.with_name("python.exe")
        self.process.start(str(interpreter), [str(Path(__file__).with_name("verify.py")), str(self.target)])

    def complete(self, code, status):
        output = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace").strip()
        stderr = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace").strip()
        try:
            after = self.target.stat()
        except OSError as exc:
            self.result("Файл стал недоступен", str(exc))
            return
        if (after.st_ino, after.st_mtime_ns, after.st_size) != (
            self.before.st_ino, self.before.st_mtime_ns, self.before.st_size
        ):
            self.result("Журнал изменился во время проверки", "Запустите проверку ещё раз.")
        elif status == QProcess.ExitStatus.NormalExit and code == 0:
            self.result("Цепочка цела", output)
        elif status == QProcess.ExitStatus.NormalExit and code == 1 and output and not stderr:
            self.result("Обнаружена ошибка", output)
        else:
            self.result("Проверка не завершена", output or stderr or "Процесс проверки прерван.")

    def process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.result("Не удалось запустить проверку", self.process.errorString())

    def result(self, title, detail):
        date = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
        self.summary.setText(title)
        self.detail.setText(f"{detail}\n{date}")
        self.report = f"{title}\n{self.target}\n{detail}\n{date}"
        self.run_button.setEnabled(True)
        self.select_button.setEnabled(True)
        self.copy.setEnabled(True)
