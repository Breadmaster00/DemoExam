from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from services import OrderService, PermissionDenied, ValidationError
from ui.order_form import OrderFormDialog

ROLE_LABELS = {
    "guest": "Гость",
    "client": "Клиент",
    "manager": "Менеджер",
    "admin": "Администратор",
}


class OrdersWindow(QMainWindow):
    def __init__(self, user: dict):
        super().__init__()
        self.user = user
        self.service = OrderService(user)
        self.setWindowTitle("Заказы — RetroGameStore")
        self.resize(1200, 650)
        self._build()
        self._refresh_orders()

    # ---------- UI ------------------------------------------------------
    def _build(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        header = QHBoxLayout()
        header.addWidget(QLabel(f"Пользователь: <b>{self.user['full_name']}</b>"))
        header.addWidget(QLabel(
            f"Роль: <b>{ROLE_LABELS.get(self.user['role'], self.user['role'])}</b>"
        ))
        header.addStretch()
        root.addLayout(header)

        filters = QHBoxLayout()
        filters.addWidget(QLabel("Поиск:"))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Номер заказа или ФИО клиента")
        self.search_edit.textChanged.connect(self._refresh_orders)
        filters.addWidget(self.search_edit, 2)

        filters.addWidget(QLabel("Статус:"))
        self.status_combo = QComboBox()
        self.status_combo.addItem("Все статусы", None)
        for s in OrderService.STATUSES:
            self.status_combo.addItem(s, s)
        self.status_combo.currentIndexChanged.connect(self._refresh_orders)
        filters.addWidget(self.status_combo, 1)
        root.addLayout(filters)

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "Номер", "Клиент", "Пункт выдачи", "Дата заказа",
            "План. выдача", "Статус", "Состав заказа",
        ])
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.horizontalHeader().setSectionResizeMode(
            6, QHeaderView.ResizeMode.Stretch
        )
        self.table.itemSelectionChanged.connect(self._update_actions)
        root.addWidget(self.table, 1)

        actions = QHBoxLayout()
        self.add_btn = QPushButton("Новый заказ")
        self.add_btn.clicked.connect(self._on_add)
        actions.addWidget(self.add_btn)

        self.edit_btn = QPushButton("Редактировать")
        self.edit_btn.clicked.connect(self._on_edit)
        actions.addWidget(self.edit_btn)

        self.delete_btn = QPushButton("Удалить")
        self.delete_btn.clicked.connect(self._on_delete)
        actions.addWidget(self.delete_btn)

        actions.addStretch()
        self.status_label = QLabel("")
        actions.addWidget(self.status_label)
        root.addLayout(actions)

    # ---------- данные --------------------------------------------------
    def _refresh_orders(self) -> None:
        try:
            orders = self.service.list_orders(
                search=self.search_edit.text().strip(),
                status=self.status_combo.currentData(),
            )
        except PermissionDenied as e:
            QMessageBox.warning(self, "Отказано", str(e))
            self.close()
            return
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))
            return

        self.table.setRowCount(0)

        if not orders:
            self.status_label.setText("По заданным условиям заказы не найдены")
            self._update_actions()
            return

        self.status_label.setText(f"Найдено: {len(orders)}")

        for row, o in enumerate(orders):
            self.table.insertRow(row)

            first = QTableWidgetItem(o["order_number"])
            first.setData(Qt.ItemDataRole.UserRole, o["id"])
            self.table.setItem(row, 0, first)

            self.table.setItem(row, 1, QTableWidgetItem(o["client_name"]))
            self.table.setItem(row, 2, QTableWidgetItem(o["pickup_point_address"]))
            self.table.setItem(row, 3, QTableWidgetItem(o["order_date"]))
            self.table.setItem(row, 4, QTableWidgetItem(o["planned_issue_date"]))
            self.table.setItem(row, 5, QTableWidgetItem(o["status"]))
            self.table.setItem(row, 6, QTableWidgetItem(o["items_summary"] or "—"))

        self._update_actions()

    def _selected_order_id(self) -> int | None:
        sm = self.table.selectionModel()
        if sm is None or not sm.selectedRows():
            return None
        row = sm.selectedRows()[0].row()
        item = self.table.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _update_actions(self) -> None:
        # UX: скрываем кнопки; реальная защита — в OrderService._require_role
        can_manage = self.service.can_manage()
        self.add_btn.setVisible(can_manage)
        self.edit_btn.setVisible(can_manage)
        self.delete_btn.setVisible(can_manage)
        has = self._selected_order_id() is not None
        self.edit_btn.setEnabled(has)
        self.delete_btn.setEnabled(has)

    # ---------- обработчики --------------------------------------------
    def _on_add(self) -> None:
        dlg = OrderFormDialog(self, self.user, order=None)
        if dlg.exec():
            self._refresh_orders()

    def _on_edit(self) -> None:
        oid = self._selected_order_id()
        if oid is None:
            return
        try:
            order = self.service.get_order(oid)
        except PermissionDenied as e:
            QMessageBox.warning(self, "Отказано", str(e))
            return
        if order is None:
            QMessageBox.warning(self, "Ошибка", "Заказ не найден")
            self._refresh_orders()
            return
        dlg = OrderFormDialog(self, self.user, order=order)
        if dlg.exec():
            self._refresh_orders()

    def _on_delete(self) -> None:
        oid = self._selected_order_id()
        if oid is None:
            return
        if QMessageBox.question(
            self,
            "Подтверждение",
            "Удалить выбранный заказ?\nВсе позиции заказа будут удалены.",
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            self.service.delete_order(oid)
        except PermissionDenied as e:
            QMessageBox.warning(self, "Отказано", str(e))
            return
        except ValidationError as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            return
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))
            return
        self._refresh_orders()