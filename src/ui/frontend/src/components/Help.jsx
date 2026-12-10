export default function Help() {
  return (
    <div className="card">
      <h2>Help</h2>
      <div className="info-box">
        <h4>What is this system?</h4>
        <p>Business Process Orchestrator validates data from KRS and ORPRR microservices using 40+ validation rules.</p>
      </div>
      <div className="info-box">
        <h4>How to run validation?</h4>
        <p>Go to Process tab, enter batch reference and date, then click Start Process.</p>
      </div>
      <div className="info-box">
        <h4>What validation checks are performed?</h4>
        <p>NULL detection, type validation, decimal precision, date format validation, range checks, and referential integrity.</p>
      </div>
      <div className="info-box">
        <h4>How to generate test data?</h4>
        <p>Use Generate Data tab to create test data with configurable error rates for testing validation rules.</p>
      </div>
    </div>
  );
}
