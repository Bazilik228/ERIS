"""Build ERIS for Windows x64 from the current checkout."""
import argparse
from datetime import datetime
import hashlib
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlretrieve
from zipfile import ZipFile, ZIP_DEFLATED

PROJECT = Path(__file__).resolve().parent
PYTHON_URL = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip"
PYTHON_HASH = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"
CACHE = PROJECT / "build" / "portable-win64"
APP_FILES = (
    "access.py", "accounts.py", "agent.py", "ai_client.py", "campus.py", "campus_map.py", "classifier.py",
    "community.py", "event_log.py", "gui.py", "journal_panel.py", "knowledge_base.py", "main.py",
    "portal_store.py", "portal_widgets.py", "resident_agent.py", "resident_store.py", "safety.py",
    "tickets.py", "verify.py", ".env.example",
    "data/dormitories.json", "data/knowledge_base.json", "certs/root_ca.pem",
)
LOCAL_FILES = (
    ".env", "data/portal.sqlite3", "data/events.jsonl", "data/tickets.jsonl", "data/settings.ini",
)
BOOTSTRAP = r"""import ctypes
import os
from pathlib import Path
import sys
import traceback

root = Path(sys.argv[0]).resolve().parent
os.chdir(root)
os.environ["ERIS_PORTABLE"] = "1"
with (root / "data" / "startup.log").open("a", encoding="utf-8") as log:
    if sys.stdout is None:
        sys.stdout = log
    if sys.stderr is None:
        sys.stderr = log
    try:
        from gui import main
        {mode}
        sys.exit(main())
    except Exception:
        traceback.print_exc(file=log)
        ctypes.windll.user32.MessageBoxW(
            None, "Ошибка запуска. Подробности в data\\startup.log.", "ERIS", 0x10,
        )
        sys.exit(1)
"""


def check_python(path):
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == PYTHON_HASH


def fetch_runtime(cache, offline):
    embedded = cache / "python.zip"
    if not check_python(embedded):
        if offline:
            raise ValueError(f"В кэше нет проверенного дистрибутива Python. {embedded}")
        temporary = cache / "python.download"
        urlretrieve(PYTHON_URL, temporary)
        if not check_python(temporary):
            raise ValueError("Контрольная сумма дистрибутива Python не совпала.")
        temporary.replace(embedded)
    return embedded


def fetch_wheels(cache, offline):
    wheels = cache / "wheels"
    wheels.mkdir(exist_ok=True)
    command = [
        sys.executable, "-m", "pip", "download", "--only-binary=:all:",
        "--platform", "win_amd64", "--python-version", "3.12",
        "--dest", str(wheels), "--find-links", str(wheels),
        "-r", str(PROJECT / "requirements-build.txt"),
    ]
    if offline:
        command.append("--no-index")
    subprocess.run(command, check=True)
    return wheels


def copy_file(source, destination, name):
    target = destination / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source / name, target)


def copy_app(stage, previous):
    for name in APP_FILES:
        copy_file(PROJECT, stage, name)
    shutil.copytree(PROJECT / "ui_assets", stage / "ui_assets")
    if previous:
        for name in LOCAL_FILES:
            if (previous / name).is_file():
                copy_file(previous, stage, name)


def make_launcher(stage, wheel, name, desk=False):
    with ZipFile(wheel) as source:
        launcher = source.read("distlib/w64.exe")
    if "<launcher_dir>".encode("utf-16le") not in launcher:
        raise ValueError("Этот загрузчик не поддерживает переносимый путь.")
    script = BOOTSTRAP.format(mode='sys.argv.append("--desk")' if desk else "pass")
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as bundle:
        bundle.writestr("__main__.py", script)
    shebang = b"#!<launcher_dir>\\_runtime\\pythonw.exe\n"
    (stage / name).write_bytes(launcher + shebang + buffer.getvalue())


def build(cache, previous, offline):
    cache.mkdir(parents=True, exist_ok=True)
    embedded = fetch_runtime(cache, offline)
    wheels = fetch_wheels(cache, offline)
    dist = PROJECT / "dist"
    dist.mkdir(exist_ok=True)
    destination = dist / datetime.now().strftime("ERIS-%Y%m%d-%H%M%S-%f")
    with tempfile.TemporaryDirectory(prefix=".eris-build-", dir=dist) as temporary:
        stage = Path(temporary) / "ERIS"
        runtime = stage / "_runtime"
        copy_app(stage, previous)
        with ZipFile(embedded) as package:
            package.extractall(runtime)
        (runtime / "python312._pth").write_text(
            "python312.zip\n.\nLib/site-packages\n..\n", encoding="ascii",
        )
        installed = runtime / "Lib" / "site-packages"
        args = [
            sys.executable, "-m", "pip", "install", "--no-compile", "--no-index",
            "--find-links", str(wheels), "--only-binary=:all:", "--platform", "win_amd64",
            "--python-version", "3.12", "--target", str(installed),
            "-r", str(PROJECT / "requirements-build.txt"),
        ]
        subprocess.run(args, check=True)
        launcher = next(wheels.glob("distlib-0.4.4-*.whl"))
        make_launcher(stage, launcher, "ERIS.exe")
        make_launcher(stage, launcher, "ERIS Dispatcher.exe", desk=True)
        stage.rename(destination)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="previous", type=Path, help="Старая папка ERIS для переноса данных.")
    parser.add_argument("--offline", action="store_true", help="Использовать скачанные зависимости.")
    args = parser.parse_args()
    previous = args.previous.resolve() if args.previous else None
    if previous and not (previous / "data").is_dir():
        parser.error("В указанной папке нет каталога data.")
    try:
        destination = build(CACHE, previous, args.offline)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Сборка остановилась. {exc}\n")
    print(f"Готово. {destination}")


if __name__ == "__main__":
    main()
