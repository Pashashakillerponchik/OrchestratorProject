import { describeCheck } from '../checkDescriptions.js';
import { useEffect, useMemo, useState } from 'react';
import { api, escHtml } from '../api.js';
import MultiSelect from './MultiSelect.jsx';
import Consistency from './Consistency.jsx';

const PAGE = 15;

function splitMessage(message) {
  let field = 'N/A';
  let details = message || '';
  if (details.includes(':')) {
    const parts = details.split(':');
    field = parts[0].trim();
    details = parts.slice(1).join(':').trim();
  }
  return { field, details };
}

// Блок одного сервиса (KRS или ORPRR): статистика, фильтры Table/Type, таблица с «Load more»
function ServiceIssues({ serviceName, issues }) {
  const [tables, setTables] = useState(null);
  const [types, setTypes] = useState(null);
  const [shown, setShown] = useState(PAGE);

  const allTables = useMemo(() => [...new Set(issues.map((i) => i.table || 'N/A'))].sort(), [issues]);
  const allTypes = useMemo(() => [...new Set(issues.map((i) => i.type || 'Unknown'))].sort(), [issues]);

  // по умолчанию выбрано всё
  const selTables = tables ?? allTables;
  const selTypes = types ?? allTypes;

  const filtered = useMemo(
    () => issues.filter((i) => selTables.includes(i.table || 'N/A') && selTypes.includes(i.type || 'Unknown')),
    [issues, selTables, selTypes],
  );

  if (issues.length === 0) {
    return <div className="info-message">No issues found for {serviceName}</div>;
  }

  const uniqueRows = new Set(issues.filter((i) => i.row_id != null).map((i) => `${i.table}:${i.row_id}`)).size;
  const byType = {};
  const byTable = {};
  issues.forEach((i) => {
    const t = i.type || 'Unknown';
    const tb = i.table || 'N/A';
    byType[t] = (byType[t] || 0) + 1;
    byTable[tb] = (byTable[tb] || 0) + 1;
  });

  const visible = filtered.slice(0, shown);
  const canMore = filtered.length > shown;

  return (
    <div className="svc-block">
      <div className="issue-filters">
        <MultiSelect label="Table" values={allTables} selected={selTables} onChange={(v) => { setTables(v); setShown(PAGE); }} />
        <MultiSelect label="Type" values={allTypes} selected={selTypes} onChange={(v) => { setTypes(v); setShown(PAGE); }} describe={describeCheck} />
      </div>

      <h4 style={{ marginBottom: 12, color: '#333' }}>
        {serviceName} - Rows with Errors: {uniqueRows} | Total Issues: {issues.length}
      </h4>

      <h4 style={{ marginTop: 16, marginBottom: 12, color: '#333', fontSize: 13 }}>Issues by Type</h4>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: 10, marginBottom: 16 }}>
        {Object.entries(byType).sort((a, b) => b[1] - a[1]).map(([type, count]) => (
          <div key={type} style={{ background: '#f5f5f5', padding: 10, borderRadius: 4, borderLeft: '3px solid #c62828' }}>
            <div style={{ fontWeight: 600, color: '#333', fontSize: 12 }}>{type}</div>
            <div style={{ color: '#c62828', fontSize: 18, fontWeight: 700, marginTop: 3 }}>{count}</div>
          </div>
        ))}
      </div>

      <h4 style={{ marginTop: 16, marginBottom: 12, color: '#333', fontSize: 13 }}>Issues by Table (Top 10)</h4>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: 10, marginBottom: 16 }}>
        {Object.entries(byTable).sort((a, b) => b[1] - a[1]).slice(0, 10).map(([table, count]) => (
          <div key={table} style={{ background: '#f5f5f5', padding: 10, borderRadius: 4 }}>
            <div style={{ fontWeight: 600, color: '#333', fontSize: 12 }}>{table}</div>
            <div style={{ color: '#0066cc', fontSize: 18, fontWeight: 700 }}>{count}</div>
          </div>
        ))}
      </div>

      <h4 style={{ marginTop: 16, marginBottom: 12, color: '#333', fontSize: 13 }}>Sample Issues (First 15)</h4>
      <div className="table-wrapper">
        <table>
          <thead>
            <tr><th>Table</th><th>Row</th><th>Field</th><th className="col-type">Type</th><th>Details</th></tr>
          </thead>
          <tbody>
            {visible.length === 0
              ? <tr><td colSpan={5} style={{ color: '#999' }}>Нет записей по фильтру</td></tr>
              : visible.map((i, k) => {
                const { field, details } = splitMessage(i.message);
                return (
                  <tr key={k}>
                    <td>{i.table || 'N/A'}</td>
                    <td>{i.row_id != null ? i.row_id : 'N/A'}</td>
                    <td>{field}</td>
                    <td className="col-type"><span className="badge badge-error">{i.type || 'Unknown'}</span></td>
                    <td>{details}</td>
                  </tr>
                );
              })}
          </tbody>
        </table>
      </div>

      {canMore && (
        <div style={{ marginTop: 16, textAlign: 'center' }}>
          <button className="btn btn-secondary" onClick={() => setShown(shown + PAGE)}>
            Load more (Showing {Math.min(shown, filtered.length)} of {filtered.length})
          </button>
        </div>
      )}
    </div>
  );
}

// Сквозные проверки процесса: тип проверки и severity (BLOCK блокирует статус)
function CrossChecks({ cross, blocking }) {
  if (!cross.length) return <div className="info-message">Сквозных проблем нет</div>;
  return (
    <>
      <div style={{ marginBottom: 8, fontSize: 12 }}>
        Всего: {cross.length} | Блокирующих: <strong>{blocking}</strong>
      </div>
      <div className="table-wrapper">
        <table>
          <thead><tr><th>Table</th><th>Severity</th><th>Check</th><th>Details</th></tr></thead>
          <tbody>
            {cross.map((c, k) => (
              <tr key={k}>
                <td>{c.table || 'N/A'}</td>
                <td><span className={`badge ${c.severity === 'BLOCK' ? 'badge-error' : 'badge-success'}`}>{c.severity || ''}</span></td>
                <td>{c.check || c.type || ''}</td>
                <td>{c.message || ''}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

// Модальное окно «Process Details»
function ProcessSteps({ processId }) {
  const [rows, setRows] = useState(null);
  const [live, setLive] = useState(true);
  useEffect(() => {
    let cancelled = false;
    let timer = null;
    const poll = () => {
      api.get(`/processes/${processId}/steps`)
        .then(r => {
          if (cancelled) return;
          setRows(r.data.steps || []);
          // опрос продолжается, пока процесс не завершён: ORCHESTRATION — финальный шаг
          const done = (r.data.steps || []).some(s => s.step_name === 'ORCHESTRATION');
          if (done) setLive(false);
          else timer = setTimeout(poll, 1500);
        })
        .catch(() => { if (!cancelled) setRows([]); });
    };
    poll();
    return () => { cancelled = true; if (timer) clearTimeout(timer); };
  }, [processId]);
  if (rows === null) return <div className="loading">Загрузка шагов...</div>;
  if (!rows.length) return <div className="info-message">Шагов нет</div>;
  const maxMs = Math.max(1, ...rows.map(r => r.since_prev_ms || 0));
  return (
    <div>
      <h3>Шаги процесса {live ? <span style={{ fontSize: 12, color: '#4a90d9' }}>● обновляется</span> : null}</h3>
      <div className="table-wrapper">
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Шаг</th>
              <th>Статус</th>
              <th>Время</th>
              <th>От предыдущего шага, мс</th>
              <th>Детали</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(s => (
              <tr key={s.step_no}>
                <td>{s.step_no}</td>
                <td>{s.step_name}</td>
                <td>{s.status}</td>
                <td>{s.ts}</td>
                <td>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    <div style={{ width: 120, background: '#eee', height: 8, borderRadius: 4 }}>
                      <div style={{ width: `${((s.since_prev_ms || 0) / maxMs) * 100}%`, background: '#4a90d9', height: 8, borderRadius: 4 }} />
                    </div>
                    <span>{s.since_prev_ms ?? ''}</span>
                  </div>
                </td>
                <td>{s.details}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function ProcessDetails({ processId, onClose }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    api.get('/data/incorrect', { params: { process_id: processId, limit: 50000 } })
      .then((res) => { if (!cancelled) setData(res.data); })
      .catch((err) => { if (!cancelled) setError(err.message); });
    return () => { cancelled = true; };
  }, [processId]);

  const all = data?.issues || [];
  const krs = all.filter((i) => i.service === 'KRS');
  const orprr = all.filter((i) => i.service === 'ORPRR');

  // режим процесса: tables — обычные проверки; cross — перекрестные; full — оба
  const mode = data?.mode || 'full';
  const showTables = mode !== 'cross';
  const showCross = mode !== 'tables';

  return (
    <div className="modal active" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal-content">
        <div className="modal-header">
          <h2>Process Details</h2>
          <button className="modal-close" onClick={onClose}>×</button>
        </div>
        <div className="modal-body">
          {error && <div className="error">Error: {error}</div>}
          {!error && !data && <div className="loading">Loading...</div>}
          {data && (
            <>
              <ProcessSteps processId={processId} />
              {showTables && (<>
              <h3>KRS (Credit Reference System)</h3>
              <ServiceIssues serviceName="KRS" issues={krs} />
              <div style={{ marginTop: 24, paddingTop: 24, borderTop: '2px solid #e0e0e0' }}>
                <h3>ORPRR (Risk Management System)</h3>
                <ServiceIssues serviceName="ORPRR" issues={orprr} />
              </div>
              </>)}
              {showCross && (<>
              <div style={{ marginTop: 24, paddingTop: 24, borderTop: '2px solid #e0e0e0' }}>
                <h3>Сквозные проверки процесса</h3>
                <CrossChecks cross={data.cross || []} blocking={data.cross_blocking || 0} />
              </div>
              <div style={{ marginTop: 24, paddingTop: 24, borderTop: '2px solid #e0e0e0' }}>
                <h3>Сверка данных между таблицами</h3>
                <Consistency processId={processId} />
              </div>
              </>)}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
