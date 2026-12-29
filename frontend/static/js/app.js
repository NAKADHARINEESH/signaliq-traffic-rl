/* ==========================================================================
   Global Application Shell Behavior — Sidebar, Health Badge, Modal & Toasts
   ========================================================================== */

window.SignalUI = (() => {
  function showToast(message, type = 'info', durationMs = 3600) {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.setAttribute('role', 'status');
    toast.textContent = message;
    container.appendChild(toast);

    window.setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateX(16px)';
      toast.style.transition = 'all 200ms ease';
      window.setTimeout(() => toast.remove(), 220);
    }, durationMs);
  }

  function escapeHtml(value) {
    return String(value ?? '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#039;');
  }

  function openModal({ title, bodyHtml, footerHtml = '' }) {
    const overlay = document.getElementById('app-modal');
    if (!overlay) return;
    document.getElementById('app-modal-title').textContent = title;
    document.getElementById('app-modal-body').innerHTML = bodyHtml;
    document.getElementById('app-modal-footer').innerHTML = footerHtml;
    overlay.classList.add('open');
    document.body.style.overflow = 'hidden';
  }

  function closeModal() {
    const overlay = document.getElementById('app-modal');
    if (!overlay) return;
    overlay.classList.remove('open');
    document.body.style.overflow = '';
  }

  function initSidebar() {
    const sidebar = document.getElementById('app-sidebar');
    const toggleBtn = document.getElementById('mobile-menu-btn');
    const backdrop = document.getElementById('sidebar-backdrop');
    if (!sidebar || !toggleBtn || !backdrop) return;

    const setOpen = (isOpen) => {
      sidebar.classList.toggle('open', isOpen);
      backdrop.classList.toggle('open', isOpen);
      toggleBtn.setAttribute('aria-expanded', String(isOpen));
    };

    toggleBtn.addEventListener('click', () => {
      setOpen(!sidebar.classList.contains('open'));
    });
    backdrop.addEventListener('click', () => setOpen(false));
  }

  function initModalListeners() {
    const overlay = document.getElementById('app-modal');
    if (!overlay) return;
    overlay.addEventListener('click', (e) => {
      if (e.target === overlay || e.target.closest('[data-modal-close]')) {
        closeModal();
      }
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && overlay.classList.contains('open')) {
        closeModal();
      }
    });
  }

  async function refreshHealthBadge() {
    const badge = document.getElementById('live-health-badge');
    if (!badge || !window.SignalAPI) return;
    try {
      const res = await window.SignalAPI.get('/api/health');
      const db = res.data?.database;
      badge.className = 'badge badge-green';
      badge.innerHTML = `<span class="status-dot pulse"></span>SQLite Connected (${db.table_count} tables)`;
    } catch {
      badge.className = 'badge badge-red';
      badge.innerHTML = '<span class="status-dot"></span>DB Offline';
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    initSidebar();
    initModalListeners();
    refreshHealthBadge();
  });

  return { showToast, escapeHtml, openModal, closeModal, refreshHealthBadge };
})();
