/* ==========================================================================
   SignalIQ Canvas Intersection Renderer (Pure Visualization Layer)
   Strictly decoupled from simulation physics (computed on Python backend).
   ========================================================================== */

window.SimulationRenderer = (() => {
  const WORLD = 800;

  function drawRoundedRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, r);
  }

  function drawCityBlocks(ctx) {
    // Base dark urban ground
    ctx.fillStyle = '#071020';
    ctx.fillRect(0, 0, WORLD, WORLD);

    // Subtle smart-city quadrant sidewalks
    const blocks = [
      [0, 0, 314, 314],
      [486, 0, 314, 314],
      [0, 486, 314, 314],
      [486, 486, 314, 314],
    ];
    blocks.forEach(([x, y, w, h]) => {
      ctx.fillStyle = '#0c1931';
      drawRoundedRect(ctx, x + 8, y + 8, w - 16, h - 16, 18);
      ctx.fill();
      ctx.strokeStyle = 'rgba(56, 189, 248, 0.14)';
      ctx.lineWidth = 2;
      ctx.stroke();

      // Subtle architectural roof footprints
      ctx.fillStyle = '#112242';
      drawRoundedRect(ctx, x + 36, y + 36, w - 92, h - 110, 12);
      ctx.fill();
      ctx.fillStyle = '#0f1d38';
      drawRoundedRect(ctx, x + 64, y + h - 86, w - 104, 52, 8);
      ctx.fill();
    });

    // Subtle tech grid overlay on blocks only
    ctx.strokeStyle = 'rgba(34, 211, 238, 0.04)';
    ctx.lineWidth = 1;
    for (let i = 40; i < WORLD; i += 40) {
      if (i > 316 && i < 484) continue;
      ctx.beginPath();
      ctx.moveTo(i, 0);
      ctx.lineTo(i, 314);
      ctx.moveTo(i, 486);
      ctx.lineTo(i, WORLD);
      ctx.moveTo(0, i);
      ctx.lineTo(314, i);
      ctx.moveTo(486, i);
      ctx.lineTo(WORLD, i);
      ctx.stroke();
    }
  }

  function drawRoadsAndMarkings(ctx) {
    // Asphalt corridors
    ctx.fillStyle = '#162033';
    ctx.fillRect(320, 0, 160, WORLD);
    ctx.fillRect(0, 320, WORLD, 160);

    // Intersection box slight tint
    ctx.fillStyle = '#1a253b';
    ctx.fillRect(320, 320, 160, 160);

    // Road curb edge lines
    ctx.strokeStyle = '#334155';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(320, 0); ctx.lineTo(320, 320);
    ctx.moveTo(480, 0); ctx.lineTo(480, 320);
    ctx.moveTo(320, 480); ctx.lineTo(320, WORLD);
    ctx.moveTo(480, 480); ctx.lineTo(480, WORLD);
    ctx.moveTo(0, 320); ctx.lineTo(320, 320);
    ctx.moveTo(480, 320); ctx.lineTo(WORLD, 320);
    ctx.moveTo(0, 480); ctx.lineTo(320, 480);
    ctx.moveTo(480, 480); ctx.lineTo(WORLD, 480);
    ctx.stroke();

    // Double yellow/cyan center medians
    ctx.strokeStyle = 'rgba(245, 158, 11, 0.75)';
    ctx.lineWidth = 2.5;
    [-2.5, 2.5].forEach((off) => {
      ctx.beginPath();
      ctx.moveTo(400 + off, 0); ctx.lineTo(400 + off, 304);
      ctx.moveTo(400 + off, 496); ctx.lineTo(400 + off, WORLD);
      ctx.moveTo(0, 400 + off); ctx.lineTo(304, 400 + off);
      ctx.moveTo(496, 400 + off); ctx.lineTo(WORLD, 400 + off);
      ctx.stroke();
    });

    // Dashed lane dividers
    ctx.strokeStyle = 'rgba(226, 232, 240, 0.35)';
    ctx.lineWidth = 2;
    ctx.setLineDash([16, 16]);
    [360, 440].forEach((x) => {
      ctx.beginPath();
      ctx.moveTo(x, 0); ctx.lineTo(x, 298);
      ctx.moveTo(x, 502); ctx.lineTo(x, WORLD);
      ctx.stroke();
    });
    [360, 440].forEach((y) => {
      ctx.beginPath();
      ctx.moveTo(0, y); ctx.lineTo(298, y);
      ctx.moveTo(502, y); ctx.lineTo(WORLD, y);
      ctx.stroke();
    });
    ctx.setLineDash([]);

    // Zebra crosswalk stripes
    ctx.fillStyle = 'rgba(226, 232, 240, 0.42)';
    for (let i = 328; i < 474; i += 18) {
      ctx.fillRect(i, 309, 10, 14); // North crosswalk
      ctx.fillRect(i, 477, 10, 14); // South crosswalk
      ctx.fillRect(309, i, 14, 10); // West crosswalk
      ctx.fillRect(477, i, 14, 10); // East crosswalk
    }

    // Approach Stop Bars (white)
    ctx.fillStyle = '#e2e8f0';
    ctx.fillRect(322, 303, 76, 4);  // North approach stop bar (heading South)
    ctx.fillRect(402, 493, 76, 4);  // South approach stop bar (heading North)
    ctx.fillRect(303, 402, 4, 76);  // West approach stop bar (heading East)
    ctx.fillRect(493, 322, 4, 76);  // East approach stop bar (heading West)

    // Center sensor box accent
    ctx.strokeStyle = 'rgba(34, 211, 238, 0.18)';
    ctx.lineWidth = 1.5;
    ctx.setLineDash([6, 6]);
    ctx.strokeRect(328, 328, 144, 144);
    ctx.setLineDash([]);

    // Subtle directional lane arrows
    ctx.fillStyle = 'rgba(148, 163, 184, 0.35)';
    ctx.font = '700 18px JetBrains Mono, monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    // North (going down)
    ctx.fillText('↓', 340, 195);
    ctx.fillText('↓', 380, 195);
    // South (going up)
    ctx.fillText('↑', 420, 605);
    ctx.fillText('↑', 460, 605);
    // West (going right)
    ctx.fillText('→', 195, 420);
    ctx.fillText('→', 195, 460);
    // East (going left)
    ctx.fillText('←', 605, 340);
    ctx.fillText('←', 605, 380);
  }

  function drawSignalHead(ctx, x, y, horizontal, activeColor, label) {
    const w = horizontal ? 62 : 24;
    const h = horizontal ? 24 : 62;
    ctx.save();
    ctx.translate(x - w / 2, y - h / 2);

    // Housing
    ctx.fillStyle = '#040914';
    ctx.strokeStyle = '#475569';
    ctx.lineWidth = 1.8;
    drawRoundedRect(ctx, 0, 0, w, h, 8);
    ctx.fill();
    ctx.stroke();

    const lamps = [
      { key: 'red', hex: '#ef4444', glow: 'rgba(239, 68, 68, 0.8)' },
      { key: 'yellow', hex: '#f59e0b', glow: 'rgba(245, 158, 11, 0.8)' },
      { key: 'green', hex: '#10b981', glow: 'rgba(16, 185, 129, 0.85)' },
    ];

    lamps.forEach((lamp, i) => {
      const lx = horizontal ? 12 + i * 19 : w / 2;
      const ly = horizontal ? h / 2 : 12 + i * 19;
      const isOn = activeColor === lamp.key;

      ctx.beginPath();
      ctx.arc(lx, ly, isOn ? 6.4 : 5.4, 0, Math.PI * 2);
      if (isOn) {
        ctx.shadowColor = lamp.glow;
        ctx.shadowBlur = 16;
        ctx.fillStyle = lamp.hex;
      } else {
        ctx.shadowBlur = 0;
        ctx.fillStyle = 'rgba(100, 116, 139, 0.24)';
      }
      ctx.fill();
    });
    ctx.shadowBlur = 0;
    ctx.restore();

    // Small direction tag near signal head
    if (label) {
      ctx.fillStyle = '#94a3b8';
      ctx.font = '700 10px JetBrains Mono, monospace';
      ctx.textAlign = 'center';
      ctx.fillText(label, x, y + (horizontal ? 22 : 42));
    }
  }

  function drawDirectionBadge(ctx, x, y, title, queueCount, signalColor) {
    const badgeColor =
      signalColor === 'green' ? '#10b981' : signalColor === 'yellow' ? '#f59e0b' : '#ef4444';

    ctx.save();
    ctx.fillStyle = 'rgba(5, 11, 22, 0.86)';
    ctx.strokeStyle = badgeColor;
    ctx.lineWidth = 1.6;
    drawRoundedRect(ctx, x - 58, y - 16, 116, 32, 8);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#e2e8f0';
    ctx.font = '700 11px JetBrains Mono, monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(`${title} · Q:${queueCount}`, x, y);
    ctx.restore();
  }

  function drawVehicle(ctx, v) {
    ctx.save();
    ctx.translate(v.x, v.y);
    ctx.rotate(v.heading);

    const hl = v.length / 2;
    const hw = v.width / 2;

    // Ground shadow
    ctx.fillStyle = 'rgba(0, 0, 0, 0.36)';
    drawRoundedRect(ctx, -hl + 1.5, -hw + 2.5, v.length, v.width, v.type === 'motorcycle' ? 4 : 5);
    ctx.fill();

    if (v.type === 'bus') {
      ctx.fillStyle = v.color;
      drawRoundedRect(ctx, -hl, -hw, v.length, v.width, 5);
      ctx.fill();
      ctx.fillStyle = '#0f172a';
      ctx.fillRect(hl - 10, -hw + 2, 7, v.width - 4); // front windshield
      ctx.fillStyle = 'rgba(255, 255, 255, 0.25)';
      ctx.fillRect(-hl + 8, -hw + 4, 14, v.width - 8); // roof AC 1
      ctx.fillRect(-hl + 28, -hw + 4, 14, v.width - 8); // roof AC 2
    } else if (v.type === 'truck') {
      // Trailer
      ctx.fillStyle = '#cbd5e1';
      drawRoundedRect(ctx, -hl, -hw, v.length - 16, v.width, 3);
      ctx.fill();
      ctx.strokeStyle = 'rgba(15, 23, 42, 0.45)';
      ctx.lineWidth = 1;
      ctx.stroke();
      // Cab
      ctx.fillStyle = v.color;
      drawRoundedRect(ctx, hl - 15, -hw + 1, 15, v.width - 2, 4);
      ctx.fill();
      ctx.fillStyle = '#0f172a';
      ctx.fillRect(hl - 6, -hw + 3, 4, v.width - 6);
    } else if (v.type === 'motorcycle') {
      ctx.fillStyle = v.color;
      drawRoundedRect(ctx, -hl, -hw, v.length, v.width, 4);
      ctx.fill();
      // Rider helmet
      ctx.fillStyle = '#f8fafc';
      ctx.beginPath();
      ctx.arc(-1, 0, 3.6, 0, Math.PI * 2);
      ctx.fill();
    } else {
      // Car
      ctx.fillStyle = v.color;
      drawRoundedRect(ctx, -hl, -hw, v.length, v.width, 5);
      ctx.fill();
      // Windshields
      ctx.fillStyle = '#0b1426';
      drawRoundedRect(ctx, 2, -hw + 2.5, 7, v.width - 5, 2);
      ctx.fill();
      drawRoundedRect(ctx, -hl + 5, -hw + 3, 5, v.width - 6, 1.5);
      ctx.fill();
    }

    // Headlights (front)
    ctx.fillStyle = '#fef9c3';
    ctx.fillRect(hl - 2, -hw + 2, 2.2, 3.5);
    ctx.fillRect(hl - 2, hw - 5.5, 2.2, 3.5);

    // Brake lights (glow bright red when stopped / waiting)
    if (v.waiting || v.speed < 12) {
      ctx.shadowColor = 'rgba(239, 68, 68, 0.9)';
      ctx.shadowBlur = 10;
      ctx.fillStyle = '#ff3b30';
    } else {
      ctx.shadowBlur = 0;
      ctx.fillStyle = '#7f1d1d';
    }
    ctx.fillRect(-hl, -hw + 2, 2.4, 4);
    ctx.fillRect(-hl, hw - 6, 2.4, 4);
    ctx.shadowBlur = 0;

    ctx.restore();
  }

  function render(canvas, state, prevVehicleMap, alpha) {
    if (!canvas || !state) return;

    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    const cssSize = Math.max(240, Math.round(rect.width || 600));
    const targetPx = Math.round(cssSize * dpr);

    if (canvas.width !== targetPx || canvas.height !== targetPx) {
      canvas.width = targetPx;
      canvas.height = targetPx;
    }

    const ctx = canvas.getContext('2d');
    const scale = targetPx / WORLD;
    ctx.setTransform(scale, 0, 0, scale, 0, 0);

    drawCityBlocks(ctx);
    drawRoadsAndMarkings(ctx);

    // Interpolate vehicle positions smoothly between previous and latest Python tick
    const clampedAlpha = Math.max(0, Math.min(1, alpha));
    (state.vehicles || []).forEach((v) => {
      const prev = prevVehicleMap ? prevVehicleMap.get(v.id) : null;
      const drawV = prev
        ? {
            ...v,
            x: prev.x + (v.x - prev.x) * clampedAlpha,
            y: prev.y + (v.y - prev.y) * clampedAlpha,
          }
        : v;
      drawVehicle(ctx, drawV);
    });

    // Traffic signals for all four directions
    const signals = state.signals || { north: 'red', south: 'red', east: 'red', west: 'red' };
    drawSignalHead(ctx, 290, 272, false, signals.north, 'N');
    drawSignalHead(ctx, 510, 528, false, signals.south, 'S');
    drawSignalHead(ctx, 528, 290, true, signals.east, 'E');
    drawSignalHead(ctx, 272, 510, true, signals.west, 'W');

    // On-canvas queue badges
    const q = (state.metrics && state.metrics.queues) || { north: 0, south: 0, east: 0, west: 0 };
    drawDirectionBadge(ctx, 400, 34, 'NORTH', q.north, signals.north);
    drawDirectionBadge(ctx, 400, 766, 'SOUTH', q.south, signals.south);
    drawDirectionBadge(ctx, 728, 400, 'EAST', q.east, signals.east);
    drawDirectionBadge(ctx, 72, 400, 'WEST', q.west, signals.west);

    // Subtle countdown pill in corner of intersection
    if (state.phase) {
      ctx.save();
      ctx.fillStyle = 'rgba(5, 11, 22, 0.85)';
      ctx.strokeStyle = 'rgba(56, 189, 248, 0.35)';
      ctx.lineWidth = 1.5;
      drawRoundedRect(ctx, 24, 24, 178, 42, 10);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = '#22d3ee';
      ctx.font = '700 11px JetBrains Mono, monospace';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'top';
      ctx.fillText(state.phase.name, 36, 33);

      ctx.fillStyle = '#e2e8f0';
      ctx.font = '600 10px JetBrains Mono, monospace';
      ctx.fillText(`Switch in ${state.phase.remaining_sec.toFixed(1)}s`, 36, 49);
      ctx.restore();
    }
  }

  return { render };
})();
