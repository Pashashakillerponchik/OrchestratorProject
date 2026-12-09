        // Load processes
        async function loadProcesses() {
            try {
                const res = await axios.get(`${API_BASE}/processes?limit=20`);
                const html = (res.data.processes || []).reverse().map(p => `
                    <div class="process-card" onclick="showProcessDetails('${p.process_id}')">
                        <div style="font-weight: 600; color: #333; margin-bottom: 6px;">
                            ${p.batch_ref} - ${p.report_date}
                        </div>
                        <div style="font-size: 12px; color: #666;">
                            Status: <span class="badge ${p.status === 'COMPLETED' ? 'badge-success' : 'badge-error'}">${p.status}</span>
                        </div>
                    </div>
                `).join('');
                document.getElementById('processList').innerHTML = html || '<div class="loading">No processes yet</div>';
            } catch (err) {
                console.error('Processes error:', err);
            }
        }

        // Show process details in modal
        async function showProcessDetails(processId) {
            try {
                const modal = document.getElementById('processModal');
                const content = document.getElementById('processModalContent');
                
                content.innerHTML = '<div class="loading">Loading...</div>';
                modal.classList.add('active');
                
                // Get issues
                const issuesRes = await axios.get(`${API_BASE}/data/incorrect-records?limit=1000`);
                const allIssues = issuesRes.data.issues || [];
                
                // Count issues by type
                const issuesByType = {};
                const issuesByTable = {};
                
                allIssues.forEach(issue => {
                    const type = issue.check || 'Unknown';
                    const table = issue.table || 'N/A';
                    
                    issuesByType[type] = (issuesByType[type] || 0) + 1;
                    issuesByTable[table] = (issuesByTable[table] || 0) + 1;
                });
                
                // Build content
                let html = `
                    <h3>Process Information</h3>
                    <div style="background: #f5f5f5; padding: 12px; border-radius: 4px; margin-bottom: 20px;">
                        <div style="margin-bottom: 8px;"><strong>Total Issues:</strong> ${allIssues.length}</div>
                    </div>
                    
                    <h3>Issues by Type</h3>
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-bottom: 20px;">
                `;
                
                Object.entries(issuesByType).forEach(([type, count]) => {
                    html += `
                        <div style="background: #f5f5f5; padding: 12px; border-radius: 4px; border-left: 3px solid #c62828;">
                            <div style="font-weight: 600; color: #333; font-size: 13px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${type}">${type}</div>
                            <div style="color: #c62828; font-size: 20px; font-weight: 700; margin-top: 4px;">${count}</div>
                        </div>
                    `;
                });
                
                html += `
                    </div>
                    
                    <h3>Issues by Table (Top 10)</h3>
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-bottom: 20px;">
                `;
                
                Object.entries(issuesByTable).sort((a, b) => b[1] - a[1]).slice(0, 10).forEach(([table, count]) => {
                    html += `
                        <div style="background: #f5f5f5; padding: 12px; border-radius: 4px;">
                            <div style="font-weight: 600; color: #333; font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; margin-bottom: 4px;" title="${table}">${table}</div>
                            <div style="color: #0066cc; font-size: 18px; font-weight: 700;">${count}</div>
                        </div>
                    `;
                });
                
                html += `
                    </div>
                    
                    <h3>Sample Issues (First 20)</h3>
                    <div class="table-wrapper">
                        <table>
                            <thead>
                                <tr>
                                    <th>Table</th>
                                    <th>Row</th>
                                    <th>Field</th>
                                    <th>Type</th>
                                    <th>Details</th>
                                </tr>
                            </thead>
                            <tbody>
                `;
                
                allIssues.slice(0, 20).forEach(issue => {
                    let field = 'N/A';
                    let details = issue.message || '';
                    if (details.includes(':')) {
                        const parts = details.split(':');
                        field = parts[0].trim();
                        details = parts.slice(1).join(':').trim();
                    }
                    
                    html += `
                        <tr>
                            <td>${issue.table || 'N/A'}</td>
                            <td>${issue.row || 'N/A'}</td>
                            <td>${field}</td>
                            <td><span class="badge badge-error" style="font-size: 10px;">${issue.check || 'Unknown'}</span></td>
                            <td style="max-width: 300px; overflow: hidden; text-overflow: ellipsis;">${details}</td>
                        </tr>
                    `;
                });
                
                html += `
                            </tbody>
                        </table>
                    </div>
                    ${allIssues.length > 20 ? `<p style="margin-top: 12px; font-size: 12px; color: #999;">Showing 20 of ${allIssues.length} issues</p>` : ''}
                `;
                
                content.innerHTML = html;
            } catch (err) {
                console.error('Error loading process details:', err);
                document.getElementById('processModalContent').innerHTML = `<div class="error">Error loading details: ${err.message}</div>`;
            }
        }

        // Close process modal
        function closeProcessModal() {
            document.getElementById('processModal').classList.remove('active');
        }

        // Close modal when clicking outside
        window.addEventListener('click', function(e) {
            const modal = document.getElementById('processModal');
            if (modal && e.target === modal) {
                closeProcessModal();
            }
        });
