/* ==========================================================================
   Phase 5: Interactive Traffic & AI Analytics (6 Real Chart.js Charts)
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  const seedNode = document.getElementById('analytics-seed-data');
  if (!seedNode || typeof window.Chart === 'undefined') return;

  const { palette, applyGlobalDefaults } = window.SignalCharts;
  applyGlobalDefaults();
  const api = window.SignalAPI;
  const { showToast } = window.SignalUI;

  const charts = {};

  function destroyChart(key) {
    if (charts[key]) {
      charts[key].destroy();
      charts[key] = null;
    }
  }

  function renderAll(data) {
    const sim = data.simulation || {};
    const tr = data.training || {};
    const eps = tr.episodes || [];
    const epLabels = eps.map((e) => `E${e.episode_number}`);
    const latestCmp = data.latest_comparison;

    // 1. Vehicle Count by Direction (Spawned vs Cleared)
    destroyChart('dir');
    const c1 = document.getElementById('chartDirectionCounts');
    if (c1) {
      charts.dir = new window.Chart(c1, {
        type: 'bar',
        data: {
          labels: ['North', 'South', 'East', 'West'],
          datasets: [
            {
              label: 'Spawned',
              data: ['north', 'south', 'east', 'west'].map((d) => sim.spawned_by_dir?.[d] ?? 0),
              backgroundColor: 'rgba(59, 130, 246, 0.78)',
              borderRadius: 6,
            },
            {
              label: 'Cleared',
              data: ['north', 'south', 'east', 'west'].map((d) => sim.cleared_by_dir?.[d] ?? 0),
              backgroundColor: 'rgba(16, 185, 129, 0.82)',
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
            y: { beginAtZero: true, grid: { color: palette.grid }, ticks: { color: '#94a3b8', precision: 0 } },
          },
        },
      });
    }

    // 2. Average Waiting Time over Training Episodes
    destroyChart('wait');
    const c2 = document.getElementById('chartAvgWait');
    if (c2) {
      charts.wait = new window.Chart(c2, {
        type: 'line',
        data: {
          labels: epLabels,
          datasets: [
            {
              label: 'Avg Wait Time (s)',
              data: eps.map((e) => e.avg_wait_time_sec),
              borderColor: palette.amber,
              backgroundColor: 'rgba(245, 158, 11, 0.12)',
              fill: true,
              tension: 0.25,
              borderWidth: 2,
              pointRadius: 0,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: 'bottom', labels: { color: '#94a3b8' } } },
          scales: {
            x: { grid: { color: 'rgba(148,163,184,0.08)' }, ticks: { color: '#94a3b8', maxTicksLimit: 10 } },
            y: { beginAtZero: true, grid: { color: palette.grid }, ticks: { color: '#94a3b8' } },
          },
        },
      });
    }

    // 3. Queue Length Comparison (Fixed-Time vs RL if benchmark exists, else live N/S/E/W)
    destroyChart('queue');
    const c3 = document.getElementById('chartQueueComparison');
    if (c3) {
      if (latestCmp) {
        charts.queue = new window.Chart(c3, {
          type: 'bar',
          data: {
            labels: ['Avg Queue Length', 'Avg Wait Time (s)', 'Avg Switches'],
            datasets: [
              {
                label: `Fixed-Time (${latestCmp.fixed_green_sec}s)`,
                data: [latestCmp.fx_avg_queue, latestCmp.fx_avg_wait_sec, latestCmp.fx_avg_switches],
                backgroundColor: 'rgba(245, 158, 11, 0.78)',
                borderRadius: 6,
              },
              {
                label: 'Q-Learning (Adaptive)',
                data: [latestCmp.rl_avg_queue, latestCmp.rl_avg_wait_sec, latestCmp.rl_avg_switches],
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
              y: { beginAtZero: true, grid: { color: palette.grid }, ticks: { color: '#94a3b8' } },
            },
          },
        });
      } else {
        charts.queue = new window.Chart(c3, {
          type: 'bar',
          data: {
            labels: ['North', 'South', 'East', 'West'],
            datasets: [
              {
                label: 'Live Queue Length',
                data: ['north', 'south', 'east', 'west'].map((d) => sim.queues?.[d] ?? 0),
                backgroundColor: [palette.cyan, palette.blue, palette.green, palette.amber],
                borderRadius: 6,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
              x: { grid: { display: false }, ticks: { color: '#94a3b8' } },
              y: { beginAtZero: true, grid: { color: palette.grid }, ticks: { color: '#94a3b8', precision: 0 } },
            },
          },
        });
      }
    }

    // 4. Traffic Throughput Over Time
    destroyChart('throughput');
    const c4 = document.getElementById('chartThroughput');
    if (c4) {
      charts.throughput = new window.Chart(c4, {
        type: 'line',
        data: {
          labels: epLabels,
          datasets: [
            {
              label: 'Throughput (veh/min)',
              data: tr.throughput_series || [],
              borderColor: palette.blue,
              backgroundColor: 'rgba(59, 130, 246, 0.14)',
              fill: true,
              tension: 0.25,
              borderWidth: 2,
              pointRadius: 0,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: 'bottom', labels: { color: '#94a3b8' } } },
          scales: {
            x: { grid: { color: 'rgba(148,163,184,0.08)' }, ticks: { color: '#94a3b8', maxTicksLimit: 10 } },
            y: { beginAtZero: true, grid: { color: palette.grid }, ticks: { color: '#94a3b8' } },
          },
        },
      });
    }

    // 5. Training Reward Over Episodes (+ 5-ep Moving Avg)
    destroyChart('reward');
    const c5 = document.getElementById('chartRewardCurve');
    if (c5) {
      charts.reward = new window.Chart(c5, {
        type: 'line',
        data: {
          labels: epLabels,
          datasets: [
            {
              label: 'Episode Reward',
              data: eps.map((e) => e.total_reward),
              borderColor: 'rgba(34, 211, 238, 0.5)',
              borderWidth: 1.5,
              tension: 0.2,
              pointRadius: 0,
            },
            {
              label: '5-Ep Moving Avg',
              data: tr.moving_avg_reward || [],
              borderColor: palette.cyan,
              borderWidth: 2.5,
              tension: 0.3,
              pointRadius: 0,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: 'bottom', labels: { color: '#94a3b8' } } },
          scales: {
            x: { grid: { color: 'rgba(148,163,184,0.08)' }, ticks: { color: '#94a3b8', maxTicksLimit: 10 } },
            y: { grid: { color: palette.grid }, ticks: { color: '#94a3b8' } },
          },
        },
      });
    }

    // 6. AI Learning Performance (Epsilon Decay vs Q-States Discovered)
    destroyChart('perf');
    const c6 = document.getElementById('chartLearningPerf');
    if (c6) {
      charts.perf = new window.Chart(c6, {
        type: 'line',
        data: {
          labels: epLabels,
          datasets: [
            {
              label: 'Q-States Discovered',
              data: eps.map((e) => e.q_states_visited),
              borderColor: palette.cyan,
              yAxisID: 'yStates',
              borderWidth: 2,
              tension: 0.2,
              pointRadius: 0,
            },
            {
              label: 'Epsilon (ε)',
              data: eps.map((e) => e.epsilon),
              borderColor: palette.green,
              yAxisID: 'yEps',
              borderDash: [5, 4],
              borderWidth: 2,
              tension: 0.2,
              pointRadius: 0,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: 'bottom', labels: { color: '#94a3b8' } } },
          scales: {
            x: { grid: { color: 'rgba(148,163,184,0.08)' }, ticks: { color: '#94a3b8', maxTicksLimit: 10 } },
            yStates: { position: 'left', beginAtZero: true, grid: { color: palette.grid }, ticks: { color: palette.cyan } },
            yEps: { position: 'right', min: 0, max: 1.05, grid: { drawOnChartArea: false }, ticks: { color: palette.green } },
          },
        },
      });
    }
  }

  const initialData = JSON.parse(seedNode.textContent || '{}');
  renderAll(initialData);

  document.getElementById('btn-refresh-analytics')?.addEventListener('click', async () => {
    try {
      const res = await api.get('/api/analytics/data');
      renderAll(res.data);
      showToast('Analytics refreshed with latest backend data.', 'success');
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
});
