import time, json, itertools
import numpy as np
import gradio as gr
from PIL import Image, ImageDraw

custom_css = """
.progress-bar, .eta-bar, .progress-text, .generating, .wrap.default { display: none !important; }
#custom-loader-container { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 32px; background: #0B1120; border-radius: 20px; margin: 14px 0; }
.loader-wrapper { position: relative; width: 120px; height: 120px; display: flex; align-items: center; justify-content: center; }
.comet-ring, .comet-glow { position: absolute; width: 100%; height: 100%; border-radius: 50%; animation: spinComet 1.15s linear infinite; }
.comet-ring { background: conic-gradient(from 0deg, transparent 55deg, #06B6D4 135deg, #3B82F6 210deg, #8B5CF6 285deg, #EC4899 355deg, #FFF 360deg); -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 5px), #000 calc(100% - 4px)); }
.comet-glow { background: conic-gradient(from 0deg, transparent 170deg, rgba(139,92,246,0.45) 280deg, rgba(236,72,153,0.85) 360deg); filter: blur(9px); -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 9px), #000 calc(100% - 4px)); }
.jigsaw-svg { width: 68px; height: 68px; z-index: 2; overflow: visible; }
.jigsaw-piece { opacity: 0; transform-origin: 50px 50px; }
.jp1 { fill: #06B6D4; animation: popJigsaw 1.8s infinite 0.0s; }
.jp2 { fill: #3B82F6; animation: popJigsaw 1.8s infinite 0.3s; }
.jp3 { fill: #8B5CF6; animation: popJigsaw 1.8s infinite 0.6s; }
.jp4 { fill: #EC4899; animation: popJigsaw 1.8s infinite 0.9s; }
.loader-text { margin-top: 16px; font-weight: 600; font-size: 14px; color: #F8FAFC; }
@keyframes spinComet { 100% { transform: rotate(360deg); } }
@keyframes popJigsaw { 0%, 100% { opacity: 0; transform: scale(0.65); } 20%, 75% { opacity: 1; transform: scale(1); } }
.bb-wrap { display: flex; flex-wrap: wrap; gap: 24px; justify-content: center; padding: 12px; user-select: none; }
.bb-box { background: #F8F7FF; padding: 16px; border-radius: 16px; border: 1px solid #E2E8F0; text-align: center; }
.bb-title { font-weight: 700; color: #4C1D95; margin-bottom: 10px; font-size: 15px; }
.bb-grid { display: inline-grid; gap: 3px; background: #CBD5E1; padding: 4px; border-radius: 8px; }
.bb-cell { width: 32px; height: 32px; background: #FFFFFF; border-radius: 4px; cursor: pointer; transition: background 0.08s; display: flex; align-items: center; justify-content: center; font-weight: bold; color: white; font-size: 14px; }
.bb-cell.active { background: #8B5CF6; box-shadow: inset 0 0 0 1px #6D28D9; }
.bb-cell.start { background: #10B981 !important; box-shadow: inset 0 0 0 2px #059669; }
.bb-pcell { width: 24px; height: 24px; background: #FFFFFF; border-radius: 3px; cursor: pointer; }
.bb-pcell.active { background: #8B5CF6; }
.bb-pieces-row { display: flex; gap: 12px; justify-content: center; flex-wrap: wrap; }
.bb-btn { margin-top: 6px; padding: 6px 14px; border-radius: 8px; border: 1px solid #C4B5FD; background: #EDE9FE; color: #5B21B6; font-weight: 600; cursor: pointer; }
.bb-btn:hover { background: #DDD6FE; }
.bb-btn-green { background: #10B981; color: white; border-color: #059669; }
.bb-btn-green:hover { background: #059669; }
.step-hint { margin-top: 10px; font-weight: 700; font-size: 14px; color: #6D28D9; }
"""

LOADER_HTML = """
<div id="custom-loader-container"><div class="loader-wrapper"><div class="comet-glow"></div><div class="comet-ring"></div>
<svg class="jigsaw-svg" viewBox="0 0 100 100">
<path class="jigsaw-piece jp1" d="M 12,18 Q 12,12 18,12 L 49,12 L 49,23 C 56,23 56,35 49,35 L 49,49 L 35,49 C 35,42 23,42 23,49 L 12,49 Z" />
<path class="jigsaw-piece jp2" d="M 51,12 L 82,12 Q 88,12 88,18 L 88,49 L 77,49 C 77,56 65,56 65,49 L 51,49 L 51,35 C 58,35 58,23 51,23 Z" />
<path class="jigsaw-piece jp3" d="M 51,51 L 65,51 C 65,58 77,58 77,51 L 88,51 L 88,82 Q 88,88 82,88 L 51,88 L 51,77 C 44,77 44,65 51,65 Z" />
<path class="jigsaw-piece jp4" d="M 12,51 L 23,51 C 23,44 35,44 35,51 L 49,51 L 49,65 C 42,65 42,77 49,77 L 49,88 L 18,88 Q 12,88 12,82 Z" />
</svg></div><div class="loader-text">AI is calculating optimal moves...</div></div>
"""

UI_BB_HTML = """
<div class="bb-wrap">
  <div class="bb-box">
    <div class="bb-title">Current Board (Click or Drag)</div>
    <div style="margin-bottom:8px;">
      <label style="font-weight:600;color:#475569;">Grid Size: </label>
      <select id="bb-size" onchange="initBoard(this.value)" style="padding:4px 8px;border-radius:6px;border:1px solid #CBD5E1;">
        <option value="6">6 x 6</option><option value="7">7 x 7</option><option value="8" selected>8 x 8</option>
        <option value="9">9 x 9</option><option value="10">10 x 10</option>
      </select>
    </div>
    <div id="board-grid" class="bb-grid"></div><br>
    <button class="bb-btn" onclick="initBoard(window.bbSize)">❌</button>
  </div>
  <div class="bb-box">
    <div class="bb-title">Select Piece Shapes (5x5)</div>
    <div class="bb-pieces-row">
      <div><div style="font-size:12px;font-weight:600;margin-bottom:4px;">Piece 1</div><div id="p0-grid" class="bb-grid"></div></div>
      <div><div style="font-size:12px;font-weight:600;margin-bottom:4px;">Piece 2</div><div id="p1-grid" class="bb-grid"></div></div>
      <div><div style="font-size:12px;font-weight:600;margin-bottom:4px;">Piece 3</div><div id="p2-grid" class="bb-grid"></div></div>
    </div>
    <button class="bb-btn" onclick="clearPieces()">🗑️</button>
  </div>
</div>
"""

UI_PATH_HTML = """
<div class="bb-wrap">
  <div class="bb-box">
    <div class="bb-title">One-Line Map Board</div>
    <div style="margin-bottom:8px; display:flex; gap:8px; justify-content:center; align-items:center;">
      <label style="font-weight:600;color:#475569;">Rows:</label>
      <input id="p-rows" type="number" value="8" min="6" max="10" onchange="initPathGrid()" style="width:52px;padding:4px;border-radius:6px;border:1px solid #CBD5E1;">
      <label style="font-weight:600;color:#475569;">Cols:</label>
      <input id="p-cols" type="number" value="8" min="6" max="10" onchange="initPathGrid()" style="width:52px;padding:4px;border-radius:6px;border:1px solid #CBD5E1;">
    </div>
    <div id="path-grid" class="bb-grid"></div>
    <div id="path-step-hint" class="step-hint">Draw a map</div>
    <div style="display:flex; gap:8px; justify-content:center;">
      <button id="btn-path-reset" class="bb-btn" onclick="initPathGrid()">🔄 Reset</button>
      <button id="btn-path-complete" class="bb-btn bb-btn-green" onclick="completeMap()">✅ Complete</button>
      <button id="btn-path-edit" class="bb-btn" onclick="editMap()" style="display:none;">✏️ Edit Map</button>
    </div>
  </div>
</div>
"""

JS_INIT = """
() => {
  let isDown = false, paintVal = 1;
  document.addEventListener('mouseup', () => { isDown = false; });

  window.bbSize = 8; window.bbBoard = Array(64).fill(0);
  window.bbPieces = [Array(25).fill(0), Array(25).fill(0), Array(25).fill(0)];

  window.initBoard = (sz) => {
    window.bbSize = parseInt(sz);
    window.bbBoard = Array(window.bbSize ** 2).fill(0);
    const box = document.getElementById('board-grid');
    if (!box) return;
    box.style.gridTemplateColumns = `repeat(${window.bbSize}, 32px)`; box.innerHTML = '';
    for (let i = 0; i < window.bbBoard.length; i++) {
      const c = document.createElement('div'); c.className = 'bb-cell';
      c.onmousedown = (e) => { e.preventDefault(); isDown = true; paintVal = window.bbBoard[i] ? 0 : 1; window.bbBoard[i] = paintVal; c.classList.toggle('active', !!paintVal); };
      c.onmouseenter = () => { if (isDown) { window.bbBoard[i] = paintVal; c.classList.toggle('active', !!paintVal); } };
      box.appendChild(c);
    }
  };

  window.initPieces = () => {
    for (let p = 0; p < 3; p++) {
      const box = document.getElementById(`p${p}-grid`);
      if (!box) continue;
      box.style.gridTemplateColumns = 'repeat(5, 24px)'; box.innerHTML = '';
      for (let i = 0; i < 25; i++) {
        const c = document.createElement('div'); c.className = 'bb-pcell';
        c.onmousedown = (e) => { e.preventDefault(); isDown = true; paintVal = window.bbPieces[p][i] ? 0 : 1; window.bbPieces[p][i] = paintVal; c.classList.toggle('active', !!paintVal); };
        c.onmouseenter = () => { if (isDown) { window.bbPieces[p][i] = paintVal; c.classList.toggle('active', !!paintVal); } };
        box.appendChild(c);
      }
    }
  };
  window.clearPieces = () => { window.bbPieces = [Array(25).fill(0), Array(25).fill(0), Array(25).fill(0)]; window.initPieces(); };

  window.pRows = 8; window.pCols = 8; window.pGrid = Array(64).fill(1); window.pPhase = 'draw';
  window.completeMap = () => {
    window.pPhase = 'start';
    document.getElementById('path-step-hint').innerText = 'Choose a start';
    document.getElementById('btn-path-complete').style.display = 'none';
    document.getElementById('btn-path-edit').style.display = 'inline-block';
  };
  window.editMap = () => {
    window.pPhase = 'draw';
    window.pGrid = window.pGrid.map(v => v === 2 ? 0 : v);
    document.querySelectorAll('#path-grid .bb-cell').forEach(x => { x.classList.remove('start'); x.innerText = ''; });
    document.getElementById('path-step-hint').innerText = 'Draw a map';
    document.getElementById('btn-path-complete').style.display = 'inline-block';
    document.getElementById('btn-path-edit').style.display = 'none';
  };
  window.initPathGrid = () => {
    const box = document.getElementById('path-grid');
    if (!box) return;
    window.pRows = parseInt(document.getElementById('p-rows').value) || 8;
    window.pCols = parseInt(document.getElementById('p-cols').value) || 8;
    window.pGrid = Array(window.pRows * window.pCols).fill(1);
    window.pPhase = 'draw';
    document.getElementById('path-step-hint').innerText = 'Draw a map';
    document.getElementById('btn-path-complete').style.display = 'inline-block';
    document.getElementById('btn-path-edit').style.display = 'none';
    box.style.gridTemplateColumns = `repeat(${window.pCols}, 32px)`; box.innerHTML = '';
    for (let i = 0; i < window.pGrid.length; i++) {
      const c = document.createElement('div'); c.className = 'bb-cell active';
      c.onmousedown = (e) => {
        e.preventDefault(); isDown = true;
        if (window.pPhase === 'draw') {
          paintVal = window.pGrid[i] === 1 ? 0 : 1;
          window.pGrid[i] = paintVal;
          c.classList.toggle('active', paintVal === 1);
        } else if (window.pPhase === 'start' && window.pGrid[i] !== 1) {
          window.pGrid = window.pGrid.map(v => v === 2 ? 0 : v);
          document.querySelectorAll('#path-grid .bb-cell').forEach(x => { x.classList.remove('start'); x.innerText = ''; });
          window.pGrid[i] = 2; c.classList.add('start'); c.innerText = 'S';
        }
      };
      c.onmouseenter = () => {
        if (isDown && window.pPhase === 'draw') {
          window.pGrid[i] = paintVal;
          c.classList.toggle('active', paintVal === 1);
        }
      };
      box.appendChild(c);
    }
  };

  window.initBoard(8); window.initPieces(); window.initPathGrid();
}
"""
def trim(p):
    pts = np.argwhere(p == 1)
    if pts.size == 0: return None
    r0, c0 = pts.min(axis=0); r1, c1 = pts.max(axis=0)
    return p[r0:r1+1, c0:c1+1]

def step_move(g, p, r, c):
    R, C = g.shape; pr, pc = p.shape
    if r + pr > R or c + pc > C or np.any((g[r:r+pr, c:c+pc] == 1) & (p == 1)): return None, 0
    ng = g.copy(); ng[r:r+pr, c:c+pc] += p
    fr = [i for i in range(R) if np.all(ng[i, :] == 1)]
    fc = [j for j in range(C) if np.all(ng[:, j] == 1)]
    for i in fr: ng[i, :] = 0
    for j in fc: ng[:, j] = 0
    return ng, len(fr) + len(fc)

def solve_moves(grid, pieces):
    best_s, best_p = -1, None
    for perm in itertools.permutations(pieces):
        def bt(idx, cg, st, cl):
            nonlocal best_s, best_p
            if idx == len(perm):
                sc = cl * 50 + np.sum(cg == 0)
                if sc > best_s: best_s, best_p = sc, list(st)
                return
            p, oi = perm[idx]; R, C = cg.shape; pr, pc = p.shape
            for r in range(R - pr + 1):
                for c in range(C - pc + 1):
                    ng, c_cnt = step_move(cg, p, r, c)
                    if ng is not None:
                        st.append((oi, p, r, c, cg.copy()))
                        bt(idx + 1, ng, st, cl + c_cnt)
                        st.pop()
        bt(0, grid, [], 0)
    return best_p

def make_imgs(steps, R, C):
    res, cs, m = [], 40, 20
    w, h = C * cs + m * 2, R * cs + m * 2 + 120
    for si, (oi, p, tr, tc, bg) in enumerate(steps):
        img = Image.new("RGB", (w, h), (255, 255, 255)); d = ImageDraw.Draw(img)
        for r in range(R):
            for c in range(C):
                fill_c = (196, 181, 253) if bg[r, c] else (248, 247, 255)
                d.rectangle((m+c*cs, m+r*cs, m+(c+1)*cs, m+(r+1)*cs), fill=fill_c, outline=(210, 205, 230))
        pr, pc = p.shape
        for r in range(pr):
            for c in range(pc):
                if p[r, c]:
                    d.rectangle((m+(tc+c)*cs+3, m+(tr+r)*cs+3, m+(tc+c+1)*cs-3, m+(tr+r+1)*cs-3), fill=(139, 92, 246), outline=(76, 29, 149), width=3)
        sx, sy, ms = m + oi * (w // 3) + 20, m + R * cs + 30, 18
        for r in range(pr):
            for c in range(pc):
                if p[r, c]:
                    d.rectangle((sx+c*ms, sy+r*ms, sx+(c+1)*ms, sy+(r+1)*ms), fill=(91, 33, 182), outline=(255, 255, 255))
        ex, ey = m + (tc + pc / 2) * cs, m + (tr + pr / 2) * cs
        d.line(((sx + 15, sy), (ex, ey)), fill=(76, 29, 149), width=4)
        d.ellipse((ex-6, ey-6, ex+6, ey+6), fill=(76, 29, 149))
        res.append((img, f"Step {si + 1}: Place Piece #{oi + 1}"))
    return res

def run_solver(json_str):
    yield gr.update(value=LOADER_HTML, visible=True), []
    time.sleep(1.0)
    data = json.loads(json_str)
    sz = int(data["size"])
    bg = np.array(data["board"], dtype=int).reshape((sz, sz))
    pcs = [(t, i) for i, raw in enumerate(data["pieces"]) if (t := trim(np.array(raw, dtype=int).reshape((5, 5)))) is not None]
    if not pcs:
        gr.Warning("Please select at least 1 piece in the 5x5 grids.")
        yield gr.update(visible=False), []
        return
    steps = solve_moves(bg, pcs)
    if not steps:
        gr.Warning("No valid placement combinations left.")
        yield gr.update(visible=False), []
        return
    yield gr.update(visible=False), make_imgs(steps, sz, sz)

def solve_one_line(grid):
    R, C = grid.shape
    walkable = [(r, c) for r in range(R) for c in range(C) if grid[r, c] != 1]
    target_len = len(walkable)
    if target_len < 2: return None
    starts = [(r, c) for r in range(R) for c in range(C) if grid[r, c] == 2] or walkable
    dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    visited = set()

    def neighbors(r, c):
        return [(r + dr, c + dc) for dr, dc in dirs if 0 <= r + dr < R and 0 <= c + dc < C and grid[r + dr, c + dc] != 1 and (r + dr, c + dc) not in visited]

    def dfs(r, c, path):
        if len(path) == target_len: return list(path)
        for nr, nc in sorted(neighbors(r, c), key=lambda pos: len(neighbors(*pos))):
            visited.add((nr, nc)); path.append((nr, nc))
            if (res := dfs(nr, nc, path)): return res
            path.pop(); visited.remove((nr, nc))
        return None

    for sr, sc in starts:
        visited = {(sr, sc)}
        if (ans := dfs(sr, sc, [(sr, sc)])): return ans
    return None

def draw_path_img(grid, path):
    R, C = grid.shape; cs, m = 48, 20
    w, h = C * cs + m * 2, R * cs + m * 2
    img = Image.new("RGB", (w, h), (255, 255, 255)); d = ImageDraw.Draw(img)
    for r in range(R):
        for c in range(C):
            fill_c = (139, 92, 246) if grid[r, c] == 1 else (248, 247, 255)
            d.rectangle((m+c*cs, m+r*cs, m+(c+1)*cs, m+(r+1)*cs), fill=fill_c, outline=(203, 213, 225), width=2)
    pts = [(m + c * cs + cs // 2, m + r * cs + cs // 2) for r, c in path]
    if len(pts) > 1: d.line(pts, fill=(109, 40, 217), width=10, joint="curve")
    for idx, (px, py) in enumerate(pts):
        color = (16, 185, 129) if idx == 0 else ((239, 68, 68) if idx == len(pts)-1 else (139, 92, 246))
        rad = 12 if idx in (0, len(pts)-1) else 5
        d.ellipse((px-rad, py-rad, px+rad, py+rad), fill=color)
    return img

def run_path_solver(json_str):
    yield gr.update(value=LOADER_HTML, visible=True), None
    time.sleep(1.0)
    data = json.loads(json_str)
    R, C = int(data["rows"]), int(data["cols"])
    grid = np.array(data["grid"], dtype=int).reshape((R, C))
    path = solve_one_line(grid)
    if not path:
        gr.Warning("No valid one-line path found! Please check your start point or map.")
        yield gr.update(visible=False), None
        return
    yield gr.update(visible=False), draw_path_img(grid, path)

with gr.Blocks(title="VMT 2.5 Model", css=custom_css) as demo:
    gr.Markdown("## 🥏 VMT 2.5")
    with gr.Tabs():
        with gr.Tab("Block Blast Solver"):
            gr.HTML(UI_BB_HTML)
            state_box = gr.Textbox(visible=False)
            sb = gr.Button("Solve", variant="primary")
            lb, gl = gr.HTML(visible=False), gr.Gallery(label="Answer", columns=3)
            sb.click(fn=run_solver, inputs=[state_box], outputs=[lb, gl], js="(x) => JSON.stringify({size: window.bbSize, board: window.bbBoard, pieces: window.bbPieces})", show_progress="hidden")
        with gr.Tab("One-Line Solver") as t_path:
            gr.HTML(UI_PATH_HTML)
            p_state = gr.Textbox(visible=False)
            pb = gr.Button("Solve", variant="primary")
            plb, p_img = gr.HTML(visible=False), gr.Image(label="Answer (Green: Start ➔ Red: End)", type="pil")
            pb.click(fn=run_path_solver, inputs=[p_state], outputs=[plb, p_img], js="(x) => JSON.stringify({rows: window.pRows, cols: window.pCols, grid: window.pGrid})", show_progress="hidden")
            t_path.select(None, None, None, js="() => { const b = document.getElementById('path-grid'); if (b && !b.children.length) window.initPathGrid(); }")
    demo.load(None, None, None, js=JS_INIT)

demo.launch(server_name="0.0.0.0", server_port=7860)


