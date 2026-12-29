/* ==========================================================================
   Intersections Page — Full SQLite-Backed CRUD Interactions
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  const seedNode = document.getElementById('intersections-seed-data');
  let intersections = seedNode ? JSON.parse(seedNode.textContent || '[]') : [];

  const { escapeHtml, openModal, closeModal, showToast } = window.SignalUI;
  const api = window.SignalAPI;

  function buildFormHtml(item = {}) {
    const isEdit = Boolean(item.id);
    const val = (key, fallback) => escapeHtml(item[key] ?? fallback);

    return `
      <form id="intersection-form" class="form-grid" novalidate>
        <div class="form-group">
          <label class="form-label" for="int-code">Intersection Code</label>
          <input class="form-control mono" id="int-code" name="code" value="${val('code', '')}" placeholder="INT-NORTH-02" required>
          <span class="form-error" data-error-for="code"></span>
        </div>

        <div class="form-group">
          <label class="form-label" for="int-type">Geometry Type</label>
          <select class="form-control" id="int-type" name="intersection_type">
            <option value="four_way" ${item.intersection_type !== 't_junction' ? 'selected' : ''}>4-Way Intersection</option>
            <option value="t_junction" ${item.intersection_type === 't_junction' ? 'selected' : ''}>T-Junction</option>
          </select>
          <span class="form-error" data-error-for="intersection_type"></span>
        </div>

        <div class="form-group full-width">
          <label class="form-label" for="int-name">Intersection Name</label>
          <input class="form-control" id="int-name" name="name" value="${val('name', '')}" placeholder="Oak Street & River Road" required>
          <span class="form-error" data-error-for="name"></span>
        </div>

        <div class="form-group full-width">
          <label class="form-label" for="int-desc">Description</label>
          <textarea class="form-control" id="int-desc" name="description" placeholder="Optional engineering notes...">${val('description', '')}</textarea>
        </div>

        <div class="form-group">
          <label class="form-label" for="int-ln">North Lanes</label>
          <input class="form-control mono" type="number" id="int-ln" name="lanes_north" min="1" max="6" value="${val('lanes_north', 2)}">
          <span class="form-error" data-error-for="lanes_north"></span>
        </div>
        <div class="form-group">
          <label class="form-label" for="int-ls">South Lanes</label>
          <input class="form-control mono" type="number" id="int-ls" name="lanes_south" min="1" max="6" value="${val('lanes_south', 2)}">
          <span class="form-error" data-error-for="lanes_south"></span>
        </div>
        <div class="form-group">
          <label class="form-label" for="int-le">East Lanes</label>
          <input class="form-control mono" type="number" id="int-le" name="lanes_east" min="1" max="6" value="${val('lanes_east', 2)}">
          <span class="form-error" data-error-for="lanes_east"></span>
        </div>
        <div class="form-group">
          <label class="form-label" for="int-lw">West Lanes</label>
          <input class="form-control mono" type="number" id="int-lw" name="lanes_west" min="1" max="6" value="${val('lanes_west', 2)}">
          <span class="form-error" data-error-for="lanes_west"></span>
        </div>

        <div class="form-group">
          <label class="form-label" for="int-length">Approach Length (m)</label>
          <input class="form-control mono" type="number" id="int-length" name="approach_length_m" min="50" max="1000" value="${val('approach_length_m', 250)}">
          <span class="form-error" data-error-for="approach_length_m"></span>
        </div>
        <div class="form-group">
          <label class="form-label" for="int-sat">Saturation Flow (veh/min)</label>
          <input class="form-control mono" type="number" id="int-sat" name="saturation_flow_veh_per_min" min="4" max="60" value="${val('saturation_flow_veh_per_min', 18)}">
          <span class="form-error" data-error-for="saturation_flow_veh_per_min"></span>
        </div>

        <div class="form-group">
          <label class="form-label" for="int-min-g">Min Green (sec)</label>
          <input class="form-control mono" type="number" id="int-min-g" name="min_green_sec" min="5" max="60" value="${val('min_green_sec', 10)}">
          <span class="form-error" data-error-for="min_green_sec"></span>
        </div>
        <div class="form-group">
          <label class="form-label" for="int-max-g">Max Green (sec)</label>
          <input class="form-control mono" type="number" id="int-max-g" name="max_green_sec" min="15" max="180" value="${val('max_green_sec', 60)}">
          <span class="form-error" data-error-for="max_green_sec"></span>
        </div>
        <div class="form-group">
          <label class="form-label" for="int-yellow">Yellow Clearance (sec)</label>
          <input class="form-control mono" type="number" id="int-yellow" name="yellow_sec" min="2" max="10" value="${val('yellow_sec', 3)}">
          <span class="form-error" data-error-for="yellow_sec"></span>
        </div>
        <div class="form-group">
          <label class="form-label" for="int-allred">All-Red Clearance (sec)</label>
          <input class="form-control mono" type="number" id="int-allred" name="all_red_sec" min="0" max="10" value="${val('all_red_sec', 2)}">
          <span class="form-error" data-error-for="all_red_sec"></span>
        </div>

        <div class="form-group full-width">
          <label class="checkbox-row">
            <input type="checkbox" name="is_active" ${item.is_active ? 'checked' : ''}>
            <span>Set as active intersection profile for simulation</span>
          </label>
        </div>
        <input type="hidden" name="id" value="${isEdit ? item.id : ''}">
      </form>
    `;
  }

  function showFormErrors(form, errors = {}) {
    form.querySelectorAll('.form-error').forEach((el) => (el.textContent = ''));
    form.querySelectorAll('.form-control').forEach((el) => el.classList.remove('is-invalid'));

    Object.entries(errors).forEach(([field, msg]) => {
      const errEl = form.querySelector(`[data-error-for="${field}"]`);
      const inputEl = form.querySelector(`[name="${field}"]`);
      if (errEl) errEl.textContent = msg;
      if (inputEl) inputEl.classList.add('is-invalid');
    });
  }

  function openIntersectionModal(item = {}) {
    const isEdit = Boolean(item.id);
    openModal({
      title: isEdit ? `Edit ${item.code}` : 'Add Intersection Profile',
      bodyHtml: buildFormHtml(item),
      footerHtml: `
        <button type="button" class="btn btn-ghost" data-modal-close>Cancel</button>
        <button type="button" class="btn btn-primary" id="btn-save-intersection">
          ${isEdit ? 'Save Changes' : 'Create Intersection'}
        </button>
      `,
    });

    const saveBtn = document.getElementById('btn-save-intersection');
    saveBtn.addEventListener('click', async () => {
      const form = document.getElementById('intersection-form');
      const formData = new FormData(form);
      const payload = {
        code: formData.get('code'),
        name: formData.get('name'),
        intersection_type: formData.get('intersection_type'),
        description: formData.get('description'),
        lanes_north: Number(formData.get('lanes_north')),
        lanes_south: Number(formData.get('lanes_south')),
        lanes_east: Number(formData.get('lanes_east')),
        lanes_west: Number(formData.get('lanes_west')),
        approach_length_m: Number(formData.get('approach_length_m')),
        saturation_flow_veh_per_min: Number(formData.get('saturation_flow_veh_per_min')),
        min_green_sec: Number(formData.get('min_green_sec')),
        max_green_sec: Number(formData.get('max_green_sec')),
        yellow_sec: Number(formData.get('yellow_sec')),
        all_red_sec: Number(formData.get('all_red_sec')),
        is_active: form.querySelector('[name="is_active"]').checked,
      };

      saveBtn.disabled = true;
      try {
        const res = isEdit
          ? await api.put(`/api/intersections/${item.id}`, payload)
          : await api.post('/api/intersections', payload);
        showToast(res.message || 'Intersection saved.', 'success');
        closeModal();
        window.setTimeout(() => window.location.reload(), 380);
      } catch (err) {
        showFormErrors(form, err.errors);
        showToast(err.message, 'error');
      } finally {
        saveBtn.disabled = false;
      }
    });
  }

  document.getElementById('btn-new-intersection')?.addEventListener('click', () => {
    openIntersectionModal({});
  });

  document.getElementById('intersections-grid')?.addEventListener('click', async (e) => {
    const btn = e.target.closest('button[data-action]');
    if (!btn) return;

    const action = btn.dataset.action;
    const id = Number(btn.dataset.id);
    const target = intersections.find((x) => x.id === id);

    if (action === 'edit' && target) {
      openIntersectionModal(target);
      return;
    }

    if (action === 'activate') {
      btn.disabled = true;
      try {
        const res = await api.post(`/api/intersections/${id}/activate`);
        showToast(res.message, 'success');
        window.setTimeout(() => window.location.reload(), 350);
      } catch (err) {
        showToast(err.message, 'error');
        btn.disabled = false;
      }
      return;
    }

    if (action === 'delete') {
      const code = btn.dataset.code || `#${id}`;
      openModal({
        title: `Delete ${code}?`,
        bodyHtml: `<p class="text-secondary text-sm">This permanently removes intersection profile <strong class="mono text-primary">${escapeHtml(code)}</strong> from SQLite. This action is logged in <span class="mono">system_logs</span>.</p>`,
        footerHtml: `
          <button type="button" class="btn btn-ghost" data-modal-close>Cancel</button>
          <button type="button" class="btn btn-danger" id="btn-confirm-delete">Delete Profile</button>
        `,
      });
      document.getElementById('btn-confirm-delete').addEventListener('click', async () => {
        try {
          const res = await api.del(`/api/intersections/${id}`);
          showToast(res.message, 'success');
          closeModal();
          window.setTimeout(() => window.location.reload(), 350);
        } catch (err) {
          showToast(err.message, 'error');
          closeModal();
        }
      });
    }
  });
});
