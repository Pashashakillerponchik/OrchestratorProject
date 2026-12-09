// src/ui/components/ViewData.jsx
import React from 'react';

export const ViewDataComponent = () => {
  const [krsTables, setKrsTables] = React.useState([]);
  const [orprrTables, setOrprrTables] = React.useState([]);
  const [tableData, setTableData] = React.useState(null);
  const [selectedTable, setSelectedTable] = React.useState(null);
  const [loading, setLoading] = React.useState(false);

  React.useEffect(() => {
    loadTables();
  }, []);

  const loadTables = async () => {
    try {
      const krsRes = await fetch('/api/data/tables?service=КРС');
      const krsData = await krsRes.json();
      setKrsTables(krsData.tables || []);

      const orprrRes = await fetch('/api/data/tables?service=ОРПРР');
      const orprrData = await orprrRes.json();
      setOrprrTables(orprrData.tables || []);
    } catch (err) {
      console.error('Error loading tables:', err);
    }
  };

  const loadTableData = async (service, tableName) => {
    setLoading(true);
    try {
      const res = await fetch(
        `/api/data/table-data?service=${service}&table_name=${encodeURIComponent(tableName)}&limit=1000`
      );
      const data = await res.json();

      if (data.success) {
        setTableData({
          service,
          tableName,
          columns: data.columns,
          rows: data.data,
          count: data.count
        });
        setSelectedTable(`${service}/${tableName}`);
      }
    } catch (err) {
      console.error('Error loading data:', err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card">
      <h2>Browse Tables</h2>

      <div className="grid-2">
        <div>
          <h3>КРС Tables</h3>
          <div style={{
            border: '1px solid #e0e0e0',
            padding: '12px',
            borderRadius: '4px',
            maxHeight: '300px',
            overflowY: 'auto'
          }}>
            {krsTables.map(table => (
              <div
                key={table}
                onClick={() => loadTableData('КРС', table)}
                style={{
                  padding: '8px 0',
                  borderBottom: '1px solid #e0e0e0',
                  cursor: 'pointer',
                  color: '#0066cc',
                  fontSize: '13px'
                }}
                onMouseEnter={(e) => e.target.style.fontWeight = '600'}
                onMouseLeave={(e) => e.target.style.fontWeight = 'normal'}
              >
                ❯ {table}
              </div>
            ))}
          </div>
        </div>

        <div>
          <h3>ОРПРР Tables</h3>
          <div style={{
            border: '1px solid #e0e0e0',
            padding: '12px',
            borderRadius: '4px',
            maxHeight: '300px',
            overflowY: 'auto'
          }}>
            {orprrTables.map(table => (
              <div
                key={table}
                onClick={() => loadTableData('ОРПРР', table)}
                style={{
                  padding: '8px 0',
                  borderBottom: '1px solid #e0e0e0',
                  cursor: 'pointer',
                  color: '#0066cc',
                  fontSize: '13px'
                }}
                onMouseEnter={(e) => e.target.style.fontWeight = '600'}
                onMouseLeave={(e) => e.target.style.fontWeight = 'normal'}
              >
                ❯ {table}
              </div>
            ))}
          </div>
        </div>
      </div>

      {loading && (
        <div className="loading" style={{marginTop: '30px'}}>Loading...</div>
      )}

      {tableData && !loading && (
        <div style={{marginTop: '30px'}}>
          <h3>{tableData.service} → {tableData.tableName}</h3>
          <p style={{color: '#666', marginBottom: '16px'}}>
            <strong>{tableData.count}</strong> rows × <strong>{tableData.columns.length}</strong> columns
          </p>

          <div style={{overflowX: 'auto', border: '1px solid #e0e0e0', borderRadius: '4px'}}>
            <table style={{width: '100%', borderCollapse: 'collapse'}}>
              <thead>
                <tr style={{backgroundColor: '#f9f9f9'}}>
                  {tableData.columns.map(col => (
                    <th key={col} style={{
                      padding: '12px',
                      textAlign: 'left',
                      fontWeight: '600',
                      borderBottom: '1px solid #e0e0e0',
                      fontSize: '13px'
                    }}>
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {tableData.rows.map((row, idx) => (
                  <tr key={idx} style={{borderBottom: '1px solid #f0f0f0'}}>
                    {tableData.columns.map(col => (
                      <td key={`${idx}-${col}`} style={{
                        padding: '10px 12px',
                        fontSize: '13px',
                        color: row[col] === null ? '#c62828' : '#333',
                        maxWidth: '200px',
                        whiteSpace: 'nowrap',
                        overflow: 'hidden',
                        textOverflow: 'ellipsis'
                      }}>
                        {row[col] === null ? 'NULL' : String(row[col]).substring(0, 100)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p style={{marginTop: '12px', fontSize: '12px', color: '#999'}}>
            Showing {Math.min(tableData.count, 1000)} rows
          </p>
        </div>
      )}
    </div>
  );
};
