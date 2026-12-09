// src/ui/components/Dashboard.jsx
import React from 'react';

export const DashboardComponent = () => {
  const [metrics, setMetrics] = React.useState({
    totalProcesses: 0,
    successRate: 0,
    successful: 0,
    failed: 0
  });

  React.useEffect(() => {
    loadDashboard();
  }, []);

  const loadDashboard = async () => {
    try {
      const res = await fetch('/api/dashboard/summary');
      const data = await res.json();
      setMetrics({
        totalProcesses: data.total_processes,
        successRate: data.success_rate,
        successful: data.successful,
        failed: data.failed
      });
    } catch (err) {
      console.error('Dashboard error:', err);
    }
  };

  return (
    <div className="card">
      <h2>Dashboard</h2>
      <div className="grid-2">
        <div className="metric-card">
          <h4>Total Processes</h4>
          <div className="metric-value">{metrics.totalProcesses}</div>
        </div>
        <div className="metric-card">
          <h4>Success Rate</h4>
          <div className="metric-value">{metrics.successRate.toFixed(1)}%</div>
        </div>
      </div>
      <div className="grid-2">
        <div className="metric-card">
          <h4>Successful</h4>
          <div className="metric-value" style={{color: '#0a6e4f'}}>
            {metrics.successful}
          </div>
        </div>
        <div className="metric-card">
          <h4>Failed</h4>
          <div className="metric-value" style={{color: '#c62828'}}>
            {metrics.failed}
          </div>
        </div>
      </div>
    </div>
  );
};
