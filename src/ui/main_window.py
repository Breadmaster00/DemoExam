from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from services import PermissionDenied, ProductService, ValidationError
from ui.product_form import ProductFormDialog

ROLE_LABELS = {
    "guest": "Гость",
    "client": "Клиент",
    "manager": "Менеджер",
    "admin": "Администратор",
}

SORT_LABELS = {
    "Название": "name",
    "Цена": "price",
    "Остаток": "stock",
}

PLACEHOLDER_CANDIDATES = [
    Path(__file__).resolve().parent.parent / "assets" / "picture.png",
    Path("src/assets/picture.png"),
    Path("assets/picture.png"),
]


def _load_placeholder() -> QPixmap:
    for p in PLACEHOLDER_CANDIDATES:
        if p.exists():
            pix = QPixmap(str(p))
            if not pix.isNull():
                return pix
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.lightGray)
    return pix


class MainWindow(QMainWindow):
    def __init__(self, user: dict):
        super().__init__()
        self.user = user
        self.service = ProductService(user)
        self.setWindowTitle(
            f"RetroGameStore — {ROLE_LABELS.get(user['role'], user['role'])}"
        )
        self.resize(1150, 680)
        self._build()
        self._load_references()
        self._refresh_catalog()

    # ---------- UI ------------------------------------------------------
    def _build(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        header = QHBoxLayout()
        header.addWidget(QLabel(f"Пользователь: <b>{self.user['full_name']}</b>"))
        header.addWidget(QLabel(f"Роль: <b>{ROLE_LABELS.get(self.user['role'])}</b>"))
        header.addStretch()
        if self.user["role"] in ("client", "manager", "admin"):
            orders_btn = QPushButton("Заказы")
            orders_btn.clicked.connect(self._open_orders)
            header.addWidget(orders_btn)
        logout = QPushButton("Выйти")
        logout.clicked.connect(self.close)
        header.addWidget(logout)
        root.addLayout(header)

        filters = QHBoxLayout()
        filters.addWidget(QLabel("Поиск:"))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Артикул или название")
        self.search_edit.textChanged.connect(self._refresh_catalog)
        filters.addWidget(self.search_edit, 2)

        filters.addWidget(QLabel("Категория:"))
        self.category_combo = QComboBox()
        self.category_combo.currentIndexChanged.connect(self._refresh_catalog)
        filters.addWidget(self.category_combo, 1)

        filters.addWidget(QLabel("Производитель:"))
        self.manufacturer_combo = QComboBox()
        self.manufacturer_combo.currentIndexChanged.connect(self._refresh_catalog)
        filters.addWidget(self.manufacturer_combo, 1)

        filters.addWidget(QLabel("Сортировка:"))
        self.sort_combo = QComboBox()
        for label, key in SORT_LABELS.items():
            self.sort_combo.addItem(label, key)
        self.sort_combo.currentIndexChanged.connect(self._refresh_catalog)
        filters.addWidget(self.sort_combo, 1)
        root.addLayout(filters)

        self.table = QTableWidget()
        self.table.setColumnCount(9)
        self.table.setHorizontalHeaderLabels([
            "Фото", "Артикул", "Название", "Категория", "Производитель",
            "Цена, ₽", "Скидка, %", "Остаток", "Итого, ₽",
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(220)
        self.table.setColumnWidth(0, 220)
        self.table.itemSelectionChanged.connect(self._update_actions)
        root.addWidget(self.table, 1)

        actions = QHBoxLayout()
        self.add_btn = QPushButton("Добавить товар")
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
    def _load_references(self) -> None:
        refs = self.service.list_references()

        self.category_combo.blockSignals(True)
        self.category_combo.clear()
        self.category_combo.addItem("Все категории", None)
        for c in refs["categories"]:
            self.category_combo.addItem(c["name"], c["id"])
        self.category_combo.blockSignals(False)

        self.manufacturer_combo.blockSignals(True)
        self.manufacturer_combo.clear()
        self.manufacturer_combo.addItem("Все производители", None)
        for m in refs["manufacturers"]:
            self.manufacturer_combo.addItem(m["name"], m["id"])
        self.manufacturer_combo.blockSignals(False)

    def _refresh_catalog(self) -> None:
        try:
            items = self.service.list_products(
                search=self.search_edit.text().strip(),
                category_id=self.category_combo.currentData(),
                manufacturer_id=self.manufacturer_combo.currentData(),
                sort_by=self.sort_combo.currentData() or "name",
            )
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))
            return

        self.table.setRowCount(0)

        if not items:
            self.status_label.setText("По заданным условиям товары не найдены")
            self._update_actions()
            return

        self.status_label.setText(f"Найдено: {len(items)}")
        placeholder = _load_placeholder()

        for row, p in enumerate(items):
            self.table.insertRow(row)

            img_item = QTableWidgetItem()
            pix = QPixmap(p["image_path"]) if p.get("image_path") else QPixmap()
            if pix.isNull():
                pix = placeholder
            pix = pix.scaled(
                200, 200,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            img_item.setData(Qt.ItemDataRole.DecorationRole, pix)
            img_item.setData(Qt.ItemDataRole.UserRole, p["id"])
            self.table.setItem(row, 0, img_item)

            self.table.setItem(row, 1, QTableWidgetItem(p["article"]))
            self.table.setItem(row, 2, QTableWidgetItem(p["name"]))
            self.table.setItem(row, 3, QTableWidgetItem(p["category_name"]))
            self.table.setItem(row, 4, QTableWidgetItem(p["manufacturer_name"]))
            self.table.setItem(row, 5, QTableWidgetItem(f"{p['price']:.2f}"))
            self.table.setItem(row, 6, QTableWidgetItem(f"{p['discount']:.0f}"))
            self.table.setItem(row, 7, QTableWidgetItem(str(p["stock"])))
            final = p["price"] * (1 - p["discount"] / 100.0)
            self.table.setItem(row, 8, QTableWidgetItem(f"{final:.2f}"))

        self._update_actions()

    def _selected_product_id(self) -> int | None:
        sm = self.table.selectionModel()
        if sm is None:
            return None
        rows = sm.selectedRows()
        if not rows:
            return None
        item = self.table.item(rows[0].row(), 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _update_actions(self) -> None:
        # UX: скрываем кнопки; но реальная защита — в ProductService._require_role
        self.add_btn.setVisible(self.service.can_add())
        self.edit_btn.setVisible(self.service.can_edit())
        self.delete_btn.setVisible(self.service.can_delete())
        has = self._selected_product_id() is not None
        self.edit_btn.setEnabled(has)
        self.delete_btn.setEnabled(has)

    # ---------- обработчики --------------------------------------------
    def _on_add(self) -> None:
        refs = self.service.list_references()
        dlg = ProductFormDialog(self, refs=refs, user=self.user, product=None)
        if dlg.exec():
            self._refresh_catalog()

    def _on_edit(self) -> None:
        pid = self._selected_product_id()
        if pid is None:
            return
        product = self.service.get_product(pid)
        if product is None:
            QMessageBox.warning(self, "Ошибка", "Товар не найден")
            self._refresh_catalog()
            return
        refs = self.service.list_references()
        dlg = ProductFormDialog(self, refs=refs, user=self.user, product=product)
        if dlg.exec():
            self._refresh_catalog()

    def _on_delete(self) -> None:
        pid = self._selected_product_id()
        if pid is None:
            return
        if QMessageBox.question(
            self, "Подтверждение", "Удалить выбранный товар?"
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            self.service.delete_product(pid)
        except PermissionDenied as e:
            QMessageBox.warning(self, "Отказано", str(e))
            return
        except ValidationError as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            return
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))
            return
        self._refresh_catalog()

    def _open_orders(self) -> None:
        from ui.orders_window import OrdersWindow  # lazy import — избегаем цикла
        if getattr(self, "_orders_window", None) is None:
            self._orders_window = OrdersWindow(self.user)
            self._orders_window.setAttribute(
                Qt.WidgetAttribute.WA_DeleteOnClose
            )
            self._orders_window.destroyed.connect(
                lambda *_: setattr(self, "_orders_window", None)
            )
        self._orders_window.show()
        self._orders_window.raise_()
        self._orders_window.activateWindow()