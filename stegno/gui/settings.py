import os
from pathlib import Path

from PySide6.QtCore import QSettings

from stegno.utils import history


def _s() -> QSettings:
    return QSettings(str(history.home() / "settings.ini"), QSettings.IniFormat)


def output_dir() -> str:
    default = str(Path.home() / "Pictures") if (Path.home() / "Pictures").is_dir() else str(Path.home())
    d = _s().value("output_dir", default)
    return d if os.path.isdir(d) else default


def set_output_dir(path: str) -> None:
    _s().setValue("output_dir", path)


def theme_name() -> str:
    return str(_s().value("theme", "Aurora"))


def set_theme_name(name: str) -> None:
    _s().setValue("theme", name)
