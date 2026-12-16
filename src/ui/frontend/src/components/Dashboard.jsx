import { useEffect, useState } from 'react';
import { api } from '../api.js';

function Table({ headers, rows }) {
  if (!rows || !rows.length) return <div className="info-message">Нет данных</div>;
  return (
    <div className="table-wrapper">
      <table>
        <thead><tr>{headers.map(h => <th key={h.key}>{h.label}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>{headers.map(h => <td key={h.key}>{r[h.key] ?? ''}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Card({ label, value }) {
  return (
    <div style={{ flex: 1, minWidth: 140, padding: 12, border: '1px solid #ddd', borderRadius: 6 }}>
      <div style={{ fontSize: 12, color: '#666' }}>{label}</div>
      <div style={{ fontSize: 22, fontWeight: 600 }}>{value}</div>
    </div>
  );
}

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = () => {
    api.get('/dashboard/summary')
      .then(r => { setData(r.data); setError(''); })
      .catch(e => setError(String(e.message || e)));
  };
  useEffect(load, []);

  if (error) return <div className="error-message">Ошибка загрузки: {error}</div>;
  if (!data) return <div className="loading">Загрузка...</div>;

  return (
    <div>
      <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginBottom: 16 }}>
        <Card label="Процессов всего" value={data.total_processes} />
        <Card label="Завершены" value={data.successful} />
        <Card label="С ошибками / не завершены" value={data.failed} />
        <Card label="Доля успешных, %" value={Number(data.success_rate || 0).toFixed(1)} />
      </div>

      <h3>По статусам</h3>
      <Table headers={[{ key: 'status', label: 'Статус' }, { key: 'processes', label: 'Процессов' }]}
             rows={data.by_status} />

      <h3>По дням</h3>
      <Table headers={[{ key: 'day', label: 'День' }, { key: 'processes', label: 'Процессов' },
                       { key: 'completed', label: 'Завершены' }, { key: 'failed', label: 'С ошибками' }]}
             rows={data.by_day} />

      <h3>Шаги с ошибками</h3>
      <Table headers={[{ key: 'step_name', label: 'Шаг' }, { key: 'failures', label: 'Ошибок' }]}
             rows={data.failed_steps} />

      <h3>Длительность шагов (от предыдущего шага)</h3>
      <Table headers={[{ key: 'step_name', label: 'Шаг' }, { key: 'runs', label: 'Запусков' },
                       { key: 'avg_ms', label: 'Среднее, мс' }, { key: 'max_ms', label: 'Максимум, мс' }]}
             rows={data.step_durations} />

      <div style={{ marginTop: 12 }}><button className="btn-secondary" onClick={load}>Обновить</button></div>
    </div>
  );
}
