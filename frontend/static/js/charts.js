/* ==========================================================================
   Shared Chart.js Dark Smart-City Theme Helpers
   ========================================================================== */

window.SignalCharts = (() => {
  const palette = {
    cyan: '#22d3ee',
    blue: '#3b82f6',
    green: '#10b981',
    amber: '#f59e0b',
    red: '#ef4444',
    grid: 'rgba(148, 163, 184, 0.12)',
    text: '#94a3b8',
    textStrong: '#e2e8f0',
  };

  function applyGlobalDefaults() {
    if (typeof window.Chart === 'undefined') return;
    const { defaults } = window.Chart;
    defaults.color = palette.text;
    defaults.font.family = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
    defaults.plugins.tooltip.backgroundColor = '#0a1428';
    defaults.plugins.tooltip.borderColor = 'rgba(56, 189, 248, 0.35)';
    defaults.plugins.tooltip.borderWidth = 1;
    defaults.plugins.tooltip.titleColor = palette.textStrong;
    defaults.plugins.tooltip.bodyColor = '#cbd5e1';
    defaults.plugins.tooltip.padding = 10;
    defaults.plugins.tooltip.cornerRadius = 8;
  }

  function createBarChart(canvas, { labels, values, colors, label, yUnit = '', horizontal = false }) {
    if (!canvas || typeof window.Chart === 'undefined') return null;
    applyGlobalDefaults();

    return new window.Chart(canvas, {
      type: 'bar',
      data: {
        labels,
        datasets: [
          {
            label,
            data: values,
            backgroundColor: colors,
            borderRadius: 6,
            borderSkipped: false,
            maxBarThickness: 42,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        indexAxis: horizontal ? 'y' : 'x',
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (ctx) => {
                const rawVal = horizontal ? ctx.parsed.x : ctx.parsed.y;
                return `${label}: ${rawVal}${yUnit}`;
              },
            },
          },
        },
        scales: {
          x: {
            grid: { color: horizontal ? palette.grid : 'transparent' },
            ticks: {
              color: palette.text,
              font: { size: 11, family: "'JetBrains Mono', monospace" },
            },
          },
          y: {
            beginAtZero: true,
            grid: { color: horizontal ? 'transparent' : palette.grid },
            ticks: {
              color: palette.text,
              precision: 0,
              font: { size: 11, family: "'JetBrains Mono', monospace" },
            },
          },
        },
      },
    });
  }

  return { palette, applyGlobalDefaults, createBarChart };
})();
