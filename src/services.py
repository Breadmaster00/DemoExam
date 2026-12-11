import sqlite3

from db import get_connection


class PermissionDenied(Exception):
    pass


class ValidationError(Exception):
    pass


class ProductService:
    """Сервис товаров. Права проверяются здесь, а не только в UI."""

    def __init__(self, user: dict):
        self.user = user

    # --- проверки прав -------------------------------------------------
    def _require_role(self, *roles: str) -> None:
        if self.user.get("role") not in roles:
            raise PermissionDenied("Недостаточно прав для выполнения действия")

    def can_add(self) -> bool:
        return self.user["role"] in ("manager", "admin")

    def can_edit(self) -> bool:
        return self.user["role"] in ("manager", "admin")

    def can_delete(self) -> bool:
        return self.user["role"] == "admin"

    # --- справочники ---------------------------------------------------
    def list_references(self) -> dict:
        con = get_connection()
        try:
            cats = con.execute("SELECT id, name FROM categories ORDER BY name").fetchall()
            mans = con.execute("SELECT id, name FROM manufacturers ORDER BY name").fetchall()
            sups = con.execute("SELECT id, name FROM suppliers ORDER BY name").fetchall()
        finally:
            con.close()
        return {
            "categories": [dict(r) for r in cats],
            "manufacturers": [dict(r) for r in mans],
            "suppliers": [dict(r) for r in sups],
        }

    # --- каталог (доступен всем ролям) ---------------------------------
    def list_products(
        self,
        search: str = "",
        category_id: int | None = None,
        manufacturer_id: int | None = None,
        sort_by: str = "name",
    ) -> list[dict]:
        sql = """
            SELECT p.id, p.article, p.name, p.description,
                   p.category_id, c.name AS category_name,
                   p.manufacturer_id, m.name AS manufacturer_name,
                   p.supplier_id, s.name AS supplier_name,
                   p.price, p.unit, p.stock, p.discount, p.image_path
            FROM products p
            JOIN categories    c ON c.id = p.category_id
            JOIN manufacturers m ON m.id = p.manufacturer_id
            JOIN suppliers     s ON s.id = p.supplier_id
            WHERE 1=1
        """
        params: list = []
        if search:
            sql += " AND (p.article LIKE ? OR p.name LIKE ?)"
            like = f"%{search}%"
            params += [like, like]
        if category_id:
            sql += " AND p.category_id = ?"
            params.append(category_id)
        if manufacturer_id:
            sql += " AND p.manufacturer_id = ?"
            params.append(manufacturer_id)
        sort_map = {"name": "p.name", "price": "p.price", "stock": "p.stock"}
        col = sort_map.get(sort_by, "p.name")
        sql += f" ORDER BY {col} ASC"

        con = get_connection()
        try:
            rows = con.execute(sql, params).fetchall()
        finally:
            con.close()
        return [dict(r) for r in rows]

    def get_product(self, product_id: int) -> dict | None:
        con = get_connection()
        try:
            row = con.execute(
                "SELECT * FROM products WHERE id = ?", (product_id,)
            ).fetchone()
        finally:
            con.close()
        return dict(row) if row else None

    # --- валидация (общая для add/update) ------------------------------
    def _validate(self, data: dict) -> None:
        errors: list[str] = []

        article = (data.get("article") or "").strip()
        name = (data.get("name") or "").strip()
        if not article:
            errors.append("Артикул обязателен")
        if not name:
            errors.append("Наименование обязательно")

        try:
            price = float(data.get("price"))
            if price <= 0:
                errors.append("Цена должна быть больше нуля")
        except (TypeError, ValueError):
            errors.append("Цена должна быть числом")

        try:
            stock = int(data.get("stock"))
            if stock < 0:
                errors.append("Количество не может быть отрицательным")
        except (TypeError, ValueError):
            errors.append("Количество должно быть целым числом")

        try:
            discount = float(data.get("discount", 0) or 0)
            if not (0 <= discount <= 90):
                errors.append("Скидка должна быть от 0 до 90 %")
        except (TypeError, ValueError):
            errors.append("Скидка должна быть числом")

        if not data.get("category_id"):
            errors.append("Категория обязательна")
        if not data.get("manufacturer_id"):
            errors.append("Производитель обязателен")
        if not data.get("supplier_id"):
            errors.append("Поставщик обязателен")

        if errors:
            raise ValidationError("\n".join(errors))

    # --- добавление / редактирование -----------------------------------
    def add_product(self, data: dict) -> None:
        self._require_role("manager", "admin")
        self._validate(data)
        con = get_connection()
        try:
            try:
                con.execute(
                    """INSERT INTO products
                       (article, name, description, category_id,
                        manufacturer_id, supplier_id, price, unit,
                        stock, discount, image_path)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        data["article"].strip(),
                        data["name"].strip(),
                        (data.get("description") or "").strip() or None,
                        data["category_id"],
                        data["manufacturer_id"],
                        data["supplier_id"],
                        float(data["price"]),
                        (data.get("unit") or "шт.").strip(),
                        int(data["stock"]),
                        float(data.get("discount") or 0),
                        data.get("image_path") or None,
                    ),
                )
                con.commit()
            except sqlite3.IntegrityError as e:
                con.rollback()
                if "UNIQUE" in str(e).upper():
                    raise ValidationError("Артикул должен быть уникальным")
                raise
        finally:
            con.close()

    def update_product(self, product_id: int, data: dict) -> None:
        self._require_role("manager", "admin")
        self._validate(data)
        con = get_connection()
        try:
            try:
                cur = con.execute(
                    """UPDATE products SET
                         article = ?, name = ?, description = ?,
                         category_id = ?, manufacturer_id = ?, supplier_id = ?,
                         price = ?, unit = ?, stock = ?, discount = ?, image_path = ?
                       WHERE id = ?""",
                    (
                        data["article"].strip(),
                        data["name"].strip(),
                        (data.get("description") or "").strip() or None,
                        data["category_id"],
                        data["manufacturer_id"],
                        data["supplier_id"],
                        float(data["price"]),
                        (data.get("unit") or "шт.").strip(),
                        int(data["stock"]),
                        float(data.get("discount") or 0),
                        data.get("image_path") or None,
                        product_id,
                    ),
                )
                if cur.rowcount == 0:
                    raise ValidationError("Товар не найден")
                con.commit()
            except sqlite3.IntegrityError as e:
                con.rollback()
                if "UNIQUE" in str(e).upper():
                    raise ValidationError("Артикул должен быть уникальным")
                raise
        finally:
            con.close()

    # --- удаление (только admin + проверка заказов) --------------------
    def delete_product(self, product_id: int) -> None:
        self._require_role("admin")
        con = get_connection()
        try:
            used = con.execute(
                "SELECT COUNT(*) FROM order_items WHERE product_id = ?",
                (product_id,),
            ).fetchone()[0]
            if used > 0:
                raise ValidationError(
                    "Нельзя удалить товар: он присутствует в заказах"
                )
            try:
                cur = con.execute("DELETE FROM products WHERE id = ?", (product_id,))
                if cur.rowcount == 0:
                    raise ValidationError("Товар не найден")
                con.commit()
            except sqlite3.IntegrityError:
                con.rollback()
                raise ValidationError(
                    "Нельзя удалить товар: он присутствует в заказах"
                )
        finally:
            con.close()

# =====================================================================
# МОДУЛЬ 4. ЗАКАЗЫ
# =====================================================================

class OrderService:
    """Сервис заказов. Права проверяются в логике, а не только в UI."""

    STATUSES = ["Новый", "В обработке", "Готов к выдаче", "Выдан", "Отменён"]

    def __init__(self, user: dict):
        self.user = user

    def _require_role(self, *roles: str) -> None:
        if self.user.get("role") not in roles:
            raise PermissionDenied("Недостаточно прав для выполнения действия")

    # --- права ----------------------------------------------------------
    def can_view(self) -> bool:
        return self.user["role"] in ("client", "manager", "admin")

    def can_manage(self) -> bool:
        return self.user["role"] == "admin"

    # --- справочники ----------------------------------------------------
    def list_clients(self) -> list[dict]:
        con = get_connection()
        try:
            rows = con.execute(
                "SELECT id, full_name FROM users "
                "WHERE role = 'client' ORDER BY full_name"
            ).fetchall()
        finally:
            con.close()
        return [dict(r) for r in rows]

    def list_pickup_points(self) -> list[dict]:
        con = get_connection()
        try:
            rows = con.execute(
                "SELECT id, address FROM pickup_points ORDER BY address"
            ).fetchall()
        finally:
            con.close()
        return [dict(r) for r in rows]

    def list_products(self) -> list[dict]:
        con = get_connection()
        try:
            rows = con.execute(
                "SELECT id, article, name, price FROM products ORDER BY name"
            ).fetchall()
        finally:
            con.close()
        return [dict(r) for r in rows]

    # --- список заказов -------------------------------------------------
    def list_orders(
        self,
        search: str = "",
        status: str | None = None,
    ) -> list[dict]:
        if not self.can_view():
            raise PermissionDenied("Недостаточно прав для выполнения действия")

        sql = """
            SELECT o.id, o.order_number, o.order_date, o.planned_issue_date,
                   o.status, o.client_id, u.full_name AS client_name,
                   o.pickup_point_id, pp.address AS pickup_point_address,
                   (SELECT GROUP_CONCAT(p.article || ' × ' || oi.quantity, ', ')
                    FROM order_items oi
                    JOIN products p ON p.id = oi.product_id
                    WHERE oi.order_id = o.id) AS items_summary
            FROM orders o
            JOIN users u ON u.id = o.client_id
            JOIN pickup_points pp ON pp.id = o.pickup_point_id
            WHERE 1=1
        """
        params: list = []

        # Клиент видит только свои заказы
        if self.user["role"] == "client":
            sql += " AND o.client_id = ?"
            params.append(self.user["id"])

        if search:
            sql += " AND (o.order_number LIKE ? OR u.full_name LIKE ?)"
            like = f"%{search}%"
            params += [like, like]
        if status:
            sql += " AND o.status = ?"
            params.append(status)

        sql += " ORDER BY o.order_date DESC, o.id DESC"

        con = get_connection()
        try:
            rows = con.execute(sql, params).fetchall()
        finally:
            con.close()
        return [dict(r) for r in rows]

    def get_order(self, order_id: int) -> dict | None:
        if not self.can_view():
            raise PermissionDenied("Недостаточно прав для выполнения действия")

        con = get_connection()
        try:
            order = con.execute(
                "SELECT * FROM orders WHERE id = ?", (order_id,)
            ).fetchone()
            if order is None:
                return None

            # Клиент — только свой заказ
            if self.user["role"] == "client" and order["client_id"] != self.user["id"]:
                raise PermissionDenied("Недостаточно прав для выполнения действия")

            items = con.execute(
                """SELECT oi.id, oi.product_id, oi.quantity, oi.price_at_order,
                          p.article, p.name AS product_name
                   FROM order_items oi
                   JOIN products p ON p.id = oi.product_id
                   WHERE oi.order_id = ?
                   ORDER BY oi.id""",
                (order_id,),
            ).fetchall()
        finally:
            con.close()

        result = dict(order)
        result["items"] = [dict(r) for r in items]
        return result

    # --- валидация ------------------------------------------------------
    def _validate(self, data: dict) -> None:
        errors: list[str] = []

        if not (data.get("order_number") or "").strip():
            errors.append("Номер заказа обязателен")
        if not data.get("client_id"):
            errors.append("Клиент обязателен")
        if not data.get("pickup_point_id"):
            errors.append("Пункт выдачи обязателен")
        if not data.get("status"):
            errors.append("Статус обязателен")
        elif data["status"] not in self.STATUSES:
            errors.append("Недопустимый статус заказа")

        order_date = data.get("order_date")
        planned = data.get("planned_issue_date")
        if not order_date:
            errors.append("Дата заказа обязательна")
        if not planned:
            errors.append("Плановая дата выдачи обязательна")
        if order_date and planned and planned < order_date:
            errors.append("Дата выдачи не может быть раньше даты заказа")

        items = data.get("items") or []
        if not items:
            errors.append("Заказ должен содержать хотя бы одну позицию")

        for i, item in enumerate(items, 1):
            if not item.get("product_id"):
                errors.append(f"Позиция {i}: товар не выбран")
            try:
                qty = int(item.get("quantity"))
                if qty <= 0:
                    errors.append(f"Позиция {i}: количество должно быть больше нуля")
            except (TypeError, ValueError):
                errors.append(f"Позиция {i}: некорректное количество")
            try:
                price = float(item.get("price_at_order"))
                if price <= 0:
                    errors.append(f"Позиция {i}: цена должна быть больше нуля")
            except (TypeError, ValueError):
                errors.append(f"Позиция {i}: некорректная цена")

        if errors:
            raise ValidationError("\n".join(errors))

    # --- CRUD -----------------------------------------------------------
    def add_order(self, data: dict) -> int:
        self._require_role("admin")
        self._validate(data)

        con = get_connection()
        try:
            try:
                cur = con.execute(
                    """INSERT INTO orders
                       (order_number, client_id, pickup_point_id,
                        order_date, planned_issue_date, status)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        data["order_number"].strip(),
                        data["client_id"],
                        data["pickup_point_id"],
                        data["order_date"],
                        data["planned_issue_date"],
                        data["status"],
                    ),
                )
                order_id = cur.lastrowid
                for item in data["items"]:
                    con.execute(
                        """INSERT INTO order_items
                           (order_id, product_id, quantity, price_at_order)
                           VALUES (?, ?, ?, ?)""",
                        (
                            order_id,
                            item["product_id"],
                            int(item["quantity"]),
                            float(item["price_at_order"]),
                        ),
                    )
                con.commit()
                return order_id
            except sqlite3.IntegrityError as e:
                con.rollback()
                if "UNIQUE" in str(e).upper():
                    raise ValidationError("Номер заказа должен быть уникальным")
                raise ValidationError(f"Ошибка сохранения: {e}")
            except Exception:
                con.rollback()
                raise
        finally:
            con.close()

    def update_order(self, order_id: int, data: dict) -> None:
        self._require_role("admin")
        self._validate(data)

        con = get_connection()
        try:
            try:
                cur = con.execute(
                    """UPDATE orders SET
                         order_number = ?, client_id = ?, pickup_point_id = ?,
                         order_date = ?, planned_issue_date = ?, status = ?
                       WHERE id = ?""",
                    (
                        data["order_number"].strip(),
                        data["client_id"],
                        data["pickup_point_id"],
                        data["order_date"],
                        data["planned_issue_date"],
                        data["status"],
                        order_id,
                    ),
                )
                if cur.rowcount == 0:
                    raise ValidationError("Заказ не найден")

                # Атомарная замена состава заказа
                con.execute("DELETE FROM order_items WHERE order_id = ?", (order_id,))
                for item in data["items"]:
                    con.execute(
                        """INSERT INTO order_items
                           (order_id, product_id, quantity, price_at_order)
                           VALUES (?, ?, ?, ?)""",
                        (
                            order_id,
                            item["product_id"],
                            int(item["quantity"]),
                            float(item["price_at_order"]),
                        ),
                    )
                con.commit()
            except sqlite3.IntegrityError as e:
                con.rollback()
                if "UNIQUE" in str(e).upper():
                    raise ValidationError("Номер заказа должен быть уникальным")
                raise ValidationError(f"Ошибка сохранения: {e}")
            except Exception:
                con.rollback()
                raise
        finally:
            con.close()

    def delete_order(self, order_id: int) -> None:
        self._require_role("admin")
        con = get_connection()
        try:
            try:
                # order_items удалятся каскадно (ON DELETE CASCADE в схеме)
                cur = con.execute("DELETE FROM orders WHERE id = ?", (order_id,))
                if cur.rowcount == 0:
                    raise ValidationError("Заказ не найден")
                con.commit()
            except Exception:
                con.rollback()
                raise
        finally:
            con.close()