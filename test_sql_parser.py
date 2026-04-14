"""Test completo del parser SQL."""
import sys, traceback
sys.path.insert(0, ".")

from app.services.dataset_analyzer import _parse_sql_to_dataframe

# Test 1: SQL básico con INSERT INTO
sql_basic = b"""
CREATE TABLE users (
  id INT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(100),
  email VARCHAR(200),
  age INT
);

INSERT INTO users (id, name, email, age) VALUES
(1, 'Juan Perez', 'juan@mail.com', 30),
(2, 'Maria Lopez', 'maria@mail.com', 25),
(3, 'Carlos Ruiz', 'carlos@mail.com', 40);
"""

# Test 2: SQL con funciones
sql_functions = b"""
INSERT INTO logs (id, message, created_at) VALUES
(1, 'Login exitoso', '2024-01-15 10:30:00'),
(2, 'Error de conexion', '2024-01-15 11:00:00');
"""

# Test 3: SQL con comentarios
sql_comments = b"""
-- Tabla de productos
/* Este es un dump de MySQL */
INSERT INTO products (id, name, price) VALUES
(1, 'Laptop Dell', 999.99),
(2, 'Mouse Logitech', 29.99),
(3, 'Teclado Mecanico', 79.50);
"""

# Test 4: SQL con strings que contienen comas y parens
sql_complex = b"""
INSERT INTO items (id, description, value) VALUES
(1, 'Item con coma, algo mas', 100),
(2, 'Item (con parentesis)', 200),
(3, 'Otro item', 300);
"""

# Test 5: Multiples INSERTs
sql_multi = b"""
INSERT INTO orders (id, total) VALUES (1, 100.50);
INSERT INTO orders (id, total) VALUES (2, 200.75);
INSERT INTO orders (id, total) VALUES (3, 350.00);
"""

# Test 6: SQL con NOW() y funciones anidadas
sql_now = b"""
INSERT INTO events (id, name, created_at, updated_at) VALUES
(1, 'Evento A', '2024-01-01 00:00:00', '2024-02-01 12:00:00'),
(2, 'Evento B', '2024-03-15 08:30:00', '2024-03-15 09:00:00');
"""

tests = [
    ("Basico", sql_basic),
    ("Funciones", sql_functions),
    ("Comentarios", sql_comments),
    ("Complejo (comas/parens en strings)", sql_complex),
    ("Multi INSERT", sql_multi),
    ("Funciones SQL", sql_now),
]

results = []
for name, sql in tests:
    print(f"\n{'='*60}")
    print(f"Test: {name}")
    print("=" * 60)
    try:
        df = _parse_sql_to_dataframe(sql, f"test_{name}.sql")
        print(f"OK: {len(df)} filas x {len(df.columns)} columnas")
        print(f"Columnas: {list(df.columns)}")
        print(df.to_string())
        results.append((name, "PASS"))
    except Exception as e:
        traceback.print_exc()
        results.append((name, f"FAIL: {e}"))

print(f"\n\n{'='*60}")
print("RESUMEN")
print("=" * 60)
for name, status in results:
    icon = "PASS" if status == "PASS" else "FAIL"
    print(f"  [{icon}] {name}")
