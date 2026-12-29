/* ==========================================================================
   SignalIQ Traffic Simulation Controller (API Loop + Telemetry + Chart.js)
   Physics run exclusively in Python backend; JS handles animation & UI.
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  const seedNode = document.getElementById('simulation-initial-state');
  const canvas = document.getElementById('sim-canvas');
  if (!canvas || !seedNode) return;

  const api = window.SignalAPI;
  const { showToast, escapeHtml } = window.SignalUI;
  const renderer = window.SimulationRenderer;

  let currentState = JSON.parse(seedNode.textContent || '{}');
  let prevVehicleMap = new Map();
  let lastTickAt = performance.now();
  let isStepping = false;
  let speedMultiplier = Number(currentState.config?.speed_multiplier || 1);
  let tickIntervalMs = 200; // 2x dt (0.2s) per request for crisp smooth interpolation

  // Buttons & Controls
  const btnStart = document.getElementById('btn-sim-start');
  const btnPause = document.getElementById('btn-sim-pause');
  const btnReset = document.getElementById('btn-sim-reset');
  const btnSave = document.getElementById('btn-sim-save');
  const densitySelect = document.getElementById('sim-density');
  const controllerSelect = document.getElementById('sim-controller');
  const controllerBadge = document.getElementById('sim-controller-badge');
  const aiDecisionCard = document.getElementById('ai-decision-card');
  const aiDecisionBody = document.getElementById('ai-decision-body');
  const aiDecisionCount = document.getElementById('ai-decision-count');
  const greenRange = document.getElementById('sim-green-sec');
  const greenLabel = document.getElementById('sim-green-val');
  const statusBadge = document.getElementById('sim-status-badge');
  const clockEl = document.getElementById('sim-clock');
  const runsBody = document.getElementById('recent-runs-body');

  // Chart.js Live Queue History Line Chart
  let queueChart = null;
  const queueCanvas = document.getElementById('simQueueChart');
  if (queueCanvas && typeof window.Chart !== 'undefined') {
    window.SignalCharts.applyGlobalDefaults();
    const { palette } = window.SignalCharts;
    queueChart = new window.Chart(queueCanvas, {
      type: 'line',
      data: {
        labels: [],
        datasets: [
          { label: 'North', data: [], borderColor: palette.cyan, tension: 0.25, borderWidth: 2, pointRadius: 0 },
          { label: 'South', data: [], borderColor: palette.blue, tension: 0.25, borderWidth: 2, pointRadius: 0 },
          { label: 'East', data: [], borderColor: palette.green, tension: 0.25, borderWidth: 2, pointRadius: 0 },
          { label: 'West', data: [], borderColor: palette.amber, tension: 0.25, borderWidth: 2, pointRadius: 0 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        plugins: {
          legend: {
            position: 'bottom',
            labels: { color: '#94a3b8', boxWidth: 12, font: { size: 11 } },
          },
        },
        scales: {
          x: {
            grid: { color: 'rgba(148,163,184,0.08)' },
            ticks: { color: '#94a3b8', maxTicksLimit: 8, font: { size: 10, family: 'JetBrains Mono, monospace' } },
          },
          y: {
            beginAtZero: true,
            grid: { color: 'rgba(148,163,184,0.12)' },
            ticks: { color: '#94a3b8', precision: 0, font: { size: 10, family: 'JetBrains Mono, monospace' } },
          },
        },
      },
    });
  }

  function formatClock(sec) {
    const mins = Math.floor(sec / 60);
    const rem = sec % 60;
    const mm = String(mins).padStart(2, '0');
    const ss = rem.toFixed(1).padStart(4, '0');
    return `${mm}:${ss}`;
  }

  function mapVehicles(list = []) {
    const m = new Map();
    list.forEach((v) => m.set(v.id, { x: v.x, y: v.y }));
    return m;
  }

  function updateUI(state) {
    const m = state.metrics || {};
    const signals = state.signals || {};
    const activeByDir = m.active_by_dir || {};
    const queues = m.queues || {};
    const activeByType = m.active_by_type || {};

    clockEl.textContent = formatClock(state.sim_time_sec || 0);

    // Status pill & buttons
    if (state.running) {
      statusBadge.className = 'badge badge-green';
      statusBadge.innerHTML = '<span class="status-dot pulse"></span>Running';
      btnStart.disabled = true;
      btnStart.textContent = 'Running';
      btnPause.disabled = false;
    } else if (state.step_count > 0) {
      statusBadge.className = 'badge badge-amber';
      statusBadge.innerHTML = '<span class="status-dot"></span>Paused';
      btnStart.disabled = false;
      btnStart.textContent = 'Resume';
      btnPause.disabled = true;
    } else {
      statusBadge.className = 'badge badge-neutral';
      statusBadge.innerHTML = '<span class="status-dot"></span>Ready';
      btnStart.disabled = false;
      btnStart.textContent = 'Start';
      btnPause.disabled = true;
    }

    // Phase banner
    document.getElementById('sim-phase-name').textContent = state.phase?.name || 'NS_GREEN';
    document.getElementById('sim-phase-remaining').textContent = `${(state.phase?.remaining_sec ?? 0).toFixed(1)}s`;
    document.getElementById('sim-phase-switches').textContent = String(state.phase?.switches ?? 0);

    // KPI summary cards
    document.getElementById('kpi-total-active').textContent = String(m.total_active ?? 0);
    document.getElementById('kpi-total-queue').textContent = String(m.total_queue ?? 0);
    document.getElementById('kpi-total-cleared').textContent = String(m.total_cleared ?? 0);
    document.getElementById('kpi-avg-wait').textContent = `${(m.avg_wait_time_sec ?? 0).toFixed(2)}s`;
    document.getElementById('kpi-total-spawned').textContent = `Spawned: ${m.total_spawned ?? 0}`;

    // Per-direction cards
    ['north', 'south', 'east', 'west'].forEach((dir) => {
      const card = document.getElementById(`dir-card-${dir}`);
      const sig = signals[dir] || 'red';
      if (card) {
        card.className = `dir-card sig-${sig}`;
      }
      const badge = document.getElementById(`dir-sig-${dir}`);
      if (badge) {
        const tone = sig === 'green' ? 'green' : sig === 'yellow' ? 'amber' : 'red';
        badge.className = `badge badge-${tone}`;
        badge.textContent = sig.toUpperCase();
      }
      const qVal = queues[dir] ?? 0;
      const aVal = activeByDir[dir] ?? 0;
      document.getElementById(`dir-q-${dir}`).textContent = String(qVal);
      document.getElementById(`dir-active-${dir}`).textContent = `${aVal} active`;
      const fill = document.getElementById(`dir-bar-${dir}`);
      if (fill) {
        const pct = Math.min(100, qVal * 10);
        fill.style.width = `${pct}%`;
        fill.classList.toggle('is-heavy', qVal >= 6);
      }
    });

    // Vehicle type counts
    ['car', 'bus', 'truck', 'motorcycle'].forEach((vt) => {
      const el = document.getElementById(`vtype-${vt}`);
      if (el) el.textContent = String(activeByType[vt] ?? 0);
    });

    // Controller badge & Live AI Decision Inspector
    const isAI = state.controller === 'q_learning';
    if (controllerBadge) {
      controllerBadge.className = isAI ? 'badge badge-green' : 'badge badge-amber';
      controllerBadge.innerHTML = `<span class="status-dot${isAI ? ' pulse' : ''}"></span>${escapeHtml(state.controller_label || 'Fixed-Time')}`;
    }
    if (aiDecisionCard) {
      aiDecisionCard.classList.toggle('hidden', !isAI);
      if (isAI && aiDecisionCount) {
        aiDecisionCount.textContent = `${state.ai_decision_count ?? 0} calls`;
      }
      if (isAI && aiDecisionBody && state.ai_decision) {
        const d = state.ai_decision;
        aiDecisionBody.innerHTML = `
          <div class="kv-row"><span class="kv-key">Observed State</span><span class="kv-val text-cyan">${escapeHtml(d.state_label)}</span></div>
          <div class="kv-row"><span class="kv-key">Selected Action</span><span class="kv-val text-green">${escapeHtml(d.action_label)}</span></div>
          <div class="kv-row"><span class="kv-key">Decision</span><span class="kv-val">${d.switched ? 'SWITCH (yellow + all-red)' : 'HOLD current green'}</span></div>
          <div class="kv-row"><span class="kv-key">Sim Time</span><span class="kv-val">${d.sim_time_sec}s</span></div>
        `;
      }
    }

    // Update live queue history Chart.js
    if (queueChart && Array.isArray(state.history)) {
      queueChart.data.labels = state.history.map((p) => `${p.t}s`);
      queueChart.data.datasets[0].data = state.history.map((p) => p.queues?.north ?? 0);
      queueChart.data.datasets[1].data = state.history.map((p) => p.queues?.south ?? 0);
      queueChart.data.datasets[2].data = state.history.map((p) => p.queues?.east ?? 0);
      queueChart.data.datasets[3].data = state.history.map((p) => p.queues?.west ?? 0);
      queueChart.update('none');
    }
  }

  function applyState(newState) {
    prevVehicleMap = mapVehicles(currentState.vehicles);
    currentState = newState;
    lastTickAt = performance.now();
    updateUI(currentState);
  }

  async function requestStep() {
    if (!currentState.running || isStepping) return;
    isStepping = true;
    try {
      // Scale substeps cleanly by selected speed multiplier (dt = 0.1s per substep)
      const substeps = Math.max(1, Math.min(8, Math.round(2 * speedMultiplier)));
      const res = await api.post('/api/simulation/step', { steps: substeps });
      applyState(res.data);
    } catch (err) {
      showToast(err.message, 'error');
      currentState.running = false;
      updateUI(currentState);
    } finally {
      isStepping = false;
    }
  }

  // Smooth 60 FPS visual interpolation loop
  function renderLoop(now) {
    const stepWindow = Math.max(100, tickIntervalMs / (speedMultiplier >= 1 ? 1 : speedMultiplier));
    const alpha = currentState.running ? Math.min(1, (now - lastTickAt) / stepWindow) : 1;
    renderer.render(canvas, currentState, prevVehicleMap, alpha);
    window.requestAnimationFrame(renderLoop);
  }

  // Backend physics poll loop (decoupled from rendering FPS)
  let stepTimer = null;
  function restartStepTimer() {
    if (stepTimer) window.clearInterval(stepTimer);
    const interval = speedMultiplier < 1 ? 400 : 200;
    stepTimer = window.setInterval(requestStep, interval);
  }

  // Event handlers
  btnStart.addEventListener('click', async () => {
    try {
      const res = await api.post('/api/simulation/start', {
        density: densitySelect.value,
        green_sec: Number(greenRange.value),
        speed_multiplier: speedMultiplier,
      });
      applyState(res.data);
      showToast(res.message, 'success');
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  btnPause.addEventListener('click', async () => {
    try {
      const res = await api.post('/api/simulation/pause');
      applyState(res.data);
      showToast(res.message, 'info');
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  btnReset.addEventListener('click', async () => {
    try {
      const res = await api.post('/api/simulation/reset', {
        density: densitySelect.value,
        green_sec: Number(greenRange.value),
        speed_multiplier: speedMultiplier,
      });
      prevVehicleMap = new Map();
      currentState = res.data;
      lastTickAt = performance.now();
      updateUI(currentState);
      showToast(res.message, 'info');
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  btnSave.addEventListener('click', async () => {
    btnSave.disabled = true;
    try {
      const res = await api.post('/api/simulation/save', {});
      showToast(res.message, 'success');
      if (runsBody && Array.isArray(res.data?.recent_runs)) {
        runsBody.innerHTML = res.data.recent_runs
          .map(
            (r) => `
              <tr>
                <td class="fw-600">${escapeHtml(r.name)}</td>
                <td class="mono text-xs text-cyan">${escapeHtml(r.intersection_code)}</td>
                <td><span class="badge badge-neutral">${escapeHtml(r.scenario_name)}</span></td>
                <td class="mono">${r.vehicles_cleared} / ${r.total_vehicles}</td>
                <td class="mono text-amber">${Number(r.avg_wait_time_sec).toFixed(2)}s</td>
                <td class="mono">${r.phase_switches}</td>
              </tr>
            `
          )
          .join('');
      }
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btnSave.disabled = false;
    }
  });

  controllerSelect?.addEventListener('change', async () => {
    const mode = controllerSelect.value;
    try {
      const res = await api.post('/api/simulation/controller', { mode });
      applyState(res.data);
      showToast(res.message, 'success');
    } catch (err) {
      controllerSelect.value = currentState.controller || 'fixed_time';
      showToast(err.message, 'error');
    }
  });

  densitySelect.addEventListener('change', async () => {
    try {
      const res = await api.post('/api/simulation/config', { density: densitySelect.value });
      currentState.config = res.data.config;
      showToast(`Traffic density set to ${res.data.config.density_label}.`, 'info');
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  greenRange.addEventListener('input', () => {
    greenLabel.textContent = `${greenRange.value}s`;
  });

  greenRange.addEventListener('change', async () => {
    try {
      const res = await api.post('/api/simulation/config', { green_sec: Number(greenRange.value) });
      currentState.config = res.data.config;
      showToast(`Fixed green duration set to ${greenRange.value}s.`, 'info');
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  document.querySelectorAll('.speed-btn').forEach((btn) => {
    btn.addEventListener('click', async () => {
      document.querySelectorAll('.speed-btn').forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      speedMultiplier = Number(btn.dataset.speed || 1);
      restartStepTimer();
      try {
        await api.post('/api/simulation/config', { speed_multiplier: speedMultiplier });
      } catch {
        // non-blocking
      }
    });
  });

  // Initial sync & kick off loops
  updateUI(currentState);
  restartStepTimer();
  window.requestAnimationFrame(renderLoop);
});
