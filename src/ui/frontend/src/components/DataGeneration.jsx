import { useEffect, useState } from 'react';
import { api } from '../api.js';
import { KRS_TABLES, ORPRR_TABLES } from '../api.js';

const TABLES_BY_SERVICE = { KRS: KRS_TABLES, ORPRR: ORPRR_TABLES };

function ResultTable({ result }) {
  return (
    <>
      <div className="success-message">
        Test Data Generated Successfully<br /><br />
        Service: <strong>{result.service}</strong><br />
        Tables: <strong>{result.tables_generated}</strong><br />
        Total Rows: <strong>{result.total_rows}</strong><br />
        Rows with Errors: <strong>{result.total_rows_with_errors}</strong>
      </div>
      <div className="table-wrapper" style={{ marginTop: 16 }}>
        <table>
          <thead><tr><th>Table</th><th>Rows</th><th>Errors</th><th>Rate</th></tr></thead>
          <tbody>
            {result.generated_tables.map((t) => (
              <tr key={t.name}>
                <td>{t.name}</td><td>{t.rows_generated}</td><td>{t.rows_with_errors}</td><td>{t.error_rate.toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

export default function DataGeneration() {
  const [mode, setMode] = useState('manual');
  const [service, setService] = useState('KRS');
  const [reportDate, setReportDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [configs, setConfigs] = useState({});    // { table: { checked, rows, errors } } для ручного режима
  const [rows, setRows] = useState(100);
  const [errors, setErrors] = useState(10);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  // список таблиц для ручного режима — из API (только таблицы выбранного сервиса)
  const [manualTables, setManualTables] = useState(null);
  useEffect(() => {
    if (mode !== 'manual') return;
    let cancelled = false;
    setManualTables(null);
    api.get('/data/tables', { params: { service } })
      .catch((err) => ({ data: { tables: [], error: err.response?.data?.error || 'сервис недоступен' } }))
      .then((res) => {
        if (cancelled) return;
        const all = res.data.tables || [];
        const allowed = TABLES_BY_SERVICE[service];
        const tables = all.filter((t) => allowed.some((it) => t.toLowerCase().includes(it.toLowerCase())));
        setManualTables(tables);
        if (res.data.error) setError(`${res.data.error} — запустите сервис и выберите режим снова`);
        setConfigs(Object.fromEntries(tables.map((t) => [t, { checked: false, rows: 100, errors: 10 }])));
      })
      .catch((err) => { if (!cancelled) setError(err.message); });
    return () => { cancelled = true; };
  }, [service, mode]);

  const setCfg = (table, patch) => setConfigs((c) => ({ ...c, [table]: { ...c[table], ...patch } }));

  const generateSelected = async () => {
    const chosen = Object.entries(configs).filter(([, c]) => c.checked);
    if (chosen.length === 0) {
      setError('Please select at least one table');
      return;
    }
    setLoading(true); setError(null); setResult(null);
    try {
      const res = await api.post('/data/generate', {
      report_date: reportDate,
        service,
        tables: chosen.map(([name, c]) => ({ name, rows: c.rows, error_rate: c.errors })),
      });
      if (res.data.success) setResult(res.data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const generateAll = async (allErrors = false) => {
    setLoading(true); setError(null); setResult(null);
    try {
      const res = await api.post('/data/generate', {
      report_date: reportDate,
        service,
        tables: TABLES_BY_SERVICE[service].map((name) => ({ name, rows, error_rate: errors })),
        all_errors: allErrors,
      });
      if (res.data.success) setResult(res.data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const reset = async () => {
    if (!window.confirm('Reset data to original?')) return;
    setLoading(true); setError(null);
    try {
      await api.post('/data/reset');
      setResult({ reset: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const modeCard = (key, title, desc) => {
    const on = mode === key;
    return (
      <div
        style={{
          border: on ? '2px solid #0066cc' : '2px solid #e0e0e0',
          borderRadius: 8, padding: 16, cursor: 'pointer',
          background: on ? 'white' : '#fafafa',
        }}
        onClick={() => setMode(key)}
      >
        <div style={{ fontWeight: 600, color: on ? '#0066cc' : '#333', marginBottom: 8, fontSize: 14 }}>{title}</div>
        <div style={{ fontSize: 12, color: '#666' }}>{desc}</div>
      </div>
    );
  };

  return (
    <div className="card">
      <h2>Generate Test Data</h2>
      <div className="input-group" style={{ maxWidth: 260 }}>
        <label>Дата отчёта (report_date)</label>
        <input type="date" value={reportDate} onChange={(e) => setReportDate(e.target.value)} />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 24 }}>
        {modeCard('manual', ' Manual Selection', 'Choose tables individually with custom rows & errors for each')}
        {modeCard('batch', ' Generate All', 'Generate all tables with same rows & error count')}
      </div>

      <div className="input-group">
        <label>Service</label>
        <select value={service} onChange={(e) => setService(e.target.value)}>
          <option value="KRS">KRS</option>
          <option value="ORPRR">ORPRR</option>
        </select>
      </div>

      {mode === 'manual' && (
        <div>
          <div style={{ margin: '16px 0' }}>
            {manualTables === null && <div className="loading">Select a service above...</div>}
            {manualTables && (
              <div style={{ display: 'grid', gap: 10 }}>
                {manualTables.map((t) => (
                  <div key={t} style={{ background: 'white', padding: 10, border: '1px solid #e0e0e0', borderRadius: 4, display: 'grid', gridTemplateColumns: 'auto 1fr auto auto', gap: 10, alignItems: 'center' }}>
                    <input type="checkbox" style={{ width: 16, height: 16, cursor: 'pointer' }}
                      checked={!!configs[t]?.checked} onChange={(e) => setCfg(t, { checked: e.target.checked })} />
                    <div style={{ fontWeight: 500, color: '#333', fontSize: 13 }}>{t}</div>
                    <input type="number" min="10" max="10000" style={{ width: 70, padding: 6, border: '1px solid #e0e0e0', borderRadius: 4 }}
                      value={configs[t]?.rows ?? 100} onChange={(e) => setCfg(t, { rows: parseInt(e.target.value) || 100 })} />
                    <input type="number" min="0" max="10000" style={{ width: 70, padding: 6, border: '1px solid #e0e0e0', borderRadius: 4 }}
                      value={configs[t]?.errors ?? 10} onChange={(e) => setCfg(t, { errors: parseInt(e.target.value) || 0 })} />
                  </div>
                ))}
              </div>
            )}
          </div>
          <div style={{ display: 'flex', gap: 10 }}>
            <button className="btn btn-primary" style={{ flex: 1 }} onClick={generateSelected} disabled={loading}>Generate Selected Tables</button>
            <button className="btn btn-secondary" style={{ flex: 1 }} onClick={reset} disabled={loading}>Reset to Default</button>
          </div>
        </div>
      )}

      {mode === 'batch' && (
        <div>
          <div style={{ background: '#f0f7ff', border: '1px solid #cce5ff', borderRadius: 8, padding: 16, marginBottom: 16 }}>
            <div style={{ fontWeight: 600, color: '#0066cc', marginBottom: 12, fontSize: 13 }}>Generate Configuration</div>
            <div className="grid-2">
              <div className="input-group">
                <label>Rows per Table</label>
                <input type="number" min="10" max="10000" value={rows} onChange={(e) => setRows(parseInt(e.target.value) || 100)} />
              </div>
              <div className="input-group">
                <label>Errors per Table</label>
                <input type="number" min="0" max="10000" value={errors} onChange={(e) => setErrors(parseInt(e.target.value) || 0)} />
              </div>
            </div>
          </div>
          <div style={{ background: '#f5f5f5', borderRadius: 8, padding: 12, marginBottom: 16 }}>
            <div style={{ fontWeight: 600, color: '#333', fontSize: 13, marginBottom: 10 }}>
              All {service} Tables ({TABLES_BY_SERVICE[service].length})
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 8 }}>
              {TABLES_BY_SERVICE[service].map((t) => (
                <div key={t} style={{ background: 'white', padding: '8px 10px', borderRadius: 4, border: '1px solid #ddd', fontSize: 12, color: '#333' }}>{t}</div>
              ))}
            </div>
          </div>
          <div style={{ display: 'flex', gap: 10 }}>
            <button className="btn btn-primary" style={{ flex: 1 }} onClick={() => generateAll(false)} disabled={loading}>Generate All Tables</button>
                        <button className="btn btn-secondary" style={{ flex: 1 }} onClick={() => generateAll(true)} disabled={loading}>Generate All with errors (all rows & columns)</button>
            <button className="btn btn-secondary" style={{ flex: 1 }} onClick={reset} disabled={loading}>Reset to Default</button>
          </div>
        </div>
      )}

      <div style={{ marginTop: 16 }}>
        {loading && <div className="loading">Generating...</div>}
        {error && <div className="error">Error: {error}</div>}
        {result && !result.reset && <ResultTable result={result} />}
        {result && result.reset && <div className="success-message">Data Reset Successfully</div>}
      </div>
    </div>
  );
}
