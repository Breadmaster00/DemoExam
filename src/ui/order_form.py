from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QDateEdit, QDialog, QDoubleSpinBox,
    QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMessageBox, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
    QVBoxLayout,
)

from services import OrderService, PermissionDenied, ValidationError


class OrderItemDialog(QDialog):
    """Диалог одной позиции заказа."""

    def __init__(self, parent, products: list[dict], item: dict | None = None):
        super().__init__(parent)
        self.products = products
        self.setWindowTitle("Позиция заказа")
        self.setMinimumWidth(420)

        root = QVBoxLayout(self)
        form = QFormLayout()

        self.product_combo = QComboBox()
        for p in products:
            self.product_combo.addItem(f"{p['article']} — {p['name']}", p["id"])
        form.addRow("Товар *:", self.product_combo)

        self.quantity_spin = QSpinBox()
        self.quantity_spin.setRange(1, 1_000_000)
        self.quantity_spin.setValue(1)
        form.addRow("Количество *:", self.quantity_spin)

        self.price_spin = QDoubleSpinBox()
        self.price_spin.setRange(0.01, 10_000_000)
        self.price_spin.setDecimals(2)
        self.price_spin.setSuffix(" ₽")
        form.addRow("Цена на момент заказа *:", self.price_spin)

        root.addLayout(form)

        self.product_combo.currentIndexChanged.connect(self._on_product_changed)
        self._on_product_changed()  # стартовая подстановка цены

        buttons = QHBoxLayout()
        buttons.addStretch()
        ok = QPushButton("OK")
        ok.clicked.connect(self._on_ok)
        buttons.addWidget(ok)
        cancel = QPushButton("Отмена")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        root.addLayout(buttons)

        if item:
            idx = self.product_combo.findData(item["product_id"])
            if idx >= 0:
                self.product_combo.setCurrentIndex(idx)
            self.quantity_spin.setValue(int(item["quantity"]))
            # Перекрываем автоподстановку исходной ценой
            self.price_spin.setValue(float(item["price_at_order"]))

    def _on_product_changed(self) -> None:
        pid = self.product_combo.currentData()
        for p in self.products:
            if p["id"] == pid:
                self.price_spin.setValue(float(p["price"]))
                return

    def _on_ok(self) -> None:
        if self.quantity_spin.value() <= 0:
            QMessageBox.warning(self, "Ошибка", "Количество должно быть больше нуля")
            return
        if self.price_spin.value() <= 0:
            QMessageBox.warning(self, "Ошибка", "Цена должна быть больше нуля")
            return
        self.accept()

    def get_data(self) -> dict:
        return {
            "product_id": self.product_combo.currentData(),
            "quantity": self.quantity_spin.value(),
            "price_at_order": self.price_spin.value(),
        }


class OrderFormDialog(QDialog):
    """Форма создания/редактирования заказа (только администратор)."""

    def __init__(self, parent, user: dict, order: dict | None = None):
        super().__init__(parent)
        self.user = user
        self.service = OrderService(user)
        self.order = order
        self.setWindowTitle("Редактирование заказа" if order else "Новый заказ")
        self.setMinimumSize(780, 640)

        self.clients = self.service.list_clients()
        self.pickup_points = self.service.list_pickup_points()
        self.products = self.service.list_products()
        self._products_by_id = {p["id"]: p for p in self.products}

        self.items: list[dict] = []

        self._build()
        if order:
            self._fill(order)
        self._refresh_items_table()

    # ---------- UI ------------------------------------------------------
    def _build(self) -> None:
        root = QVBoxLayout(self)
        form = QFormLayout()

        self.order_number_edit = QLineEdit()
        self.order_number_edit.setPlaceholderText("напр. ORD-004")
        form.addRow("Номер заказа *:", self.order_number_edit)

        self.client_combo = QComboBox()
        for c in self.clients:
            self.client_combo.addItem(c["full_name"], c["id"])
        form.addRow("Клиент *:", self.client_combo)

        self.pickup_combo = QComboBox()
        for pp in self.pickup_points:
            self.pickup_combo.addItem(pp["address"], pp["id"])
        form.addRow("Пункт выдачи *:", self.pickup_combo)

        self.order_date_edit = QDateEdit(QDate.currentDate())
        self.order_date_edit.setCalendarPopup(True)
        self.order_date_edit.setDisplayFormat("yyyy-MM-dd")
        form.addRow("Дата заказа *:", self.order_date_edit)

        self.planned_date_edit = QDateEdit(QDate.currentDate())
        self.planned_date_edit.setCalendarPopup(True)
        self.planned_date_edit.setDisplayFormat("yyyy-MM-dd")
        form.addRow("Плановая дата выдачи *:", self.planned_date_edit)

        self.status_combo = QComboBox()
        for s in OrderService.STATUSES:
            self.status_combo.addItem(s)
        form.addRow("Статус *:", self.status_combo)

        root.addLayout(form)
        root.addWidget(QLabel("<b>Позиции заказа</b>"))

        self.items_table = QTableWidget()
        self.items_table.setColumnCount(4)
        self.items_table.setHorizontalHeaderLabels(
            ["Товар", "Количество", "Цена, ₽", "Сумма, ₽"]
        )
        self.items_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.items_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.items_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.items_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        root.addWidget(self.items_table, 1)

        items_actions = QHBoxLayout()
        add_btn = QPushButton("Добавить позицию")
        add_btn.clicked.connect(self._on_add_item)
        items_actions.addWidget(add_btn)

        edit_btn = QPushButton("Редактировать позицию")
        edit_btn.clicked.connect(self._on_edit_item)
        items_actions.addWidget(edit_btn)

        remove_btn = QPushButton("Удалить позицию")
        remove_btn.clicked.connect(self._on_remove_item)
        items_actions.addWidget(remove_btn)

        items_actions.addStretch()
        self.total_label = QLabel("Итого: 0.00 ₽")
        self.total_label.setStyleSheet("font-weight: bold;")
        items_actions.addWidget(self.total_label)
        root.addLayout(items_actions)

        buttons = QHBoxLayout()
        buttons.addStretch()
        save = QPushButton("Сохранить")
        save.clicked.connect(self._on_save)
        buttons.addWidget(save)

        cancel = QPushButton("Отмена")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        root.addLayout(buttons)

    # ---------- данные --------------------------------------------------
    def _fill(self, order: dict) -> None:
        self.order_number_edit.setText(order["order_number"])

        idx = self.client_combo.findData(order["client_id"])
        if idx >= 0:
            self.client_combo.setCurrentIndex(idx)

        idx = self.pickup_combo.findData(order["pickup_point_id"])
        if idx >= 0:
            self.pickup_combo.setCurrentIndex(idx)

        self.order_date_edit.setDate(
            QDate.fromString(order["order_date"], "yyyy-MM-dd")
        )
        self.planned_date_edit.setDate(
            QDate.fromString(order["planned_issue_date"], "yyyy-MM-dd")
        )

        idx = self.status_combo.findText(order["status"])
        if idx >= 0:
            self.status_combo.setCurrentIndex(idx)

        self.items = [
            {
                "product_id": it["product_id"],
                "quantity": it["quantity"],
                "price_at_order": it["price_at_order"],
            }
            for it in order.get("items", [])
        ]

    def _refresh_items_table(self) -> None:
        self.items_table.setRowCount(0)
        total = 0.0
        for row, it in enumerate(self.items):
            self.items_table.insertRow(row)
            prod = self._products_by_id.get(it["product_id"], {})
            self.items_table.setItem(
                row, 0,
                QTableWidgetItem(f"{prod.get('article', '?')} — {prod.get('name', '?')}")
            )
            self.items_table.setItem(row, 1, QTableWidgetItem(str(it["quantity"])))
            self.items_table.setItem(
                row, 2, QTableWidgetItem(f"{it['price_at_order']:.2f}")
            )
            row_sum = it["quantity"] * it["price_at_order"]
            self.items_table.setItem(row, 3, QTableWidgetItem(f"{row_sum:.2f}"))
            total += row_sum
        self.total_label.setText(f"Итого: {total:.2f} ₽")

    # ---------- обработчики --------------------------------------------
    def _on_add_item(self) -> None:
        if not self.products:
            QMessageBox.warning(self, "Ошибка", "Нет доступных товаров")
            return
        dlg = OrderItemDialog(self, self.products)
        if dlg.exec():
            self.items.append(dlg.get_data())
            self._refresh_items_table()

    def _on_edit_item(self) -> None:
        sm = self.items_table.selectionModel()
        if sm is None or not sm.selectedRows():
            QMessageBox.information(self, "Подсказка", "Выберите позицию")
            return
        row = sm.selectedRows()[0].row()
        dlg = OrderItemDialog(self, self.products, item=self.items[row])
        if dlg.exec():
            self.items[row] = dlg.get_data()
            self._refresh_items_table()

    def _on_remove_item(self) -> None:
        sm = self.items_table.selectionModel()
        if sm is None or not sm.selectedRows():
            QMessageBox.information(self, "Подсказка", "Выберите позицию")
            return
        row = sm.selectedRows()[0].row()
        del self.items[row]
        self._refresh_items_table()

    def _collect(self) -> dict:
        return {
            "order_number": self.order_number_edit.text().strip(),
            "client_id": self.client_combo.currentData(),
            "pickup_point_id": self.pickup_combo.currentData(),
            "order_date": self.order_date_edit.date().toString("yyyy-MM-dd"),
            "planned_issue_date": self.planned_date_edit.date().toString("yyyy-MM-dd"),
            "status": self.status_combo.currentText(),
            "items": list(self.items),
        }

    def _on_save(self) -> None:
        data = self._collect()
        try:
            if self.order:
                self.service.update_order(self.order["id"], data)
            else:
                self.service.add_order(data)
        except PermissionDenied as e:
            QMessageBox.warning(self, "Отказано", str(e))
            return
        except ValidationError as e:
            QMessageBox.warning(self, "Ошибка валидации", str(e))
            return
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))
            return
        self.accept()