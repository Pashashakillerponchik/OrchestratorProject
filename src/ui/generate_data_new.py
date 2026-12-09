"""
Новая функция generate_data для использования SmartDataGenerator
"""

def generate_data_route(self):
    """Генерировать тестовые данные для конкретных таблиц"""
    logger.debug("POST /api/data/generate")
    try:
        import sqlite3
        import random
        
        data = request.json or {}
        service = data.get('service', 'KRS')
        tables_config = data.get('tables', [])
        
        if not tables_config:
            return jsonify({'error': 'tables configuration required'}), 400
        
        logger.info(f"Generating test data for {service}: {len(tables_config)} tables")
        
        if service == 'KRS':
            db_path = str(KRS_DB)
        elif service == 'ORPRR':
            db_path = str(ORPRR_DB)
        else:
            db_path = str(KRS_DB)
        
        generated_tables = []
        total_rows = 0
        total_errors = 0
        
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            for table_cfg in tables_config:
                table_name = table_cfg.get('name')
                num_rows = table_cfg.get('rows', 100)
                num_errors = table_cfg.get('error_rate', 0)
                
                if not table_name:
                    continue
                
                logger.info(f"  Generating {table_name}: {num_rows} rows, {num_errors} errors")
                
                cursor.execute(f"PRAGMA table_info([{table_name}])")
                columns_info = cursor.fetchall()
                columns = [col[1] for col in columns_info]
                
                if not columns:
                    logger.warning(f"    No columns found in {table_name}")
                    continue
                
                cursor.execute(f"DELETE FROM [{table_name}]")
                
                # Определить error rows
                error_rows_indices = set(random.sample(range(num_rows), min(num_errors, num_rows))) if num_errors > 0 else set()
                
                # Использовать НОВЫЙ генератор!
                rows_data = self.data_generator.generate_rows(
                    table_name=table_name,
                    columns=columns,
                    num_rows=num_rows,
                    error_rows=list(error_rows_indices)
                )
                
                # Вставить в БД
                if rows_data:
                    placeholders = ', '.join(['?' for _ in columns])
                    insert_sql = f"INSERT INTO [{table_name}] ({', '.join([f'[{col}]' for col in columns])}) VALUES ({placeholders})"
                    
                    for row_dict in rows_data:
                        col_values = [str(row_dict.get(col, '')) for col in columns]
                        try:
                            cursor.execute(insert_sql, col_values)
                        except Exception as e:
                            logger.debug(f"    Insert error (skipping row): {e}")
                            continue
                    
                    conn.commit()
                    logger.info(f"     Inserted {len(rows_data)} rows into {table_name}")
                
                generated_tables.append({
                    'name': table_name,
                    'rows_generated': num_rows,
                    'rows_with_errors': len(error_rows_indices),
                    'error_rate': (len(error_rows_indices) / num_rows * 100) if num_rows > 0 else 0
                })
                
                total_rows += num_rows
                total_errors += len(error_rows_indices)
            
            conn.close()
            
            logger.info(f" Data generation completed: {total_rows} rows, {total_errors} errors")
            
            return jsonify({
                'success': True,
                'service': service,
                'tables_generated': len(generated_tables),
                'total_rows': total_rows,
                'total_rows_with_errors': total_errors,
                'generated_tables': generated_tables
            })
            
        except Exception as db_error:
            logger.error(f"Database error: {db_error}", exc_info=True)
            return jsonify({'error': f'Database error: {str(db_error)}'}), 500
            
    except Exception as e:
        logger.error(f"Generate data error: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500
