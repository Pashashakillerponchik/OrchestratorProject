import { useState } from 'react';
import { RunProcess, RecentProcesses } from './components/Process.jsx';
import ProcessDetails from './components/ProcessDetails.jsx';
import DataGeneration from './components/DataGeneration.jsx';
import ViewData from './components/ViewData.jsx';
import Help from './components/Help.jsx';
import Dashboard from './components/Dashboard.jsx';

const TABS = [
  { id: 'process', label: 'Process' },
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'generate', label: 'Generate Data' },
  { id: 'viewdata', label: 'View Data' },
  { id: 'help', label: 'Help' },
];

export default function App() {
  const [tab, setTab] = useState('process');
  const [openProcess, setOpenProcess] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);

  return (
    <div className="container">
      <header>
        <h1>Business Process Orchestrator</h1>
        <p>Data Validation and Orchestration System</p>
      </header>

      <div className="tabs">
        {TABS.map((t) => (
          <button key={t.id} className={`tab-btn${tab === t.id ? ' active' : ''}`} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'process' && (
        <div className="tab-content active">
          <RunProcess onFinished={() => setRefreshKey((k) => k + 1)} />
          <RecentProcesses onOpen={setOpenProcess} refreshKey={refreshKey} />
        </div>
      )}
      {tab === 'dashboard' && <div className="tab-content active"><Dashboard /></div>}
      {tab === 'generate' && <div className="tab-content active"><DataGeneration /></div>}
      {tab === 'viewdata' && <div className="tab-content active"><ViewData /></div>}
      {tab === 'help' && <div className="tab-content active"><Help /></div>}

      {openProcess && <ProcessDetails processId={openProcess} onClose={() => setOpenProcess(null)} />}
    </div>
  );
}
