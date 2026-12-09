// src/ui/components/DataGeneration.jsx
import React from 'react';

export const DataGenerationComponent = () => {
  const [service, setService] = React.useState('KRS');
  const [tables, setTables] = React.useState([]);
  const [result, setResult] = React.useState('');
  const [selectedTables, setSelectedTables] = React.useState({});
  const [tableConfigs, setTableConfigs] = React.useState({});

  React.useEffect(() => {
    loadTablesForGeneration();
  }, [service]);

  const loadTablesForGeneration = async () => {
    try {
      const res = await fetch(`/api/data/tables?service=${service}`);
      const data = await res.json();
      setTables(data.tables || []);
      
      // Initialize configs
      const configs = {};
      data.tables.forEach(t => {
        configs[t] = { rows: 100, error_rate: 10 };
      });
      setTableConfigs(configs);
    } catch (err) {
      console.error('Error loading tables:', err);
    }
  };

  const handleTableToggle = (table) => {
    setSelectedTables(prev => ({
      ...prev,
      [table]: !prev[table]
    }));
  };

  const handleConfigChange = (table, field, value) => {
    setTableConfigs(prev => ({
      ...prev,
      [table]: {
        ...prev[table],
        [field]: parseInt(value)
      }
    }));
  };

  const generateTestData = async () => {
    const selected = Object.entries(selectedTables)
      .filter(([_, v]) => v)
      .map(([table, _]) => ({
        name: table,
        rows: tableConfigs[table].rows,
        error_rate: tableConfigs[table].error_rate
      }));

    if (selected.length === 0) {
      setResult('<div class="error">Please select at least one table</div>');
      return;
    }

    try {
      setResult('<div class="loading">Generating data...</div>');

      const res = await fetch('/api/data/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          service: service,
          tables: selected
        })
      });

      const data = await res.json();

      if (data.success) {
        const tableRows = data.generated_tables.map(t => `
          <tr>
            <td>${t.name}</td>
            <td>${t.rows_generated}</td>
            <td style="color: #c62828; font-weight: 600;">${t.rows_with_errors}</td>
            <td>${t.error_rate.toFixed(1)}%</td>
          </tr>
        `).join('');

        setResult(`
          <div class="success-message">
            ✓ Test Data Generated Successfully!
            Service: <strong>${service}</strong>
            Tables: <strong>${data.tables_generated}</strong>
            Total Rows: <strong>${data.total_rows}</strong>
            Rows with Errors: <strong>${data.total_rows_with_errors}</strong>
          </div>
          <div style="margin-top: 20px;">
            <h3>Generated Tables</h3>
            <div style="overflow-x: auto; border: 1px solid #e0e0e0; border-radius: 4px;">
              <table>
                <thead><tr><th>Table</th><th>Rows</th><th>Errors</th><th>Error Rate</th></tr></thead>
                <tbody>${tableRows}</tbody>
              </table>
            </div>
          </div>
        `);
      } else {
        setResult(`<div class="error">Error: ${data.error || 'Unknown error'}</div>`);
      }
    } catch (err) {
      setResult(`<div class="error">Error: ${err.message}</div>`);
    }
  };

  const resetToDefaults = async () => {
    if (confirm('Reset all data to original from data folder?')) {
      try {
        const res = await fetch('/api/data/reset', { method: 'POST' });
        const data = await res.json();
        setResult('<div class="success-message">✓ Data Reset Successfully!</div>');
      } catch (err) {
        setResult(`<div class="error">Error: ${err.message}</div>`);
      }
    }
  };

  return (
    <div className="card">
      <h2>Generate Test Data</h2>
      
      <div className="input-group">
        <label>Service</label>
        <select 
          value={service} 
          onChange={(e) => setService(e.target.value)}
          style={{width: '100%', padding: '8px 12px', border: '1px solid #d0d0d0', borderRadius: '4px'}}
        >
          <option value="KRS">КРС</option>
          <option value="ORPRR">ОРПРР</option>
        </select>
      </div>

      <h3 style={{marginTop: '24px'}}>Select Tables and Configure</h3>
      <p style={{color: '#666', fontSize: '13px', marginBottom: '16px'}}>
        Select tables, set rows count, and error percentage for each table
      </p>

      <div style={{display: 'grid', gap: '12px', marginBottom: '24px'}}>
        {tables.map(table => (
          <div key={table} style={{
            background: 'white',
            padding: '12px',
            border: '1px solid #d0d0d0',
            borderRadius: '4px',
            display: 'grid',
            gridTemplateColumns: 'auto 1fr auto auto auto',
            gap: '12px',
            alignItems: 'center'
          }}>
            <input
              type="checkbox"
              checked={selectedTables[table] || false}
              onChange={() => handleTableToggle(table)}
              style={{width: '18px', height: '18px', cursor: 'pointer'}}
            />
            <div style={{fontWeight: '500', color: '#333'}}>{table}</div>
            <div style={{textAlign: 'center'}}>
              <label style={{fontSize: '12px', color: '#666', display: 'block', marginBottom: '4px'}}>Rows</label>
              <input
                type="number"
                min="10"
                max="10000"
                value={tableConfigs[table]?.rows || 100}
                onChange={(e) => handleConfigChange(table, 'rows', e.target.value)}
                style={{width: '80px', padding: '6px', border: '1px solid #d0d0d0', borderRadius: '4px'}}
              />
            </div>
            <div style={{textAlign: 'center'}}>
              <label style={{fontSize: '12px', color: '#666', display: 'block', marginBottom: '4px'}}>Errors</label>
              <input
                type="number"
                min="0"
                max="10000"
                value={tableConfigs[table]?.error_rate || 10}
                onChange={(e) => handleConfigChange(table, 'error_rate', e.target.value)}
                style={{width: '80px', padding: '6px', border: '1px solid #d0d0d0', borderRadius: '4px'}}
              />
            </div>
          </div>
        ))}
      </div>

      <div style={{display: 'flex', gap: '12px'}}>
        <button 
          onClick={generateTestData}
          className="btn btn-primary"
        >
          Generate Test Data
        </button>
        <button 
          onClick={resetToDefaults}
          style={{
            background: '#666',
            color: 'white',
            padding: '8px 16px',
            borderRadius: '4px',
            border: 'none',
            cursor: 'pointer',
            fontSize: '13px',
            fontWeight: '500'
          }}
        >
          Reset Data to Default
        </button>
      </div>

      <div style={{marginTop: '20px'}} dangerouslySetInnerHTML={{__html: result}} />
    </div>
  );
};
