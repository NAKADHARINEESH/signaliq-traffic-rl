/* ==========================================================================
   Overview Page — Real Timing Constraints Chart & Phase Reference Toggle
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  const { palette, createBarChart } = window.SignalCharts;

  // 1. Signal Timing Constraints Chart (100% real SQLite values)
  const timingCanvas = document.getElementById('timingConstraintsChart');
  if (timingCanvas) {
    const minGreen = Number(timingCanvas.dataset.minGreen || 10);
    const maxGreen = Number(timingCanvas.dataset.maxGreen || 60);
    const yellow = Number(timingCanvas.dataset.yellow || 3);
    const allRed = Number(timingCanvas.dataset.allRed || 2);
    const step = Number(timingCanvas.dataset.step || 5);

    createBarChart(timingCanvas, {
      labels: ['Decision Step', 'All-Red Clear', 'Yellow Clear', 'Min Green', 'Max Green'],
      values: [step, allRed, yellow, minGreen, maxGreen],
      colors: [palette.blue, palette.red, palette.amber, palette.green, palette.cyan],
      label: 'Duration',
      yUnit: ' s',
    });
  }

  // 2. Database Table Row Distribution Chart (real SQLite row counts)
  const dbCanvas = document.getElementById('dbTablesChart');
  if (dbCanvas) {
    const labels = JSON.parse(dbCanvas.dataset.labels || '[]');
    const counts = JSON.parse(dbCanvas.dataset.counts || '[]');
    const colors = counts.map((v) => (v > 0 ? palette.cyan : 'rgba(100, 116, 139, 0.35)'));

    createBarChart(dbCanvas, {
      labels,
      values: counts,
      colors,
      label: 'Rows',
      horizontal: true,
    });
  }

  // 3. Architectural Signal Phase Reference Diagram Cycle (clearly labeled demo)
  const phaseBtn = document.getElementById('toggle-phase-btn');
  const phaseLabel = document.getElementById('phase-label');
  const miniLamps = document.querySelectorAll('#phase-status-lamps .lamp');
  const nsN = document.getElementById('lamp-ns-n');
  const nsS = document.getElementById('lamp-ns-s');
  const ewW = document.getElementById('lamp-ew-w');
  const ewE = document.getElementById('lamp-ew-e');

  if (phaseBtn && phaseLabel && nsN && nsS && ewW && ewE) {
    const phases = [
      { name: 'NS_GREEN', ns: '#10b981', ew: '#ef4444', cls: 'text-green', lampIdx: 2 },
      { name: 'NS_YELLOW', ns: '#f59e0b', ew: '#ef4444', cls: 'text-amber', lampIdx: 1 },
      { name: 'ALL_RED', ns: '#ef4444', ew: '#ef4444', cls: 'text-red', lampIdx: 0 },
      { name: 'EW_GREEN', ns: '#ef4444', ew: '#10b981', cls: 'text-green', lampIdx: 2 },
      { name: 'EW_YELLOW', ns: '#ef4444', ew: '#f59e0b', cls: 'text-amber', lampIdx: 1 },
      { name: 'ALL_RED', ns: '#ef4444', ew: '#ef4444', cls: 'text-red', lampIdx: 0 },
    ];
    let idx = 0;

    const renderPhase = (p) => {
      nsN.setAttribute('fill', p.ns);
      nsS.setAttribute('fill', p.ns);
      ewW.setAttribute('fill', p.ew);
      ewE.setAttribute('fill', p.ew);
      phaseLabel.textContent = p.name;
      phaseLabel.className = `mono ${p.cls}`;
      miniLamps.forEach((lamp, i) => lamp.classList.toggle('on', i === p.lampIdx));
    };

    phaseBtn.addEventListener('click', () => {
      idx = (idx + 1) % phases.length;
      renderPhase(phases[idx]);
    });
  }
});
