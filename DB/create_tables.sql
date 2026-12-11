-- Включаем внешние ключи (в SQLite по умолчанию выключены!)
PRAGMA foreign_keys = ON;

-- 1. Категории
CREATE TABLE categories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    description TEXT
);

-- 2. Производители
CREATE TABLE manufacturers (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL UNIQUE,
    country TEXT NOT NULL
);

-- 3. Поставщики
CREATE TABLE suppliers (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL,
    email TEXT NOT NULL
);

-- 4. Товары (консоли, картриджи, аксессуары...)
CREATE TABLE products (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    article         TEXT NOT NULL UNIQUE,
    name            TEXT NOT NULL,
    description     TEXT,
    category_id     INTEGER NOT NULL,
    manufacturer_id INTEGER NOT NULL,
    supplier_id     INTEGER NOT NULL,
    price           REAL NOT NULL CHECK (price > 0),
    unit            TEXT NOT NULL DEFAULT 'шт.',
    stock           INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    discount        REAL NOT NULL DEFAULT 0 CHECK (discount >= 0 AND discount <= 90),
    image_path      TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (category_id)     REFERENCES categories(id)    ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (manufacturer_id) REFERENCES manufacturers(id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (supplier_id)     REFERENCES suppliers(id)     ON DELETE RESTRICT ON UPDATE CASCADE
);

-- 5. Пользователи (пароли — только хеши!)
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    login         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name     TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('admin','manager','client','guest')),
    email         TEXT,
    phone         TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 6. Пункты выдачи
CREATE TABLE pickup_points (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    address       TEXT NOT NULL,
    phone         TEXT,
    working_hours TEXT
);

-- 7. Заказы
CREATE TABLE orders (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number       TEXT NOT NULL UNIQUE,
    client_id          INTEGER NOT NULL,
    pickup_point_id    INTEGER NOT NULL,
    order_date         TEXT NOT NULL,          -- формат 'YYYY-MM-DD'
    planned_issue_date TEXT NOT NULL,          -- формат 'YYYY-MM-DD'
    status             TEXT NOT NULL CHECK (status IN ('Новый','В обработке','Готов к выдаче','Выдан','Отменён')),
    created_at         TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK (planned_issue_date >= order_date),
    FOREIGN KEY (client_id)       REFERENCES users(id)         ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (pickup_point_id) REFERENCES pickup_points(id) ON DELETE RESTRICT ON UPDATE CASCADE
);

-- 8. Состав заказа
CREATE TABLE order_items (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id       INTEGER NOT NULL,
    product_id     INTEGER NOT NULL,
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    price_at_order REAL NOT NULL CHECK (price_at_order > 0),
    FOREIGN KEY (order_id)   REFERENCES orders(id)   ON DELETE CASCADE  ON UPDATE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT ON UPDATE CASCADE
);

-- Индексы под поиск/фильтры/сортировки
CREATE INDEX idx_products_category     ON products(category_id);
CREATE INDEX idx_products_manufacturer ON products(manufacturer_id);
CREATE INDEX idx_products_name         ON products(name);
CREATE INDEX idx_orders_client         ON orders(client_id);
CREATE INDEX idx_orders_date           ON orders(order_date);
CREATE INDEX idx_order_items_order     ON order_items(order_id);
CREATE INDEX idx_order_items_product   ON order_items(product_id);

-- Дополнительная защита: в заказе может быть только пользователь с ролью 'client'
CREATE TRIGGER trg_orders_client_role_ins
BEFORE INSERT ON orders
FOR EACH ROW
WHEN (SELECT role FROM users WHERE id = NEW.client_id) IS NOT 'client'
BEGIN
    SELECT RAISE(ABORT, 'Клиент заказа должен иметь роль client');
END;

CREATE TRIGGER trg_orders_client_role_upd
BEFORE UPDATE OF client_id ON orders
FOR EACH ROW
WHEN (SELECT role FROM users WHERE id = NEW.client_id) IS NOT 'client'
BEGIN
    SELECT RAISE(ABORT, 'Клиент заказа должен иметь роль client');
END;