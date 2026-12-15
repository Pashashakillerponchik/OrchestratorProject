import { useEffect, useState } from 'react';
import { api } from '../api.js';

const MODES = [
  { mode: 'full', label: 'Полная проверка', cls: 'btn-primary' },
  { mode: 'tables', label: 'Только обычные проверки', cls: 'btn-secondary' },
  { mode: 'cross', label: 'Только перекрестные проверки', cls: 'btn-secondary' },
];

export function RunProcess({ onFinished }) {
  const [batchRef, setBatchRef] = useState('BATCH_TEST');
  const [reportDate, setReportDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [result, setResult] = useState(null);

  const run = async (mode) => {
    if (!batchRef || !reportDate) {
      setResult({ cls: 'error', text: 'Please fill all fields' });
      return;
    }
    setResult({ cls: 'loading', text: 'Running...' });
    try {
      const res = await api.post('/validate/orchestrate', { batch_ref: batchRef, report_date: reportDate, mode });
      const d = res.data;
      setResult({
        cls: 'success-message',
        text: `Process Finished  |  Status: ${d.status || 'COMPLETED'}  |  Total Issues: ${d.summary?.total_issues || 0}  |  Blocking: ${d.summary?.blocking_issues || 0}`,
      });
      if (onFinished) onFinished(d.process_id);
    } catch (err) {
      setResult({ cls: 'error', text: `Error: ${err.message}` });
    }
  };

  return (
    <div className="card">
      <h2>Start New Validation Process</h2>
      <div className="grid-2">
        <div>
          <div className="input-group">
            <label>Batch Reference</label>
            <input type="text" value={batchRef} placeholder="e.g., BATCH_20241001" onChange={(e) => setBatchRef(e.target.value)} />
          </div>
          <div className="input-group">
            <label>Report Date</label>
            <input type="date" value={reportDate} onChange={(e) => setReportDate(e.target.value)} />
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {MODES.map((m) => (
              <button key={m.mode} className={`btn ${m.cls}`} onClick={() => run(m.mode)}>{m.label}</button>
            ))}
          </div>
        </div>
        <div>
          {result && (result.cls === 'loading'
            ? <div className="loading">{result.text}</div>
            : <div className={result.cls}>{result.text}</div>)}
        </div>
      </div>
    </div>
  );
}

export function RecentProcesses({ onOpen, refreshKey }) {
  const [list, setList] = useState(null);

  useEffect(() => {
    let cancelled = false;
    api.get('/processes?limit=20')
      .then((res) => { if (!cancelled) setList((res.data.processes || []).slice().reverse()); })
      .catch(() => { if (!cancelled) setList([]); });
    return () => { cancelled = true; };
  }, [refreshKey]);

  return (
    <div className="card">
      <h2>Recent Processes</h2>
      <div id="processList">
        {list === null && <div className="loading">Loading processes...</div>}
        {list && list.length === 0 && <div className="loading">No processes yet</div>}
        {list && list.map((p) => (
          <div key={p.process_id} className="process-card" onClick={() => onOpen(p.process_id)}>
            <div style={{ fontWeight: 600, color: '#333', marginBottom: 6 }}>{p.batch_ref} - {p.report_date}</div>
            <div style={{ fontSize: 12, color: '#666' }}>
              Status: <span className={`badge ${p.status === 'COMPLETED' ? 'badge-success' : 'badge-error'}`}>{p.status}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
