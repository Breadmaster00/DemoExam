from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLineEdit, QMessageBox, QPushButton, QSpinBox,
    QTextEdit, QVBoxLayout,
)

from services import PermissionDenied, ProductService, ValidationError


class ProductFormDialog(QDialog):
    def __init__(self, parent, refs: dict, user: dict, product: dict | None = None):
        super().__init__(parent)
        self.refs = refs
        self.user = user
        self.service = ProductService(user)
        self.product = product
        self.setWindowTitle("Редактирование товара" if product else "Новый товар")
        self.setMinimumWidth(500)
        self._build()
        if product:
            self._fill(product)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        form = QFormLayout()

        self.article_edit = QLineEdit()
        self.article_edit.setPlaceholderText("Уникальный артикул, напр. NES-001")
        form.addRow("Артикул *:", self.article_edit)

        self.name_edit = QLineEdit()
        form.addRow("Наименование *:", self.name_edit)

        self.description_edit = QTextEdit()
        self.description_edit.setMaximumHeight(80)
        form.addRow("Описание:", self.description_edit)

        self.category_combo = QComboBox()
        for c in self.refs["categories"]:
            self.category_combo.addItem(c["name"], c["id"])
        form.addRow("Категория *:", self.category_combo)

        self.manufacturer_combo = QComboBox()
        for m in self.refs["manufacturers"]:
            self.manufacturer_combo.addItem(m["name"], m["id"])
        form.addRow("Производитель *:", self.manufacturer_combo)

        self.supplier_combo = QComboBox()
        for s in self.refs["suppliers"]:
            self.supplier_combo.addItem(s["name"], s["id"])
        form.addRow("Поставщик *:", self.supplier_combo)

        self.price_spin = QDoubleSpinBox()
        self.price_spin.setRange(0.01, 1_000_000)
        self.price_spin.setDecimals(2)
        self.price_spin.setValue(100.0)
        self.price_spin.setSuffix(" ₽")
        form.addRow("Цена *:", self.price_spin)

        self.unit_edit = QLineEdit("шт.")
        form.addRow("Единица измерения:", self.unit_edit)

        self.stock_spin = QSpinBox()
        self.stock_spin.setRange(0, 1_000_000)
        form.addRow("Количество на складе:", self.stock_spin)

        self.discount_spin = QDoubleSpinBox()
        self.discount_spin.setRange(0, 90)
        self.discount_spin.setDecimals(0)
        self.discount_spin.setSuffix(" %")
        form.addRow("Скидка:", self.discount_spin)

        img_row = QHBoxLayout()
        self.image_edit = QLineEdit()
        self.image_edit.setPlaceholderText("Необязательно; иначе — заглушка")
        img_row.addWidget(self.image_edit, 1)
        browse = QPushButton("...")
        browse.clicked.connect(self._on_browse)
        img_row.addWidget(browse)
        form.addRow("Изображение:", img_row)

        root.addLayout(form)

        buttons = QHBoxLayout()
        buttons.addStretch()
        save = QPushButton("Сохранить")
        save.clicked.connect(self._on_save)
        buttons.addWidget(save)
        cancel = QPushButton("Отмена")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        root.addLayout(buttons)

    def _fill(self, p: dict) -> None:
        self.article_edit.setText(p.get("article") or "")
        self.name_edit.setText(p.get("name") or "")
        self.description_edit.setPlainText(p.get("description") or "")
        self._select(self.category_combo, p.get("category_id"))
        self._select(self.manufacturer_combo, p.get("manufacturer_id"))
        self._select(self.supplier_combo, p.get("supplier_id"))
        self.price_spin.setValue(float(p.get("price") or 0))
        self.unit_edit.setText(p.get("unit") or "шт.")
        self.stock_spin.setValue(int(p.get("stock") or 0))
        self.discount_spin.setValue(float(p.get("discount") or 0))
        self.image_edit.setText(p.get("image_path") or "")

    @staticmethod
    def _select(combo: QComboBox, value) -> None:
        idx = combo.findData(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    def _on_browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Выбрать изображение", "",
            "Изображения (*.png *.jpg *.jpeg)",
        )
        if path:
            self.image_edit.setText(path)

    def _collect(self) -> dict:
        return {
            "article": self.article_edit.text().strip(),
            "name": self.name_edit.text().strip(),
            "description": self.description_edit.toPlainText().strip(),
            "category_id": self.category_combo.currentData(),
            "manufacturer_id": self.manufacturer_combo.currentData(),
            "supplier_id": self.supplier_combo.currentData(),
            "price": self.price_spin.value(),
            "unit": self.unit_edit.text().strip() or "шт.",
            "stock": self.stock_spin.value(),
            "discount": self.discount_spin.value(),
            "image_path": self.image_edit.text().strip() or None,
        }

    def _on_save(self) -> None:
        data = self._collect()
        try:
            if self.product:
                self.service.update_product(self.product["id"], data)
            else:
                self.service.add_product(data)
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