import sqlite3

db_path = 'BD/orprr.db'
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Таблицы которые нужно удалить (обрезанные дубликаты)
truncated_tables = [
    'calypso_pao_mortage_amortizatio',
    'calypso_mrm_qrm_pao_check_livet',
    'calypso_vtb_securities_position',
]

for table in truncated_tables:
    cursor.execute(f'DROP TABLE IF EXISTS [{table}]')
    print(f'✓ Deleted {table}')

conn.commit()
conn.close()

print()
print('✅ Truncated tables deleted from ORPRR database')

# Проверить
conn = sqlite3.connect(db_path)
cursor = conn.cursor()
cursor.execute('SELECT name FROM sqlite_master WHERE type="table"')
tables = [row[0] for row in cursor.fetchall()]
conn.close()

print(f'Remaining tables: {len(tables)}')
for t in sorted(tables):
    print(f'  - {t}')
