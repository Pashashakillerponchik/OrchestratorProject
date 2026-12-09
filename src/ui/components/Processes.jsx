// src/ui/components/Processes.jsx
import React from 'react';

export const ProcessesComponent = () => {
  const [processes, setProcesses] = React.useState([]);
  const [loading, setLoading] = React.useState(true);

  React.useEffect(() => {
    loadProcesses();
  }, []);

  const loadProcesses = async () => {
    try {
      const res = await fetch('/api/processes?limit=20');
      const data = await res.json();
      setProcesses((data.processes || []).reverse());
    } catch (err) {
      console.error('Error loading processes:', err);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return <div className="card"><div className="loading">Loading processes...</div></div>;
  }

  return (
    <div className="card">
      <h2>Recent Processes</h2>

      {processes.length === 0 ? (
        <div style={{color: '#999', fontSize: '13px', textAlign: 'center', padding: '32px'}}>
          No processes yet
        </div>
      ) : (
        <div style={{display: 'grid', gap: '12px'}}>
          {processes.map(process => (
            <div key={process.process_id} style={{
              border: '1px solid #e0e0e0',
              borderRadius: '4px',
              padding: '16px',
              background: '#fff'
            }}>
              <div style={{fontWeight: '600', color: '#333', fontSize: '13px', marginBottom: '4px'}}>
                ID: {process.process_id.substring(0, 12)}...
              </div>
              <div style={{fontSize: '12px', color: '#999', marginBottom: '8px'}}>
                Started: {new Date(process.start_time).toLocaleString()}
              </div>
              <div style={{
                display: 'grid',
                gridTemplateColumns: '1fr 1fr',
                gap: '12px',
                fontSize: '12px'
              }}>
                <div>
                  <span style={{fontWeight: '600', color: '#333', marginRight: '4px'}}>Batch:</span>
                  <span style={{color: '#666'}}>{process.batch_ref}</span>
                </div>
                <div>
                  <span style={{fontWeight: '600', color: '#333', marginRight: '4px'}}>Date:</span>
                  <span style={{color: '#666'}}>{process.report_date}</span>
                </div>
                <div>
                  <span style={{fontWeight: '600', color: '#333', marginRight: '4px'}}>Status:</span>
                  <span style={{
                    display: 'inline-block',
                    padding: '4px 8px',
                    borderRadius: '3px',
                    fontSize: '11px',
                    fontWeight: '600',
                    backgroundColor: process.status === 'COMPLETED' ? '#e6f7f0' : process.status === 'FAILED' ? '#ffebee' : '#e3f2fd',
                    color: process.status === 'COMPLETED' ? '#0a6e4f' : process.status === 'FAILED' ? '#c62828' : '#1565c0'
                  }}>
                    {process.status}
                  </span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
