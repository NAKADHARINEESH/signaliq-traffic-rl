/* ==========================================================================
   Database Inspector Page — Live Schema Switching, Integrity Check & Logs
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  const schemaNode = document.getElementById('schema-json-data');
  let tables = schemaNode ? JSON.parse(schemaNode.textContent || '[]') : [];

  const { escapeHtml, showToast } = window.SignalUI;
  const api = window.SignalAPI;

  const titleEl = document.getElementById('selected-table-title');
  const purposeEl = document.getElementById('selected-table-purpose');
  const badgesEl = document.getElementById('selected-table-badges');
  const colsBody = document.getElementById('schema-columns-body');
  const logsBody = document.getElementById('system-logs-body');
  const logFilter = document.getElementById('log-level-filter');

  function renderTableDetails(tableName) {
    const t = tables.find((item) => item.name === tableName);
    if (!t || !colsBody) return;

    titleEl.textContent = t.name;
    purposeEl.textContent = t.purpose;
    badgesEl.innerHTML = `
      <span class="badge badge-cyan">${escapeHtml(t.phase)}</span>
      <span class="badge badge-neutral mono">${t.row_count} rows</span>
      <span class="badge badge-blue mono">${t.index_count} idx</span>
    `;

    colsBody.innerHTML = t.columns
      .map((col) => {
        const keys = [];
        if (col.primary_key) keys.push('<span class="badge badge-green">PK</span>');
        if (col.foreign_key) {
          keys.push(`<span class="badge badge-blue mono" title="${escapeHtml(col.foreign_key)}">FK &rarr; ${escapeHtml(col.foreign_key.split(' ')[0])}</span>`);
        }
        return `
          <tr>
            <td class="mono fw-600 text-cyan">${escapeHtml(col.name)}</td>
            <td class="mono text-xs">${escapeHtml(col.type)}</td>
            <td class="text-xs">${col.notnull ? '<span class="text-amber">NOT NULL</span>' : '<span class="text-muted">NULL</span>'}</td>
            <td class="mono text-xs text-secondary">${col.default_value !== null ? escapeHtml(col.default_value) : '—'}</td>
            <td><div style="display:flex;gap:0.35rem;flex-wrap:wrap;">${keys.join('') || '<span class="text-muted text-xs">—</span>'}</div></td>
          </tr>
        `;
      })
      .join('');
  }

  async function refreshLogs() {
    if (!logsBody) return;
    const level = logFilter?.value || '';
    const url = level ? `/api/system/logs?limit=40&level=${encodeURIComponent(level)}` : '/api/system/logs?limit=40';
    try {
      const res = await api.get(url);
      const logs = res.data || [];
      if (logs.length === 0) {
        logsBody.innerHTML = '<tr><td colspan="5" class="text-muted" style="text-align:center;padding:1.5rem;">No log entries match this filter.</td></tr>';
        return;
      }
      logsBody.innerHTML = logs
        .map((log) => {
          const tone = log.level === 'ERROR' ? 'red' : log.level === 'WARNING' ? 'amber' : 'cyan';
          return `
            <tr>
              <td class="mono text-xs text-secondary">${escapeHtml(log.created_at)}</td>
              <td><span class="badge badge-${tone}"><span class="status-dot"></span>${escapeHtml(log.level)}</span></td>
              <td class="mono text-xs">${escapeHtml(log.module)}</td>
              <td class="fw-600">${escapeHtml(log.event)}</td>
              <td class="text-secondary text-xs">${escapeHtml(log.details)}</td>
            </tr>
          `;
        })
        .join('');
    } catch (err) {
      showToast(err.message, 'error');
    }
  }

  document.getElementById('schema-table-list')?.addEventListener('click', (e) => {
    const btn = e.target.closest('.schema-table-btn');
    if (!btn) return;
    document.querySelectorAll('.schema-table-btn').forEach((b) => b.classList.remove('active'));
    btn.classList.add('active');
    renderTableDetails(btn.dataset.tableName);
  });

  document.getElementById('btn-integrity-check')?.addEventListener('click', async (e) => {
    const btn = e.currentTarget;
    const box = document.getElementById('integrity-result');
    btn.disabled = true;
    try {
      const res = await api.post('/api/database/integrity-check');
      const d = res.data;
      box.classList.remove('hidden', 'callout-green', 'callout-amber');
      box.classList.add(d.healthy ? 'callout-green' : 'callout-amber');
      box.innerHTML = `
        <div>
          <strong>PRAGMA integrity_check:</strong>
          <span class="mono">${escapeHtml(d.integrity_messages.join(', '))}</span> &middot;
          Foreign Key Violations: <span class="mono">${d.foreign_key_violations}</span>
        </div>
      `;
      showToast(res.message, d.healthy ? 'success' : 'warning');
      await refreshLogs();
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById('btn-refresh-db')?.addEventListener('click', () => {
    window.location.reload();
  });

  logFilter?.addEventListener('change', refreshLogs);

  if (tables.length > 0) {
    renderTableDetails(tables[0].name);
  }
});
