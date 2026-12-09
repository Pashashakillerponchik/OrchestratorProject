// src/ui/components/RunProcess.jsx
import React from 'react';

export const RunProcessComponent = () => {
  const [batchRef, setBatchRef] = React.useState('BATCH_TEST');
  const [reportDate, setReportDate] = React.useState(
    new Date().toISOString().split('T')[0]
  );
  const [result, setResult] = React.useState('');
  const [loading, setLoading] = React.useState(false);

  const runOrchestration = async () => {
    if (!batchRef || !reportDate) {
      setResult('<div class="error">Please fill all fields</div>');
      return;
    }

    setLoading(true);
    try {
      setResult('<div class="loading">Running orchestration...</div>');

      const res = await fetch('/api/validate/orchestrate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          batch_ref: batchRef,
          report_date: reportDate
        })
      });

      const data = await res.json();

      if (data.status === 'COMPLETED') {
        const summary = data.summary || {};
        
        setResult(`
          <div class="success-message">
            ✓ Process Completed Successfully
            Status: <strong>${data.status}</strong><br/>
            Total Issues: <strong>${summary.total_issues || 0}</strong><br/>
            KRS Issues: <strong>${summary.krs_issues || 0}</strong><br/>
            ORPRR Issues: <strong>${summary.orprr_issues || 0}</strong><br/>
            Blocking Issues: <strong>${summary.blocking_issues || 0}</strong>
          </div>
        `);
      } else {
        setResult(`<div class="error">Process failed: ${data.status}</div>`);
      }
    } catch (err) {
      setResult(`<div class="error">Error: ${err.message}</div>`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card">
      <h2>Start New Validation Process</h2>

      <div className="grid-2">
        <div>
          <div className="input-group">
            <label>Batch Reference</label>
            <input
              type="text"
              value={batchRef}
              onChange={(e) => setBatchRef(e.target.value)}
              placeholder="e.g., BATCH_20241001"
              style={{width: '100%', padding: '8px 12px', border: '1px solid #d0d0d0', borderRadius: '4px'}}
            />
          </div>

          <div className="input-group">
            <label>Report Date</label>
            <input
              type="date"
              value={reportDate}
              onChange={(e) => setReportDate(e.target.value)}
              style={{width: '100%', padding: '8px 12px', border: '1px solid #d0d0d0', borderRadius: '4px'}}
            />
          </div>

          <button
            onClick={runOrchestration}
            disabled={loading}
            className="btn btn-primary"
            style={{cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1}}
          >
            {loading ? 'Running...' : 'Start Process'}
          </button>
        </div>

        <div dangerouslySetInnerHTML={{__html: result}} />
      </div>
    </div>
  );
};
