import { useEffect, useState } from 'react';
import { api, KRS_TABLES, ORPRR_TABLES } from '../api.js';

const FILTERS = { KRS: KRS_TABLES, ORPRR: ORPRR_TABLES };

export default function ViewData() {
  const [lists, setLists] = useState(null);
  const [table, setTable] = useState(null);   // { service, name }
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const out = {};
        const problems = [];
        for (const service of ['KRS', 'ORPRR']) {
          try {
            const res = await api.get('/data/tables', { params: { service } });
            out[service] = (res.data.tables || []).filter((t) => FILTERS[service].some((it) => t.toLowerCase().includes(it.toLowerCase())));
          } catch (err) {
            out[service] = [];
            problems.push(service === 'KRS' ? 'сервис КРС недоступен' : 'сервис ОРПРР недоступен');
          }
        }
        if (!cancelled) {
          setLists(out);
          if (problems.length) setError(problems.join('; ') + ' — запустите сервис и обновите страницу');
        }
      } catch (err) {
        if (!cancelled) setError(err.message);
      }
    })();
    return () => { cancelled = true; };
  }, []);

  const open = async (service, name) => {
    setTable({ service, name });
    setData(null);
    setError(null);
    try {
      const res = await api.get('/data/table-data', { params: { service, table_name: name, limit: 1000 } });
      if (res.data.success) setData(res.data);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="card">
      <h2>Browse Tables</h2>
      <div className="table-list">
        {error && !lists && <div className="error">Error: {error}</div>}
        {lists && ['KRS', 'ORPRR'].map((service) => (
          <div key={service} className="table-list-item">
            <h4>{service} Tables</h4>
            {lists[service].length > 0
              ? lists[service].map((t) => (
                <div key={t} onClick={() => open(service, t)}>{t}</div>
              ))
              : <p style={{ color: '#999', fontSize: 12 }}>No tables</p>}
          </div>
        ))}
      </div>

      <div style={{ marginTop: 20 }}>
        {table && !data && !error && <div className="loading">Loading...</div>}
        {error && table && <div className="error">Error: {error}</div>}
        {data && (
          <div className="card">
            <h3>{table.service} - {table.name}</h3>
            <p style={{ color: '#666', marginBottom: 12, fontSize: 12 }}>{data.data.length} rows, {data.columns.length} columns</p>
            <p style={{ color: '#666', fontSize: 12, marginBottom: 8 }}>Use horizontal scroll to view all columns</p>
            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>{data.columns.map((c) => <th key={c}>{c}</th>)}</tr>
                </thead>
                <tbody>
                  {data.data.map((row, i) => (
                    <tr key={i}>
                      {data.columns.map((c) => (
                        <td key={c} style={{ color: row[c] === null ? '#c62828' : '#333' }}>
                          {row[c] === null ? 'NULL' : String(row[c]).substring(0, 100)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
