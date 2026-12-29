/* ==========================================================================
   Settings Page — Live Mathematical Preview & SQLite Persistence
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  const form = document.getElementById('settings-form');
  if (!form) return;

  const api = window.SignalAPI;
  const { showToast } = window.SignalUI;
  const dirtyStatus = document.getElementById('settings-dirty-status');
  const saveBtn = document.getElementById('btn-save-settings');
  const resetBtn = document.getElementById('btn-reset-settings');

  const initialValues = {};
  form.querySelectorAll('input[name]').forEach((input) => {
    initialValues[input.name] = input.value;
  });

  function num(name, fallback = 0) {
    const el = form.querySelector(`[name="${name}"]`);
    const v = el ? parseFloat(el.value) : NaN;
    return Number.isFinite(v) ? v : fallback;
  }

  function updateDerivedPreview() {
    const stepSec = num('sim_step_duration_sec', 5);
    const epSteps = num('sim_episode_steps', 120);
    const episodes = num('rl_default_episodes', 200);
    const binSize = Math.max(1, num('sim_queue_bin_size', 5));
    const maxQueue = num('sim_max_queue_per_approach', 40);
    const eps0 = num('rl_epsilon_start', 1.0);
    const epsMin = num('rl_epsilon_end', 0.05);
    const decay = num('rl_epsilon_decay', 0.995);

    const epDurationSec = epSteps * stepSec;
    const totalHours = (epDurationSec * episodes) / 3600;
    const buckets = Math.ceil(maxQueue / binSize) + 1;
    const eps100 = Math.max(epsMin, eps0 * Math.pow(decay, 100));
    const epsFinal = Math.max(epsMin, eps0 * Math.pow(decay, episodes));

    document.getElementById('preview-ep-duration').textContent = `${epDurationSec} s (${(epDurationSec / 60).toFixed(1)} min)`;
    document.getElementById('preview-total-hours').textContent = `${totalHours.toFixed(2)} hrs`;
    document.getElementById('preview-queue-bins').textContent = `${buckets} levels (0..${buckets - 1})`;
    document.getElementById('preview-eps-100').textContent = eps100.toFixed(4);
    document.getElementById('preview-eps-final').textContent = epsFinal.toFixed(4);
  }

  function clearErrors() {
    form.querySelectorAll('.form-error').forEach((e) => (e.textContent = ''));
    form.querySelectorAll('.form-control').forEach((e) => e.classList.remove('is-invalid'));
  }

  function applyErrors(errors = {}) {
    clearErrors();
    Object.entries(errors).forEach(([key, msg]) => {
      const errEl = form.querySelector(`[data-error-for="${key}"]`);
      const inputEl = form.querySelector(`[name="${key}"]`);
      if (errEl) errEl.textContent = msg;
      if (inputEl) inputEl.classList.add('is-invalid');
    });
  }

  function markDirty() {
    const changed = Array.from(form.querySelectorAll('input[name]')).some(
      (inp) => inp.value !== initialValues[inp.name]
    );
    dirtyStatus.textContent = changed
      ? 'You have unsaved configuration changes.'
      : 'All configuration values are synced with SQLite.';
    dirtyStatus.className = changed ? 'text-sm text-amber' : 'text-sm text-secondary';
  }

  form.addEventListener('input', () => {
    updateDerivedPreview();
    markDirty();
  });

  resetBtn?.addEventListener('click', () => {
    Object.entries(initialValues).forEach(([name, val]) => {
      const inp = form.querySelector(`[name="${name}"]`);
      if (inp) inp.value = val;
    });
    clearErrors();
    updateDerivedPreview();
    markDirty();
    showToast('Reverted unsaved changes.', 'info');
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearErrors();

    const payload = {};
    form.querySelectorAll('input[name]').forEach((input) => {
      payload[input.name] = input.value;
    });

    saveBtn.disabled = true;
    try {
      const res = await api.put('/api/settings', payload);
      (res.data || []).forEach((s) => {
        const inp = form.querySelector(`[name="${s.key}"]`);
        if (inp) {
          inp.value = s.value;
          initialValues[s.key] = s.value;
        }
      });
      updateDerivedPreview();
      markDirty();
      showToast(res.message || 'Settings saved to SQLite.', 'success');
    } catch (err) {
      applyErrors(err.errors);
      showToast(err.message, 'error');
    } finally {
      saveBtn.disabled = false;
    }
  });

  updateDerivedPreview();
});
