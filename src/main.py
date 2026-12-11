import sys
from pathlib import Path

from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

from db import DB_PATH
from ui.login_window import LoginWindow
from ui.main_window import MainWindow
from PyQt6.QtGui import QFont 


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    font = QFont("Cascadia Code", 13)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    app.setFont(font)

    if not DB_PATH.exists():
        QMessageBox.critical(
            None, "База данных не найдена",
            f"Не найден файл БД:\n{DB_PATH}\n\n"
            "Сначала выполните create_tables.sql и seed.sql.",
        )
        return 1

    login = LoginWindow()
    if login.exec() != QDialog.DialogCode.Accepted or login.user is None:
        return 0

    window = MainWindow(login.user)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())