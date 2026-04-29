'use strict';

const API = '';   // same origin

// ── State ────────────────────────────────────────────────────────────────────
const SECTORS = ['C', 'S', 'K', 'A'];
const SECTOR_COLORS = {
  C: '#0034aa',   // left  — blue
  S: '#888888',   // bottom — silver
  K: '#0034aa',   // right  — blue
  A: '#dc0000',   // top    — red (ultras, main sector)
};

let activeSectors = new Set(SECTORS);
let animSectors   = new Set(SECTORS);
let gifInterval   = null;
let gifFrames     = [];
let gifFps        = 10;
let gifIdx        = 0;

const canvas  = document.getElementById('stadium-canvas');
const ctx     = canvas.getContext('2d');
const loading = document.getElementById('loading-overlay');
const status  = document.getElementById('status-text');
const seatCnt = document.getElementById('seat-count');
const exportBar = document.getElementById('export-bar');
const animInfo  = document.getElementById('anim-info');

// ── Sector grids ─────────────────────────────────────────────────────────────
function buildSectorGrid(containerId, stateSet) {
  const container = document.getElementById(containerId);
  SECTORS.forEach(sec => {
    const btn = document.createElement('button');
    btn.className = 'sector-btn on';
    btn.textContent = sec;
    btn.dataset.sector = sec;
    btn.addEventListener('click', () => {
      if (stateSet.has(sec)) { stateSet.delete(sec); btn.classList.remove('on'); }
      else { stateSet.add(sec); btn.classList.add('on'); }
    });
    container.appendChild(btn);
  });
}

buildSectorGrid('sector-grid', activeSectors);
buildSectorGrid('sector-grid-anim', animSectors);

// ── Tabs ─────────────────────────────────────────────────────────────────────
document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    tab.classList.add('active');
    const target = tab.dataset.tab;
    document.getElementById('panel-static').classList.toggle('hidden', target !== 'static');
    document.getElementById('panel-animation').classList.toggle('hidden', target !== 'animation');
  });
});

// ── Sliders ──────────────────────────────────────────────────────────────────
document.getElementById('brightness').addEventListener('input', e => {
  document.getElementById('brightness-val').textContent = parseFloat(e.target.value).toFixed(1);
});
document.getElementById('anim-fps').addEventListener('input', e => {
  document.getElementById('fps-val').textContent = e.target.value;
});

// ── Image preview ─────────────────────────────────────────────────────────────
function wireImagePreview(inputId, previewId) {
  document.getElementById(inputId).addEventListener('change', e => {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = ev => {
      const el = document.getElementById(previewId);
      el.innerHTML = `<img src="${ev.target.result}" alt="preview" />`;
    };
    reader.readAsDataURL(file);
  });
}
wireImagePreview('static-image', 'static-img-preview');

// ── Canvas drawing ────────────────────────────────────────────────────────────
function drawFromBase64(b64) {
  const img = new Image();
  img.onload = () => {
    canvas.width  = img.width;
    canvas.height = img.height;
    ctx.drawImage(img, 0, 0);
  };
  img.src = 'data:image/png;base64,' + b64;
}

function drawGifFrame(frameB64s, idx) {
  drawFromBase64(frameB64s[idx]);
}

// ── Stop animation ────────────────────────────────────────────────────────────
function stopGif() {
  if (gifInterval) { clearInterval(gifInterval); gifInterval = null; }
}

// ── Draw GIF from animated base64 ─────────────────────────────────────────────
function startGifLoop(gifB64, fps) {
  stopGif();
  // Use an <img> with the GIF data URI — browser handles frames natively
  const img = new Image();
  img.onload = () => {
    canvas.width  = img.naturalWidth;
    canvas.height = img.naturalHeight;

    // Animate by continuously redrawing the same image (browser cycles GIF frames)
    function tick() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0);
      gifInterval = requestAnimationFrame(tick);
    }
    tick();
  };
  img.src = 'data:image/gif;base64,' + gifB64;
}

// ── Helpers ───────────────────────────────────────────────────────────────────
function setLoading(on) {
  loading.classList.toggle('hidden', !on);
}
function setStatus(msg, isError = false) {
  status.textContent = msg;
  status.style.color = isError ? '#ff4d4d' : 'var(--text-muted)';
}

// ── Static generation ─────────────────────────────────────────────────────────
document.getElementById('btn-generate-static').addEventListener('click', async () => {
  stopGif();
  setLoading(true);
  setStatus('Генерация статики...');
  exportBar.style.display = 'none';
  animInfo.classList.add('hidden');

  const fd = new FormData();
  fd.append('prompt',          document.getElementById('static-prompt').value);
  fd.append('active_sectors',  [...activeSectors].join(','));
  fd.append('brightness',      document.getElementById('brightness').value);

  const fileInput = document.getElementById('static-image');
  if (fileInput.files.length > 0) {
    fd.append('image', fileInput.files[0]);
  }

  try {
    const res  = await fetch(`${API}/api/generate/static`, { method: 'POST', body: fd });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();

    drawFromBase64(data.preview_b64);
    seatCnt.textContent = `${data.seat_count.toLocaleString()} мест активно`;
    setStatus('Статика готова');
    exportBar.style.display = 'flex';
  } catch (err) {
    setStatus('Ошибка: ' + err.message, true);
    console.error(err);
  } finally {
    setLoading(false);
  }
});

// ── Animation generation ──────────────────────────────────────────────────────
document.getElementById('btn-generate-anim').addEventListener('click', async () => {
  stopGif();
  setLoading(true);
  setStatus('Генерация анимации...');
  exportBar.style.display = 'none';
  animInfo.classList.add('hidden');

  const colorHex = document.getElementById('anim-color').value;
  const r = parseInt(colorHex.slice(1,3), 16);
  const g = parseInt(colorHex.slice(3,5), 16);
  const b = parseInt(colorHex.slice(5,7), 16);
  const fps = parseInt(document.getElementById('anim-fps').value);

  const fd = new FormData();
  fd.append('prompt',          document.getElementById('anim-prompt').value);
  fd.append('pattern',         document.getElementById('anim-pattern').value);
  fd.append('active_sectors',  [...animSectors].join(','));
  fd.append('color_r',         r);
  fd.append('color_g',         g);
  fd.append('color_b',         b);
  fd.append('fps',             fps);
  fd.append('brightness',      '1.0');

  const fileInput = document.getElementById('anim-image');
  if (fileInput.files.length > 0) {
    fd.append('image', fileInput.files[0]);
  }

  try {
    const res  = await fetch(`${API}/api/generate/animation`, { method: 'POST', body: fd });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();

    startGifLoop(data.gif_b64, data.fps);
    seatCnt.textContent = `${data.n_frames} кадров · ${data.duration_sec.toFixed(1)}с`;

    document.getElementById('anim-info-text').textContent =
      `Паттерн: ${document.getElementById('anim-pattern').selectedOptions[0].text} · ${data.n_frames} кадров · ${data.fps} fps · ${data.duration_sec.toFixed(1)}с`;
    animInfo.classList.remove('hidden');

    setStatus('Анимация готова');
    exportBar.style.display = 'flex';
  } catch (err) {
    setStatus('Ошибка: ' + err.message, true);
    console.error(err);
  } finally {
    setLoading(false);
  }
});

// ── Export buttons ────────────────────────────────────────────────────────────
document.getElementById('btn-dl-gif').addEventListener('click', () => {
  window.open(`${API}/api/export/gif`, '_blank');
});
document.getElementById('btn-dl-scenario').addEventListener('click', () => {
  window.open(`${API}/api/export/scenario`, '_blank');
});
document.getElementById('btn-dl-zip').addEventListener('click', () => {
  window.open(`${API}/api/export/zip`, '_blank');
});

// ── Sector legend ─────────────────────────────────────────────────────────────
const legend = document.getElementById('sector-legend');
SECTORS.forEach(sec => {
  const item = document.createElement('div');
  item.className = 'legend-item';
  item.innerHTML = `<div class="legend-dot" style="background:${SECTOR_COLORS[sec]}"></div><span>${sec}</span>`;
  legend.appendChild(item);
});

// ── Init: draw empty stadium outline ─────────────────────────────────────────
(async function initStadium() {
  try {
    const info = await fetch(`${API}/api/stadium`).then(r => r.json());
    setStatus(`ВЭБ Арена · ${info.total_seats.toLocaleString()} мест`);
    seatCnt.textContent = '';

    // Draw placeholder oval
    const W = info.grid_w * 4;
    const H = info.grid_h * 4;
    canvas.width  = W;
    canvas.height = H;

    ctx.fillStyle = '#050505';
    ctx.fillRect(0, 0, W, H);

    // Outer ellipse
    ctx.beginPath();
    ctx.ellipse(W/2, H/2, W/2 - 10, H/2 - 10, 0, 0, Math.PI * 2);
    ctx.strokeStyle = '#2a2a2a';
    ctx.lineWidth = 2;
    ctx.stroke();

    // Inner ellipse (field)
    ctx.beginPath();
    ctx.ellipse(W/2, H/2, (info.grid_w * 0.293) * 4, (info.grid_h * 0.289) * 4, 0, 0, Math.PI * 2);
    ctx.strokeStyle = '#1e3a1e';
    ctx.lineWidth = 2;
    ctx.stroke();

    // Field fill
    ctx.beginPath();
    ctx.ellipse(W/2, H/2, (info.grid_w * 0.293) * 4, (info.grid_h * 0.289) * 4, 0, 0, Math.PI * 2);
    ctx.fillStyle = '#0a1f0a';
    ctx.fill();

    // Sector labels — C S K A
    const sectorAngles = { A: -90, K: 0, S: 90, C: 180 };
    const sectorLabelColors = { C:'#3355cc', S:'#888888', K:'#3355cc', A:'#dd2222' };
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    const rx = W/2 * 0.80, ry = H/2 * 0.80;
    Object.entries(sectorAngles).forEach(([sec, deg]) => {
      const rad = deg * Math.PI / 180;
      const x = W/2 + rx * Math.cos(rad);
      const y = H/2 + ry * Math.sin(rad);
      ctx.font = 'bold 20px SF Pro Display, sans-serif';
      ctx.fillStyle = sectorLabelColors[sec];
      ctx.fillText(sec, x, y);
    });

  } catch(e) {
    setStatus('Не удалось подключиться к серверу', true);
  }
})();
