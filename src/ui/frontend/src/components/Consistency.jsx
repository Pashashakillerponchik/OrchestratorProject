// Сверка одной операции между таблицами (блок в Process Details)
import { useEffect, useState } from 'react';
import { api, escHtml } from '../api.js';

export default function Consistency({ processId }) {
  const [state, setState] = useState({ loading: true, html: '' });

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await api.get('/consistency', { params: processId ? { process_id: processId } : {} });
        const d = res.data;
        if (d.performed === false) {
          const why = escHtml(d.reason || 'сверка не выполнялась');
          if (!cancelled) setState({ loading: false, html: `<div class="loading">Сверка не выполнена: ${why}</div>` });
          return;
        }
        const verdict = d.total_errors > 0
          ? `<span class="badge badge-error">Расхождений: ${d.total_errors}</span>`
          : `<span class="badge badge-success">Расхождений нет</span>`;
        let html = `<div style="margin-bottom:12px;">Процесс ${escHtml(d.batch_ref)} &middot; ${escHtml(d.report_date)} &middot; ${verdict}</div>`;
        d.services.forEach((s) => {
          html += `<h3 style="margin:14px 0 6px;">${escHtml(s.service)}</h3>`;
          if (!s.stats.length) {
            html += '<div class="loading">Нет данных сверки</div>';
            return;
          }
          html += '<table><thead><tr><th>Правило</th><th>Сопоставлено операций</th><th>Расхождений</th></tr></thead><tbody>';
          s.stats.forEach((r) => {
            const bad = r.mismatches > 0;
            html += `<tr><td>${escHtml(r.rule)}</td><td>${r.matched}</td><td><span class="badge ${bad ? 'badge-error' : 'badge-success'}">${r.mismatches}</span></td></tr>`;
          });
          html += '</tbody></table>';
          if (s.issues.length) {
            html += s.issues.map((i) => `<div class="error" style="margin-top:8px;">${escHtml(i.message)}</div>`).join('');
          }
        });
        if (!cancelled) setState({ loading: false, html });
      } catch (err) {
        const hint = err.response && err.response.status === 404
          ? 'Запустите процесс, чтобы увидеть результат сверки'
          : 'Не удалось получить результат сверки: ' + escHtml(err.message);
        if (!cancelled) setState({ loading: false, html: `<div class="loading">${hint}</div>` });
      }
    })();
    return () => { cancelled = true; };
  }, [processId]);

  if (state.loading) return <div className="loading">Загрузка сверки...</div>;
  return <div dangerouslySetInnerHTML={{ __html: state.html }} />;
}
