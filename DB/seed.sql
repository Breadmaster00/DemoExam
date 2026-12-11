INSERT INTO users(login, password_hash, full_name, role) VALUES
    ('admin', 'sha256$d2b4430c7d10428a4b6fb275c3102009$dc8183cb4969ee8d2c08c6e191d295ab088e1a2314c80eb2f80e54bddee4a9c3', 'Кирилл П.А.', 'admin'),
    ('manager', 'sha256$d572c7ded943ffada70a8fcea98b3628$4f899fb4a864f250317e950b5093321f184da154aa9e95196281c3acbfb58e49', 'Козлова Л.А.', 'manager'),
    ('client', 'sha256$b4e7fedb12384f976db2e7ade4a1578d$ed47200bf763a79ac7b0c2123be5fde7430b16e1cda6f3f7a55b8d7277db74e7', 'Рыжий', 'client'),
    ('guest', '!', 'Гость', 'guest');