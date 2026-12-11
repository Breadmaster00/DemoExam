PRAGMA foreign_keys = ON;

INSERT INTO categories(name) VALUES ('Консоли'), ('Картриджи');
INSERT INTO manufacturers(name, country) VALUES ('Nintendo', 'Япония'), ('Sega', 'Япония');
INSERT INTO suppliers(name, phone, email) VALUES
    ('RetroSupply', '+7-900-000-00-01', 'supply@retro.example');

INSERT INTO products(article, name, category_id, manufacturer_id, supplier_id, price, stock, discount)
VALUES
    ('NES-001', 'Nintendo Entertainment System', 1, 1, 1, 7990.00, 5, 10),
    ('NES-CART-001', 'Super Mario Bros. (NES)', 2, 1, 1, 1990.00, 12, 0);

-- Хеш ниже — заглушка, замените своим (см. п. 4)
INSERT INTO users(login, password_hash, full_name, role) VALUES
    ('admin',   'sha256$SALT$HASH', 'Иванов И.И.', 'admin'),
    ('manager', 'sha256$SALT$HASH', 'Петров П.П.', 'manager'),
    ('client',  'sha256$SALT$HASH', 'Сидоров С.С.', 'client'),
    ('guest',   '!',                'Гость',       'guest');

INSERT INTO pickup_points(address, phone) VALUES
    ('г. Ростов-на-Дону, ул. Тестовая, 1', '+7-900-000-00-02');

INSERT INTO orders(order_number, client_id, pickup_point_id, order_date, planned_issue_date, status)
VALUES ('ORD-001', 3, 1, '2026-01-10', '2026-01-15', 'Новый');

INSERT INTO order_items(order_id, product_id, quantity, price_at_order) VALUES
    (1, 1, 1, 7990.00),
    (1, 2, 2, 1990.00);