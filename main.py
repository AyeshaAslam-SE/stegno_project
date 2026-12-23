"""Start the Stegno desktop application:  python main.py"""
import sys

from PySide6.QtWidgets import QApplication

from stegno.gui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Stegno")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
