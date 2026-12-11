from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPushButton, QVBoxLayout,
)

from auth import authenticate, guest_login


class LoginWindow(QDialog):
    def __init__(self):
        super().__init__()
        self.user: dict | None = None
        self.setWindowTitle("Авторизация — RetroGameStore")
        self.setMinimumWidth(380)
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)

        title = QLabel("Вход в систему")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        root.addWidget(title)

        root.addWidget(QLabel("Логин:"))
        self.login_edit = QLineEdit()
        self.login_edit.setPlaceholderText("admin / manager / client")
        root.addWidget(self.login_edit)

        root.addWidget(QLabel("Пароль:"))
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        root.addWidget(self.password_edit)

        buttons = QHBoxLayout()
        self.login_btn = QPushButton("Войти")
        self.login_btn.clicked.connect(self._on_login)
        buttons.addWidget(self.login_btn)

        self.guest_btn = QPushButton("Войти как гость")
        self.guest_btn.clicked.connect(self._on_guest)
        buttons.addWidget(self.guest_btn)
        root.addLayout(buttons)

        self.login_edit.returnPressed.connect(self._on_login)
        self.password_edit.returnPressed.connect(self._on_login)

    def _on_login(self) -> None:
        login = self.login_edit.text().strip()
        password = self.password_edit.text()
        if not login:
            QMessageBox.warning(self, "Ошибка", "Введите логин")
            return
        user = authenticate(login, password)
        if user is None:
            QMessageBox.warning(self, "Ошибка", "Неверный логин или пароль")
            self.password_edit.clear()
            self.password_edit.setFocus()
            return
        self.user = user
        self.accept()

    def _on_guest(self) -> None:
        self.user = guest_login()
        self.accept()