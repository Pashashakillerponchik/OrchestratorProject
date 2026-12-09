// src/ui/components/DataIssues.jsx
import React from 'react';

export const DataIssuesComponent = () => {
  const [service, setService] = React.useState('KRS');
  const [issues, setIssues] = React.useState([]);
  const [loading, setLoading] = React.useState(false);
  const [errorTypes, setErrorTypes] = React.useState({});

  React.useEffect(() => {
    loadIssues();
  }, [service]);

  const loadIssues = async () => {
    setLoading(true);
    try {
      const res = await fetch(`/api/data/incorrect-records?service=${service}&limit=1000`);
      const data = await res.json();
      
      const issuesArray = data.issues || [];
      setIssues(issuesArray);

      // Count error types
      const types = {};
      issuesArray.forEach(issue => {
        const type = issue.message?.split(':')[0] || 'Unknown';
        types[type] = (types[type] || 0) + 1;
      });
      setErrorTypes(types);
    } catch (err) {
      console.error('Error loading issues:', err);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return <div className="card"><div className="loading">Loading issues...</div></div>;
  }

  if (issues.length === 0) {
    return (
      <div className="card">
        <h2>Data Quality Issues</h2>
        <div className="success-message" style={{textAlign: 'center', padding: '48px'}}>
          <div style={{fontSize: '32px', marginBottom: '12px'}}>✓</div>
          <div style={{fontWeight: '600', color: '#0a6e4f'}}>No Issues Found</div>
          <div style={{color: '#0a6e4f', marginTop: '8px'}}>All data for {service} passed validation.</div>
        </div>
      </div>
    );
  }

  return (
    <div className="card">
      <h2>Data Quality Issues</h2>

      <div className="input-group">
        <label>Select Service</label>
        <select 
          value={service}
          onChange={(e) => setService(e.target.value)}
          style={{width: '100%', padding: '8px 12px', border: '1px solid #d0d0d0', borderRadius: '4px'}}
        >
          <option value="KRS">КРС</option>
          <option value="ORPRR">ОРПРР</option>
        </select>
      </div>

      <div style={{marginTop: '20px'}}>
        <h3>{service} - Total Issues: <span style={{color: '#c62828'}}>{issues.length}</span></h3>

        {Object.keys(errorTypes).length > 0 && (
          <div style={{
            background: '#f9f9f9',
            padding: '16px',
            borderRadius: '4px',
            marginBottom: '20px'
          }}>
            <h4 style={{margin: '0 0 12px 0'}}>Error Distribution</h4>
            <div style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
              gap: '12px'
            }}>
              {Object.entries(errorTypes).map(([type, count]) => (
                <div key={type} style={{
                  background: 'white',
                  padding: '12px',
                  borderRadius: '4px',
                  borderLeft: '3px solid #c62828'
                }}>
                  <div style={{fontWeight: '600', color: '#333', fontSize: '13px'}}>{type}</div>
                  <div style={{color: '#c62828', fontSize: '24px', fontWeight: '700', marginTop: '4px'}}>
                    {count}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div style={{overflowX: 'auto', border: '1px solid #e0e0e0', borderRadius: '4px'}}>
          <table style={{width: '100%', borderCollapse: 'collapse'}}>
            <thead>
              <tr style={{backgroundColor: '#f9f9f9'}}>
                <th style={{padding: '12px', textAlign: 'left', fontWeight: '600', borderBottom: '1px solid #e0e0e0'}}>
                  Table
                </th>
                <th style={{padding: '12px', textAlign: 'left', fontWeight: '600', borderBottom: '1px solid #e0e0e0'}}>
                  Row
                </th>
                <th style={{padding: '12px', textAlign: 'left', fontWeight: '600', borderBottom: '1px solid #e0e0e0'}}>
                  Field
                </th>
                <th style={{padding: '12px', textAlign: 'left', fontWeight: '600', borderBottom: '1px solid #e0e0e0'}}>
                  Error Type
                </th>
                <th style={{padding: '12px', textAlign: 'left', fontWeight: '600', borderBottom: '1px solid #e0e0e0'}}>
                  Details
                </th>
              </tr>
            </thead>
            <tbody>
              {issues.slice(0, 50).map((issue, idx) => {
                let field = 'N/A';
                let details = issue.message || '';
                if (details.includes(':')) {
                  const parts = details.split(':');
                  field = parts[0].trim();
                  details = parts.slice(1).join(':').trim();
                }

                return (
                  <tr key={idx} style={{borderBottom: '1px solid #f0f0f0'}}>
                    <td style={{padding: '10px 12px', fontWeight: '500'}}>{issue.table || 'N/A'}</td>
                    <td style={{padding: '10px 12px', textAlign: 'center'}}>{issue.row || 'N/A'}</td>
                    <td style={{padding: '10px 12px'}}>{field}</td>
                    <td style={{padding: '10px 12px'}}>
                      <span style={{
                        display: 'inline-block',
                        padding: '4px 8px',
                        borderRadius: '3px',
                        fontSize: '11px',
                        fontWeight: '600',
                        backgroundColor: '#ffebee',
                        color: '#c62828'
                      }}>
                        {issue.check || 'Unknown'}
                      </span>
                    </td>
                    <td style={{padding: '10px 12px', color: '#666', fontSize: '13px'}}>{details}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {issues.length > 50 && (
          <p style={{marginTop: '12px', fontSize: '12px', color: '#999'}}>
            Showing 50 of {issues.length} issues
          </p>
        )}
      </div>
    </div>
  );
};
