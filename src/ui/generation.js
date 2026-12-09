// Enhanced data generation functions

const SYSTEM_TABLES = ['sqlite_sequence', 'sqlite_stat1', 'sqlite_stat3', 'sqlite_stat4', 'svc_run', 'svc_step_log', 'svc_load_batch', 'test_data', 'krs_exposure_result', 'orprr_risk_result', 'meta_table', 'meta_data_link'];

function isSystemTable(tableName) {
    const lower = tableName.toLowerCase();
    return SYSTEM_TABLES.includes(tableName) || 
           lower.startsWith('sqlite_') ||
           lower.startsWith('meta_');
}

function resetToDefaults() {
    if (confirm('Reset all generated data to original from data folder? This will overwrite any changes.')) {
        document.getElementById('genResult').innerHTML = '<div class="loading">Resetting to default data...</div>';
        axios.post(`${API_BASE}/data/reset`)
            .then(res => {
                document.getElementById('genResult').innerHTML = `
                    <div class="success-message">
                        ✓ Data Reset Successfully!<br>
                        All tables have been restored to original state from data folder.
                    </div>
                `;
                // Reset form
                document.querySelectorAll('.table-rows').forEach(input => {
                    input.value = '100';
                });
                document.querySelectorAll('.table-errors').forEach(input => {
                    input.value = '10';
                });
                updateErrorsSummary();
            })
            .catch(err => {
                document.getElementById('genResult').innerHTML = `<div class="error">Error: ${err.response?.data?.error || err.message}</div>`;
            });
    }
}

function updateErrorsSummary() {
    const selectedTables = document.querySelectorAll('.table-selector:checked');
    const summaryDiv = document.getElementById('errorsSummary');
    
    if (!summaryDiv) {
        return; // Element doesn't exist yet
    }
    
    if (selectedTables.length === 0) {
        summaryDiv.style.display = 'none';
        return;
    }
    
    let totalRows = 0;
    let totalErrors = 0;
    let details = [];
    
    selectedTables.forEach(checkbox => {
        const table = checkbox.getAttribute('data-table');
        const rows = parseInt(document.querySelector(`.table-rows[data-table="${table}"]`).value) || 0;
        const errors = parseInt(document.querySelector(`.table-errors[data-table="${table}"]`).value) || 0;
        
        totalRows += rows;
        totalErrors += errors;
        
        const errorPercent = rows > 0 ? (errors / rows * 100).toFixed(1) : 0;
        details.push(`<li style="padding: 4px 0; color: #666;">${table}: <strong>${errors}</strong> errors / <strong>${rows}</strong> rows (<strong>${errorPercent}%</strong>)</li>`);
    });
    
    const totalPercent = totalRows > 0 ? (totalErrors / totalRows * 100).toFixed(1) : 0;
    
    let html = `
        <h4 style="margin: 0 0 12px 0; color: #333;">Summary</h4>
        <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-bottom: 16px;">
            <div style="background: white; padding: 12px; border-radius: 4px; border-left: 3px solid #0066cc;">
                <div style="font-size: 12px; color: #666; margin-bottom: 4px;">Total Rows</div>
                <div style="font-size: 24px; font-weight: 700; color: #0066cc;">${totalRows}</div>
            </div>
            <div style="background: white; padding: 12px; border-radius: 4px; border-left: 3px solid #c62828;">
                <div style="font-size: 12px; color: #666; margin-bottom: 4px;">Total Errors</div>
                <div style="font-size: 24px; font-weight: 700; color: #c62828;">${totalErrors}</div>
            </div>
            <div style="background: white; padding: 12px; border-radius: 4px; border-left: 3px solid #f57c00;">
                <div style="font-size: 12px; color: #666; margin-bottom: 4px;">Error Rate</div>
                <div style="font-size: 24px; font-weight: 700; color: #f57c00;">${totalPercent}%</div>
            </div>
        </div>
        <h4 style="margin: 0 0 8px 0; color: #333; font-size: 13px;">By Table</h4>
        <ul style="margin: 0; padding-left: 20px;">
            ${details.join('')}
        </ul>
    `;
    
    summaryDiv.innerHTML = html;
    summaryDiv.style.display = 'block';
}

async function loadTablesForGeneration() {
    const service = document.getElementById('genService').value;
    const container = document.getElementById('tablesConfigContainer');
    
    try {
        container.innerHTML = '<div class="loading">Loading tables...</div>';
        
        const res = await axios.get(`${API_BASE}/data/tables?service=${service}`);
        let tables = res.data.tables || [];
        
        // Отфильтровать системные таблицы
        tables = tables.filter(t => !isSystemTable(t));
        
        if (tables.length === 0) {
            container.innerHTML = '<div class="error">No tables found. Run a validation process first to load data.</div>';
            return;
        }
        
        let html = '<div style="display: grid; gap: 12px;">';
        
        // Header
        html += `
            <div style="display: grid; grid-template-columns: auto 1fr auto auto; gap: 12px; padding-bottom: 12px; border-bottom: 2px solid #0066cc; font-weight: 600; color: #0066cc;">
                <div style="width: 18px; text-align: center;">✓</div>
                <div>Table Name</div>
                <div style="width: 100px; text-align: center;">Rows</div>
                <div style="width: 90px; text-align: center;">Errors</div>
            </div>
        `;
        
        tables.forEach(table => {
            html += `
                <div style="background: white; padding: 12px; border: 1px solid #d0d0d0; border-radius: 4px; display: grid; grid-template-columns: auto 1fr auto auto; gap: 12px; align-items: center;">
                    <input type="checkbox" class="table-selector" data-table="${table}" style="width: 18px; height: 18px; cursor: pointer;">
                    <div style="font-weight: 500; color: #333;">${table}</div>
                    <input type="number" class="table-rows" data-table="${table}" min="10" max="10000" value="100" placeholder="Rows" style="width: 100px; padding: 6px;" title="Number of rows to generate" onchange="updateErrorsSummary()">
                    <input type="number" class="table-errors" data-table="${table}" min="0" max="10000" value="10" placeholder="Errors" style="width: 90px; padding: 6px;" title="Number of rows with errors" onchange="updateErrorsSummary()">
                </div>
            `;
        });
        html += '</div>';
        html += '<div style="margin-top: 16px; display: flex; gap: 12px;">';
        html += '<button class="btn btn-primary" onclick="generateTestData()" style="flex: 1;">Generate Test Data</button>';
        html += '<button class="btn" onclick="resetToDefaults()" style="background-color: #666; color: white; padding: 8px 16px; border-radius: 4px; border: none; cursor: pointer; font-size: 13px; font-weight: 500;">Reset Data to Default</button>';
        html += '</div>';
        html += '<div id="errorsSummary" style="margin-top: 16px; padding: 16px; background: #f9f9f9; border: 1px solid #e0e0e0; border-radius: 4px; display: none;"></div>';
        container.innerHTML = html;
        updateErrorsSummary();
    } catch (err) {
        container.innerHTML = '<div class="error">Error loading tables: ' + err.message + '</div>';
    }
}

async function generateTestData() {
    const service = document.getElementById('genService').value;
    const selectedTables = document.querySelectorAll('.table-selector:checked');
    
    if (selectedTables.length === 0) {
        document.getElementById('genResult').innerHTML = '<div class="error">Please select at least one table</div>';
        return;
    }
    
    const tablesConfig = Array.from(selectedTables).map(checkbox => ({
        name: checkbox.getAttribute('data-table'),
        rows: parseInt(document.querySelector(`.table-rows[data-table="${checkbox.getAttribute('data-table')}"]`).value),
        error_rate: parseInt(document.querySelector(`.table-errors[data-table="${checkbox.getAttribute('data-table')}"]`).value)
    }));
    
    try {
        document.getElementById('genResult').innerHTML = '<div class="loading">Generating data for ' + selectedTables.length + ' tables...</div>';
        
        const res = await axios.post(`${API_BASE}/data/generate`, {
            service: service,
            tables: tablesConfig
        });
        
        if (res.data.success) {
            let html = `
                <div class="success-message">
                    ✓ Test Data Generated Successfully!<br>
                    Service: <strong>${service}</strong><br>
                    Tables: <strong>${res.data.tables_generated}</strong><br>
                    Total Rows: <strong>${res.data.total_rows}</strong><br>
                    Rows with Errors: <strong>${res.data.total_rows_with_errors}</strong>
                </div>
                <div style="margin-top: 20px;">
                    <h3>Generated Tables</h3>
                    <div style="overflow-x: auto; border: 1px solid #e0e0e0; border-radius: 4px;">
                        <table>
                            <thead><tr><th>Table</th><th>Rows</th><th>Rows with Errors</th><th>Error Rate</th></tr></thead>
                            <tbody>
            `;
            
            res.data.generated_tables.forEach(t => {
                html += `
                    <tr>
                        <td style="font-weight: 500;">${t.name}</td>
                        <td>${t.rows_generated}</td>
                        <td style="color: #c62828; font-weight: 600;">${t.rows_with_errors}</td>
                        <td>${t.error_rate.toFixed(1)}%</td>
                    </tr>
                `;
            });
            
            html += `
                            </tbody>
                        </table>
                    </div>
                </div>
            `;
            
            document.getElementById('genResult').innerHTML = html;
        } else {
            document.getElementById('genResult').innerHTML = '<div class="error">Error: ' + (res.data.error || 'Unknown error') + '</div>';
        }
    } catch (err) {
        let errorMsg = err.response?.data?.error || err.message || 'Generation failed';
        document.getElementById('genResult').innerHTML = '<div class="error">Error: ' + errorMsg + '</div>';
    }
}
