from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QButtonGroup, QHBoxLayout, QLabel, QMainWindow, QPushButton, QScrollArea,
    QStackedWidget, QVBoxLayout, QWidget,
)

from stegno import __version__
from stegno.gui import pages, settings, theme, visuals

NAV = [("Dashboard", "home"), ("Hide message", "lock"), ("Extract message", "unlock"),
       ("Analyze file", "search"), ("History", "clock"), ("Security info", "shieldcheck"),
       ("Settings", "gear"), ("About", "info")]


def _nav_icon(name):
    icon = QIcon()
    icon.addPixmap(visuals.icon_pixmap(name, "#CFC6F3"), QIcon.Normal, QIcon.Off)
    icon.addPixmap(visuals.icon_pixmap(name, "#FFFFFF"), QIcon.Normal, QIcon.On)
    return icon


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        theme.set_current(settings.theme_name())
        self.setWindowTitle("Stegno - Secure Image Steganography")
        self.resize(1200, 800)
        self.setMinimumSize(1020, 700)
        self.setStyleSheet(theme.build_qss())

        root = QWidget()
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(240)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 22, 0, 18)
        sl.setSpacing(0)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(20, 0, 16, 18)
        brand_row.setSpacing(12)
        self.logo = QLabel()
        self.logo.setPixmap(visuals.logo_pixmap())
        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        brand = QLabel("Stegno")
        brand.setObjectName("brand")
        sub = QLabel("Encrypt. Hide. Detect.")
        sub.setObjectName("brandsub")
        brand_col.addWidget(brand)
        brand_col.addWidget(sub)
        brand_row.addWidget(self.logo)
        brand_row.addLayout(brand_col)
        sl.addLayout(brand_row)

        self.page_widgets = [
            ("Dashboard", pages.DashboardPage(self)), ("Hide message", pages.EncodePage()),
            ("Extract message", pages.DecodePage()), ("Analyze file", pages.AnalyzePage()),
            ("History", pages.HistoryPage()), ("Security info", pages.security_page()),
            ("Settings", pages.SettingsPage(self)), ("About", pages.about_page()),
        ]
        self.stack = QStackedWidget()
        self.stack.setObjectName("content")
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for i, ((name, page), (_, icon)) in enumerate(zip(self.page_widgets, NAV)):
            b = QPushButton("  " + name)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setIcon(_nav_icon(icon))
            b.setIconSize(QSize(20, 20))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, idx=i: self.go(idx))
            self.group.addButton(b, i)
            sl.addWidget(b)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            self.stack.addWidget(scroll)
        sl.addStretch()
        pill = QLabel("Works fully offline")
        pill.setObjectName("sidepill")
        pill.setAlignment(Qt.AlignCenter)
        pill.setContentsMargins(0, 0, 0, 0)
        wrap = QHBoxLayout()
        wrap.setContentsMargins(18, 0, 18, 8)
        wrap.addWidget(pill)
        sl.addLayout(wrap)
        ver = QLabel(f"v{__version__}")
        ver.setObjectName("brandsub")
        ver.setContentsMargins(22, 0, 0, 0)
        sl.addWidget(ver)

        row.addWidget(side)
        row.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.go(0)

    def page(self, index):
        return self.page_widgets[index][1]

    def apply_theme(self, name):
        theme.set_current(name)
        settings.set_theme_name(name)
        self.setStyleSheet(theme.build_qss())
        self.logo.setPixmap(visuals.logo_pixmap())
        self.page(0).hero.update()

    def go(self, index):
        self.group.button(index).setChecked(True)
        self.stack.setCurrentIndex(index)
        self.page(index).refresh()
