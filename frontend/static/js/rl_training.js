/* ==========================================================================
   Phase 4: Q-Learning Training Console Interactions & Charts
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  const seedNode = document.getElementById('rl-initial-status');
  if (!seedNode) return;

  const api = window.SignalAPI;
  const { showToast, escapeHtml } = window.SignalUI;
  const { palette, applyGlobalDefaults } = window.SignalCharts;
  applyGlobalDefaults();

  const initialStatus = JSON.parse(seedNode.textContent || '{}');

  const form = document.getElementById('rl-train-form');
  const btnTrain = document.getElementById('btn-rl-train');
  const btnStop = document.getElementById('btn-rl-stop');
  const btnEval = document.getElementById('btn-rl-evaluate');
  const btnReset = document.getElementById('btn-rl-reset');
  const progressBar = document.getElementById('rl-progress-bar');
  const progressText = document.getElementById('rl-progress-text');
  const liveRewardEl = document.getElementById('rl-live-reward');
  const liveCumEl = document.getElementById('rl-live-cum-reward');
  const liveEpsEl = document.getElementById('rl-live-epsilon');
  const progressBanner = document.getElementById('rl-progress-banner');
  let stopRequested = false;
  let isTraining = false;
  const modelBadge = document.getElementById('rl-model-badge');
  const qTableBody = document.getElementById('qtable-body');
  const sessionsBody = document.getElementById('sessions-body');
  const artifactLabel = document.getElementById('qtable-artifact-label');

  // Charts
  let rewardChart = null;
  let epsChart = null;

  const rewardCanvas = document.getElementById('rlRewardChart');
  if (rewardCanvas && typeof window.Chart !== 'undefined') {
    rewardChart = new window.Chart(rewardCanvas, {
      type: 'line',
      data: {
        labels: [],
        datasets: [
          {
            label: 'Episode Reward',
            data: [],
            borderColor: palette.cyan,
            backgroundColor: 'rgba(34,211,238,0.1)',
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
        plugins: { legend: { labels: { color: '#94a3b8' } } },
        scales: {
          x: { grid: { color: 'rgba(148,163,184,0.08)' }, ticks: { color: '#94a3b8', maxTicksLimit: 10 } },
          y: { grid: { color: 'rgba(148,163,184,0.12)' }, ticks: { color: '#94a3b8' } },
        },
      },
    });
  }

  const epsCanvas = document.getElementById('rlEpsilonChart');
  if (epsCanvas && typeof window.Chart !== 'undefined') {
    epsChart = new window.Chart(epsCanvas, {
      type: 'line',
      data: {
        labels: [],
        datasets: [
          {
            label: 'Avg Wait (s)',
            data: [],
            borderColor: palette.amber,
            yAxisID: 'yWait',
            tension: 0.25,
            borderWidth: 2,
            pointRadius: 0,
          },
          {
            label: 'Epsilon (ε)',
            data: [],
            borderColor: palette.green,
            yAxisID: 'yEps',
            tension: 0.2,
            borderWidth: 2,
            borderDash: [5, 4],
            pointRadius: 0,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: '#94a3b8' } } },
        scales: {
          x: { grid: { color: 'rgba(148,163,184,0.08)' }, ticks: { color: '#94a3b8', maxTicksLimit: 10 } },
          yWait: {
            position: 'left',
            beginAtZero: true,
            grid: { color: 'rgba(148,163,184,0.12)' },
            ticks: { color: palette.amber },
          },
          yEps: {
            position: 'right',
            min: 0,
            max: 1.05,
            grid: { drawOnChartArea: false },
            ticks: { color: palette.green },
          },
        },
      },
    });
  }

  function updateCharts(episodes = []) {
    const labels = episodes.map((e) => `E${e.episode_number}`);
    if (rewardChart) {
      rewardChart.data.labels = labels;
      rewardChart.data.datasets[0].data = episodes.map((e) => e.total_reward);
      rewardChart.update();
    }
    if (epsChart) {
      epsChart.data.labels = labels;
      epsChart.data.datasets[0].data = episodes.map((e) => e.avg_wait_time_sec);
      epsChart.data.datasets[1].data = episodes.map((e) => e.epsilon);
      epsChart.update();
    }
  }

  function renderQTable(qSummary) {
    if (!qTableBody) return;
    const rows = qSummary?.rows || [];
    if (rows.length === 0) {
      qTableBody.innerHTML =
        '<tr><td colspan="9" class="text-muted" style="text-align:center;padding:1.5rem;">Train the agent to populate and inspect real Q-values.</td></tr>';
      return;
    }

    qTableBody.innerHTML = rows
      .map((r) => {
        const vals = r.q_values
          .map((v, idx) => {
            const isBest = idx === r.best_action_index;
            return `<td class="mono text-xs ${isBest ? 'text-green fw-700' : 'text-secondary'}">${Number(v).toFixed(2)}</td>`;
          })
          .join('');
        return `
          <tr>
            <td class="mono text-xs text-cyan">${escapeHtml(r.state_label)}</td>
            <td class="mono text-xs">${r.visits}</td>
            ${vals}
            <td><span class="badge badge-green mono">${escapeHtml(r.best_action_label)}</span></td>
          </tr>
        `;
      })
      .join('');
  }

  function renderSessions(sessions = []) {
    if (!sessionsBody) return;
    if (sessions.length === 0) {
      sessionsBody.innerHTML =
        '<tr><td colspan="6" class="text-muted" style="text-align:center;padding:1.4rem;">No training sessions executed yet.</td></tr>';
      return;
    }
    sessionsBody.innerHTML = sessions
      .map((s) => {
        const badge = s.is_active_model
          ? '<span class="badge badge-green"><span class="status-dot"></span>Active Model</span>'
          : `<span class="badge badge-blue"><span class="status-dot"></span>${escapeHtml(s.status)}</span>`;
        return `
          <tr>
            <td class="fw-600">${escapeHtml(s.name)}</td>
            <td><span class="badge badge-neutral">${escapeHtml(s.scenario_name)}</span></td>
            <td class="mono">${s.episodes_completed} / ${s.total_episodes}</td>
            <td class="mono text-xs">${s.alpha} / ${s.gamma}</td>
            <td class="mono text-xs">${s.random_seed}</td>
            <td>${badge}</td>
          </tr>
        `;
      })
      .join('');
  }

  function renderUpdateTrace(firstTrace, lastTrace) {
    const card = document.getElementById('update-trace-card');
    const grid = document.getElementById('update-trace-grid');
    if (!card || !grid || (!firstTrace && !lastTrace)) return;
    card.classList.remove('hidden');

    const renderBox = (title, tr) => {
      if (!tr) return '';
      return `
        <div class="formula-card">
          <div class="fw-600 text-primary">${escapeHtml(title)}</div>
          <div class="kv-list">
            <div class="kv-row"><span class="kv-key">State</span><span class="kv-val text-cyan">${escapeHtml(tr.state_label)}</span></div>
            <div class="kv-row"><span class="kv-key">Action</span><span class="kv-val">${escapeHtml(tr.action_label)}</span></div>
            <div class="kv-row"><span class="kv-key">Reward (r)</span><span class="kv-val">${tr.reward}</span></div>
            <div class="kv-row"><span class="kv-key">Q before &rarr; after</span><span class="kv-val text-green">${tr.q_before} &rarr; ${tr.q_after}</span></div>
            <div class="kv-row"><span class="kv-key">TD Error</span><span class="kv-val text-amber">${tr.td_error}</span></div>
          </div>
        </div>
      `;
    };
    grid.innerHTML = renderBox('First Bellman Update (Episode 1)', firstTrace) + renderBox('Final Bellman Update (End of Training)', lastTrace);
  }

  function updateKPIs(qSummary) {
    const vals = document.querySelectorAll('.stat-card .stat-value');
    if (vals.length >= 4 && qSummary) {
      vals[0].textContent = String(qSummary.state_count ?? 0);
      vals[1].textContent = String(qSummary.total_updates ?? 0);
      vals[2].textContent = String(qSummary.non_zero_entries ?? 0);
      vals[3].textContent = Number(qSummary.epsilon ?? 0).toFixed(4);
    }
  }

  function setModelReadyUI(isReady, labelText = '') {
    btnEval.disabled = !isReady;
    btnReset.disabled = !isReady;
    modelBadge.className = isReady ? 'badge badge-green' : 'badge badge-neutral';
    modelBadge.innerHTML = `<span class="status-dot${isReady ? ' pulse' : ''}"></span>${isReady ? 'Model Ready' : 'Untrained'}`;
    if (artifactLabel) {
      artifactLabel.textContent = labelText || (isReady ? 'Active Q-table' : 'No active artifact');
    }
  }

  // Hydrate initial saved state
  if (initialStatus.episodes?.length) {
    updateCharts(initialStatus.episodes);
    const totalEp = initialStatus.episodes.length;
    const cumSum = initialStatus.episodes.reduce((acc, item) => acc + Number(item.total_reward || 0), 0);
    const lastEp = initialStatus.episodes[totalEp - 1];
    if (progressBar) progressBar.style.width = '100%';
    if (progressText) progressText.textContent = `Episode ${totalEp} / ${totalEp} (100%)`;
    if (liveRewardEl) liveRewardEl.textContent = Number(lastEp.total_reward).toFixed(1);
    if (liveCumEl) liveCumEl.textContent = cumSum.toFixed(1);
    if (liveEpsEl) liveEpsEl.textContent = Number(lastEp.epsilon).toFixed(4);
  }
  if (initialStatus.q_summary) renderQTable(initialStatus.q_summary);

  // Stop handler
  btnStop?.addEventListener('click', () => {
    stopRequested = true;
    btnStop.disabled = true;
    btnStop.textContent = 'Stopping...';
  });

  // Progressive Start Training handler (real episode-by-episode updates + Stop)
  form?.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (isTraining) return;
    isTraining = true;
    stopRequested = false;
    btnTrain.disabled = true;
    btnTrain.textContent = 'Training...';
    btnStop.disabled = false;
    btnStop.textContent = 'Stop Training';
    btnEval.disabled = true;
    btnReset.disabled = true;

    const payload = {
      scenario: document.getElementById('rl-scenario').value,
      episodes: Number(document.getElementById('rl-episodes').value),
      alpha: Number(document.getElementById('rl-alpha').value),
      gamma: Number(document.getElementById('rl-gamma').value),
      epsilon_start: Number(document.getElementById('rl-eps-start').value),
      epsilon_end: Number(document.getElementById('rl-eps-end').value),
      epsilon_decay: Number(document.getElementById('rl-eps-decay').value),
      seed: Number(document.getElementById('rl-seed').value),
    };

    const collectedEpisodes = [];
    progressBanner.classList.remove('hidden', 'callout-green');
    progressBanner.innerHTML = '<div><strong>Starting progressive Q-Learning session...</strong></div>';
    if (progressBar) progressBar.style.width = '0%';

    try {
      await api.post('/api/rl/train/start', payload);
      let finalPayload = null;

      while (!stopRequested) {
        const stepRes = await api.post('/api/rl/train/step', { batch_size: 6 });
        const d = stepRes.data;
        (d.new_episodes || []).forEach((ep) => collectedEpisodes.push(ep));

        if (progressBar) progressBar.style.width = `${d.progress_pct}%`;
        if (progressText) progressText.textContent = `Episode ${d.completed} / ${d.total_episodes} (${d.progress_pct}%)`;
        if (liveRewardEl) liveRewardEl.textContent = Number(d.current_reward).toFixed(1);
        if (liveCumEl) liveCumEl.textContent = Number(d.cumulative_reward).toFixed(1);
        if (liveEpsEl) liveEpsEl.textContent = Number(d.epsilon).toFixed(4);
        updateKPIs({ state_count: d.q_states, total_updates: d.total_updates, non_zero_entries: d.q_states, epsilon: d.epsilon });
        updateCharts(collectedEpisodes);

        if (d.done) {
          finalPayload = d;
          break;
        }
      }

      if (stopRequested && !finalPayload) {
        const stopRes = await api.post('/api/rl/train/stop', {});
        finalPayload = stopRes.data;
        showToast(stopRes.message, 'info');
      } else {
        showToast(`Training complete: ${collectedEpisodes.length} episodes executed.`, 'success');
      }

      if (finalPayload?.q_summary) {
        updateKPIs(finalPayload.q_summary);
        renderQTable(finalPayload.q_summary);
      }
      if (finalPayload?.sessions) renderSessions(finalPayload.sessions);
      if (finalPayload?.first_update_trace || finalPayload?.last_update_trace) {
        renderUpdateTrace(finalPayload.first_update_trace, finalPayload.last_update_trace);
      }
      if (finalPayload?.artifact) {
        setModelReadyUI(true, finalPayload.artifact.label);
      }
      progressBanner.classList.add('callout-green');
      progressBanner.innerHTML = `<div><strong>${stopRequested ? 'Training Stopped & Saved' : 'Training Complete'}:</strong> ${collectedEpisodes.length} episode(s) persisted to SQLite &amp; <span class="mono">.npz</span>.</div>`;
    } catch (err) {
      progressBanner.innerHTML = `<div><strong>Error:</strong> ${escapeHtml(err.message)}</div>`;
      showToast(err.message, 'error');
    } finally {
      isTraining = false;
      stopRequested = false;
      btnTrain.disabled = false;
      btnTrain.textContent = 'Start Training';
      btnStop.disabled = true;
      btnStop.textContent = 'Stop Training';
    }
  });

  // Evaluate vs Fixed-Time
  btnEval?.addEventListener('click', async () => {
    btnEval.disabled = true;
    btnEval.textContent = 'Evaluating...';
    try {
      const res = await api.post('/api/rl/evaluate', {
        scenario: document.getElementById('rl-scenario').value,
        episodes: 8,
        base_seed: 9000,
      });
      const d = res.data;
      const card = document.getElementById('eval-results-card');
      const grid = document.getElementById('eval-summary-grid');
      const body = document.getElementById('eval-table-body');
      card.classList.remove('hidden');

      const wPct = d.comparison.wait_time_reduction_pct;
      const qPct = d.comparison.queue_reduction_pct;
      grid.innerHTML = `
        <div class="approach-chip" style="padding:0.75rem;">
          <div class="dir">Wait Time Change</div>
          <div class="val ${wPct >= 0 ? 'text-green' : 'text-amber'}">${wPct >= 0 ? '-' : '+'}${Math.abs(wPct)}%</div>
          <div class="text-xs text-muted">${wPct >= 0 ? 'Lower wait vs Fixed-Time' : 'Higher wait (try more episodes)'}</div>
        </div>
        <div class="approach-chip" style="padding:0.75rem;">
          <div class="dir">Queue Length Change</div>
          <div class="val ${qPct >= 0 ? 'text-green' : 'text-amber'}">${qPct >= 0 ? '-' : '+'}${Math.abs(qPct)}%</div>
          <div class="text-xs text-muted">Over ${d.episodes} unseen seeds</div>
        </div>
        <div class="approach-chip" style="padding:0.75rem;">
          <div class="dir">Reward Delta</div>
          <div class="val ${d.comparison.reward_delta >= 0 ? 'text-cyan' : 'text-amber'}">${d.comparison.reward_delta >= 0 ? '+' : ''}${d.comparison.reward_delta}</div>
          <div class="text-xs text-muted">RL minus Fixed-Time</div>
        </div>
      `;

      body.innerHTML = `
        <tr>
          <td class="fw-600 text-green">Q-Learning (Trained, &epsilon;=0)</td>
          <td class="mono">${d.q_learning.avg_reward}</td>
          <td class="mono">${d.q_learning.avg_wait_time_sec}s</td>
          <td class="mono">${d.q_learning.avg_queue_length}</td>
          <td class="mono">${d.q_learning.avg_cleared}</td>
          <td class="mono">${d.q_learning.avg_switches}</td>
        </tr>
        <tr>
          <td class="fw-600 text-secondary">Fixed-Time (${d.fixed_green_sec}s green)</td>
          <td class="mono">${d.fixed_time.avg_reward}</td>
          <td class="mono">${d.fixed_time.avg_wait_time_sec}s</td>
          <td class="mono">${d.fixed_time.avg_queue_length}</td>
          <td class="mono">${d.fixed_time.avg_cleared}</td>
          <td class="mono">${d.fixed_time.avg_switches}</td>
        </tr>
      `;
      showToast(res.message, 'success');
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btnEval.disabled = false;
      btnEval.textContent = 'Test Policy vs Fixed-Time';
    }
  });

  // Reset & Retrain
  btnReset?.addEventListener('click', async () => {
    btnReset.disabled = true;
    try {
      const res = await api.post('/api/rl/reset', {});
      updateKPIs({ state_count: 0, total_updates: 0, non_zero_entries: 0, epsilon: 0 });
      updateCharts([]);
      renderQTable(null);
      renderSessions([]);
      document.getElementById('eval-results-card')?.classList.add('hidden');
      document.getElementById('update-trace-card')?.classList.add('hidden');
      setModelReadyUI(false, 'No active artifact');
      showToast(res.message, 'info');
    } catch (err) {
      showToast(err.message, 'error');
      btnReset.disabled = false;
    }
  });
});
