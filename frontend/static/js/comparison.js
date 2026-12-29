/* ==========================================================================
   Phase 5: Fair Performance Comparison Runner & Chart.js Visualizer
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  const form = document.getElementById('comparison-form');
  const btnRun = document.getElementById('btn-run-comparison');
  const statusMsg = document.getElementById('cmp-status-msg');
  const seedNode = document.getElementById('cmp-latest-seed');
  const api = window.SignalAPI;
  const { showToast, escapeHtml } = window.SignalUI;
  const { applyGlobalDefaults } = window.SignalCharts;
  applyGlobalDefaults();

  let barChart = null;

  function renderChart(c) {
    const canvas = document.getElementById('cmpBarChart');
    if (!canvas || typeof window.Chart === 'undefined' || !c) return;
    if (barChart) barChart.destroy();

    barChart = new window.Chart(canvas, {
      type: 'bar',
      data: {
        labels: ['Avg Wait (s)', 'Avg Queue', 'Throughput (/min)', 'Avg Switches'],
        datasets: [
          {
            label: `Fixed-Time (${c.fixed_green_sec}s)`,
            data: [c.fx_avg_wait_sec, c.fx_avg_queue, c.fx_throughput_veh_min, c.fx_avg_switches],
            backgroundColor: 'rgba(245, 158, 11, 0.78)',
            borderRadius: 6,
          },
          {
            label: 'Q-Learning (Adaptive)',
            data: [c.rl_avg_wait_sec, c.rl_avg_queue, c.rl_throughput_veh_min, c.rl_avg_switches],
            backgroundColor: 'rgba(16, 185, 129, 0.85)',
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: 'bottom', labels: { color: '#94a3b8' } } },
        scales: {
          x: { grid: { display: false }, ticks: { color: '#94a3b8' } },
          y: { beginAtZero: true, grid: { color: 'rgba(148,163,184,0.12)' }, ticks: { color: '#94a3b8' } },
        },
      },
    });
  }

  function signedPct(v) {
    const num = Number(v || 0);
    return `${num >= 0 ? '+' : ''}${num.toFixed(2)}%`;
  }

  function renderLatest(c, historyCount) {
    if (!c) return;
    document.getElementById('cmp-wait-imp').textContent = signedPct(c.wait_improvement_pct);
    document.getElementById('cmp-queue-imp').textContent = signedPct(c.queue_improvement_pct);
    document.getElementById('cmp-tput-imp').textContent = signedPct(c.throughput_improvement_pct);
    document.getElementById('cmp-total-runs').textContent = String(historyCount);
    document.getElementById('cmp-active-label').textContent = c.label;

    const body = document.getElementById('cmp-metrics-body');
    body.innerHTML = `
      <tr>
        <td class="fw-600">Avg Waiting Time</td>
        <td class="mono">${c.fx_avg_wait_sec}s</td>
        <td class="mono text-green">${c.rl_avg_wait_sec}s</td>
        <td class="mono fw-600 ${c.wait_improvement_pct >= 0 ? 'text-green' : 'text-amber'}">${signedPct(c.wait_improvement_pct)}</td>
      </tr>
      <tr>
        <td class="fw-600">Avg Queue Length</td>
        <td class="mono">${c.fx_avg_queue}</td>
        <td class="mono text-green">${c.rl_avg_queue}</td>
        <td class="mono fw-600 ${c.queue_improvement_pct >= 0 ? 'text-green' : 'text-amber'}">${signedPct(c.queue_improvement_pct)}</td>
      </tr>
      <tr>
        <td class="fw-600">Total Vehicles Processed</td>
        <td class="mono">${c.fx_total_cleared}</td>
        <td class="mono text-cyan">${c.rl_total_cleared}</td>
        <td class="mono text-secondary">${c.rl_total_cleared - c.fx_total_cleared >= 0 ? '+' : ''}${c.rl_total_cleared - c.fx_total_cleared} veh</td>
      </tr>
      <tr>
        <td class="fw-600">Throughput (veh/min)</td>
        <td class="mono">${c.fx_throughput_veh_min}</td>
        <td class="mono text-cyan">${c.rl_throughput_veh_min}</td>
        <td class="mono fw-600 ${c.throughput_improvement_pct >= 0 ? 'text-green' : 'text-amber'}">${signedPct(c.throughput_improvement_pct)}</td>
      </tr>
      <tr>
        <td class="fw-600">Avg Phase Switches</td>
        <td class="mono">${c.fx_avg_switches}</td>
        <td class="mono">${c.rl_avg_switches}</td>
        <td class="mono text-secondary">${(c.rl_avg_switches - c.fx_avg_switches).toFixed(1)}</td>
      </tr>
      <tr>
        <td class="fw-600">Avg Cumulative Reward</td>
        <td class="mono">${c.fx_avg_reward}</td>
        <td class="mono text-green">${c.rl_avg_reward}</td>
        <td class="mono text-cyan">${(c.rl_avg_reward - c.fx_avg_reward).toFixed(2)}</td>
      </tr>
    `;
    renderChart(c);
  }

  function renderHistory(rows = []) {
    const body = document.getElementById('cmp-history-body');
    if (!body) return;
    body.innerHTML = rows
      .map(
        (c) => `
          <tr>
            <td class="fw-600">${escapeHtml(c.label)}</td>
            <td><span class="badge badge-neutral">${escapeHtml(c.scenario_name)}</span></td>
            <td class="mono text-xs">${c.episodes_count}ep / ${c.episode_duration_sec}s</td>
            <td class="mono">${c.fx_avg_wait_sec}s</td>
            <td class="mono text-green">${c.rl_avg_wait_sec}s</td>
            <td class="mono ${c.wait_improvement_pct >= 0 ? 'text-green' : 'text-amber'}">${signedPct(c.wait_improvement_pct)}</td>
            <td class="mono ${c.queue_improvement_pct >= 0 ? 'text-green' : 'text-amber'}">${signedPct(c.queue_improvement_pct)}</td>
            <td class="mono ${c.throughput_improvement_pct >= 0 ? 'text-green' : 'text-amber'}">${signedPct(c.throughput_improvement_pct)}</td>
          </tr>
        `
      )
      .join('');
  }

  const initialLatest = seedNode ? JSON.parse(seedNode.textContent || 'null') : null;
  if (initialLatest) renderChart(initialLatest);

  form?.addEventListener('submit', async (e) => {
    e.preventDefault();
    btnRun.disabled = true;
    btnRun.textContent = 'Running...';
    statusMsg.classList.remove('hidden');
    statusMsg.textContent = 'Evaluating Fixed-Time vs. Q-Learning on identical random seeds...';

    try {
      const res = await api.post('/api/comparison/run', {
        scenario: document.getElementById('cmp-scenario').value,
        episodes: Number(document.getElementById('cmp-episodes').value),
        episode_duration_sec: Number(document.getElementById('cmp-duration').value),
        fixed_green_sec: Number(document.getElementById('cmp-fixed-green').value),
        base_seed: 9000,
      });
      renderLatest(res.data.saved, res.data.history.length);
      renderHistory(res.data.history);
      statusMsg.textContent = 'Benchmark completed and saved to SQLite.';
      statusMsg.className = 'text-sm text-green mt-3';
      showToast(res.message, 'success');
    } catch (err) {
      statusMsg.textContent = err.message;
      statusMsg.className = 'text-sm text-red mt-3';
      showToast(err.message, 'error');
    } finally {
      btnRun.disabled = false;
      btnRun.textContent = 'Run Benchmark';
    }
  });
});
