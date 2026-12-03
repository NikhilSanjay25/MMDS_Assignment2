"""Play the end-semester bot in a web browser.

    python endsem_web.py                 # then open http://localhost:8000
    python endsem_web.py --port 8080 --model ../models/eval_mlp.json

Uses only the standard library plus python-chess and numpy (no Spark), so it runs in WSL or on Windows.
The page sends the full move list on every request; the server replays it, so it keeps no game state and
the bot sees the real ply count (the evaluation uses it as a feature).
"""
import argparse
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import chess

from endsem_bot import DEFAULT_MODEL, make_player

MODEL_PATH = DEFAULT_MODEL


def _state(board, extra=None):
    out = board.outcome(claim_draw=True)
    last = board.move_stack[-1] if board.move_stack else None
    king = board.king(board.turn) if board.is_check() else None
    replay, san = chess.Board(), []
    for m in board.move_stack:
        san.append(replay.san(m))
        replay.push(m)
    ev = make_player("ml:1", MODEL_PATH)          # cached evaluator, used only for the eval bar
    s = {
        "ok": True,
        "fen": board.fen(),
        "moves": [m.uci() for m in board.move_stack],
        "san": san,
        "turn": "w" if board.turn == chess.WHITE else "b",
        "legal": [m.uci() for m in board.legal_moves] if out is None else [],
        "check": chess.square_name(king) if king is not None else None,
        "last": [chess.square_name(last.from_square), chess.square_name(last.to_square)] if last else None,
        "over": out is not None,
        "result": out.result() if out else None,
        "reason": out.termination.name.replace("_", " ").lower() if out else None,
        "p_white": round(ev.ev.p_white(board), 4),
        "model": os.path.basename(MODEL_PATH),
    }
    s.update(extra or {})
    return s


def handle(req):
    board = chess.Board()
    for u in req.get("moves", []):
        m = chess.Move.from_uci(u)
        if m not in board.legal_moves:
            return {"ok": False, "error": f"illegal move {u}"}
        board.push(m)
    extra = {}
    if req.get("botMove") and not board.is_game_over(claim_draw=True):
        depth = max(1, min(4, int(req.get("depth", 2))))
        bot = make_player(f"ml:{depth}", MODEL_PATH, None, float(req.get("margin", 0.02)), int(req.get("elo", 1200)))
        t0 = time.time()
        m = bot.choose(board)
        extra = {"bot_san": board.san(m), "nodes": bot.nodes, "think_ms": int(1000 * (time.time() - t0))}
        board.push(m)
    return _state(board, extra)


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.split("?")[0] in ("/", "/index.html"):
            self._send(200, PAGE, "text/html; charset=utf-8")
        else:
            self._send(404, "not found", "text/plain")

    def do_POST(self):
        if self.path != "/api/state":
            return self._send(404, "not found", "text/plain")
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            res = handle(req)
        except Exception as e:                      # bad input should not kill the server
            res = {"ok": False, "error": str(e)}
        self._send(200, json.dumps(res), "application/json")

    def log_message(self, *a):
        pass


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Low-Elo bot</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{--light:#eed9b6;--dark:#b58863;--bg:#1e1f22;--panel:#2b2d31;--text:#e6e6e6;--muted:#9a9ca3;--accent:#6ca0dc}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.4 system-ui,Segoe UI,sans-serif;display:flex;justify-content:center;padding:24px}
.wrap{display:flex;gap:24px;flex-wrap:wrap;align-items:flex-start}
.boardcol{display:flex;gap:10px}
.evalbar{width:22px;height:min(80vmin,560px);background:#333;border-radius:4px;position:relative;overflow:hidden}
.evalbar .w{position:absolute;bottom:0;left:0;right:0;background:#f0f0f0;transition:height .3s}
.evalbar.flip .w{bottom:auto;top:0}
#board{width:min(80vmin,560px);height:min(80vmin,560px);display:grid;grid-template:repeat(8,1fr)/repeat(8,1fr);border-radius:4px;overflow:hidden;box-shadow:0 4px 20px #0008}
.sq{position:relative;display:flex;align-items:center;justify-content:center;cursor:pointer;user-select:none}
.sq.l{background:var(--light)}.sq.d{background:var(--dark)}
.sq.last.l{background:#f6eb72}.sq.last.d{background:#dcc34b}
.sq.sel{box-shadow:inset 0 0 0 4px #4a8}
.sq.check{background:radial-gradient(circle,#ff3b3b 20%,#e00a 55%,transparent 80%)}
.sq.dot::after{content:"";width:26%;height:26%;border-radius:50%;background:#0004}
.sq.cap::after{content:"";position:absolute;inset:4%;border-radius:50%;border:5px solid #0004}
.pc{font-size:min(8.2vmin,58px);line-height:1;font-family:"Segoe UI Symbol","DejaVu Sans","Noto Sans Symbols2",serif}
.pc.w{color:#fff;text-shadow:0 0 2px #000,0 0 1px #000,0 1px 2px #000}
.pc.b{color:#111;text-shadow:0 0 1px #fff8}
.coord{position:absolute;font-size:11px;font-weight:600;opacity:.75}
.coord.f{right:3px;bottom:1px}.coord.r{left:3px;top:1px}
.sq.l .coord{color:var(--dark)}.sq.d .coord{color:var(--light)}
.side{width:300px;background:var(--panel);border-radius:8px;padding:16px;display:flex;flex-direction:column;gap:12px}
h1{font-size:18px;margin:0}
.muted{color:var(--muted);font-size:13px}
.status{padding:10px;border-radius:6px;background:#0003;min-height:42px}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
label{font-size:13px;color:var(--muted)}
select,button{background:#3a3c42;color:var(--text);border:1px solid #4a4c53;border-radius:6px;padding:6px 10px;font:inherit;cursor:pointer}
button:hover{background:#44474e}button.primary{background:var(--accent);border-color:var(--accent);color:#fff}
button:disabled{opacity:.5;cursor:default}
#moves{max-height:240px;overflow:auto;font-family:ui-monospace,Consolas,monospace;font-size:13px;background:#0003;border-radius:6px;padding:8px;display:grid;grid-template-columns:32px 1fr 1fr;gap:2px 6px}
#moves .n{color:var(--muted)}
.think{display:inline-block;width:12px;height:12px;border:2px solid var(--accent);border-top-color:transparent;border-radius:50%;animation:s 1s linear infinite;vertical-align:-2px;margin-right:6px}
@keyframes s{to{transform:rotate(360deg)}}
</style></head><body>
<div class="wrap">
  <div class="boardcol"><div class="evalbar" id="evalbar" title="Model's P(White wins)"><div class="w" id="evalw"></div></div><div id="board"></div></div>
  <div class="side">
    <div><h1>Low-Elo chess bot</h1><div class="muted">Spark MLlib evaluation (<span id="model">…</span>) + alpha-beta search</div></div>
    <div class="status" id="status">Loading…</div>
    <div class="muted" id="evaltext"></div>
    <div class="row">
      <label>You play <select id="color"><option value="w">White</option><option value="b">Black</option></select></label>
      <label>Depth <select id="depth"><option>1</option><option selected>2</option><option>3</option></select></label>
    </div>
    <div class="row">
      <label>Rating fed to model <select id="elo"><option>800</option><option>1000</option><option selected>1200</option><option>1400</option></select></label>
      <label>Promote to <select id="promo"><option value="q">Queen</option><option value="r">Rook</option><option value="b">Bishop</option><option value="n">Knight</option></select></label>
    </div>
    <div class="row"><button class="primary" id="newgame">New game</button><button id="undo">Undo</button><button id="flip">Flip board</button></div>
    <div id="moves"></div>
    <div class="muted">Click a piece, then a highlighted square. Depth 3 is much stronger but takes a few seconds per move.</div>
  </div>
</div>
<script>
const SYM={k:"♚",q:"♛",r:"♜",b:"♝",n:"♞",p:"♟"};
let st=null, human="w", flipped=false, sel=null, busy=false;
const $=id=>document.getElementById(id);

function parseFen(fen){const b={};const rows=fen.split(" ")[0].split("/");
  rows.forEach((r,i)=>{let f=0;for(const c of r){if(/\d/.test(c))f+=+c;else{b["abcdefgh"[f]+(8-i)]={c:c===c.toUpperCase()?"w":"b",t:c.toLowerCase()};f++;}}});return b;}

function draw(){
  const B=$("board");B.innerHTML="";const pos=parseFen(st.fen);
  const targets={};if(sel)st.legal.filter(u=>u.startsWith(sel)).forEach(u=>targets[u.slice(2,4)]=1);
  for(let i=0;i<64;i++){
    const r=flipped?Math.floor(i/8):7-Math.floor(i/8), f=flipped?7-i%8:i%8, sq="abcdefgh"[f]+(r+1);
    const d=document.createElement("div");d.className="sq "+((r+f)%2?"l":"d");d.dataset.sq=sq;
    if(st.last&&st.last.includes(sq))d.classList.add("last");
    if(st.check===sq)d.classList.add("check");
    if(sel===sq)d.classList.add("sel");
    const p=pos[sq];
    if(targets[sq])d.classList.add(p?"cap":"dot");
    if(p){const s=document.createElement("span");s.className="pc "+p.c;s.textContent=SYM[p.t]+"︎";d.appendChild(s);}
    if(i%8===0){const c=document.createElement("span");c.className="coord r";c.textContent=r+1;d.appendChild(c);}
    if(i>=56){const c=document.createElement("span");c.className="coord f";c.textContent="abcdefgh"[f];d.appendChild(c);}
    d.onclick=()=>click(sq,pos);B.appendChild(d);
  }
  const pw=st.p_white;$("evalw").style.height=(100*pw)+"%";$("evalbar").classList.toggle("flip",flipped);
  $("evaltext").textContent=`Model's P(White wins): ${(100*pw).toFixed(1)}%`;
  $("model").textContent=st.model;
  const M=$("moves");M.innerHTML="";
  for(let i=0;i<st.san.length;i+=2){M.insertAdjacentHTML("beforeend",`<span class="n">${i/2+1}.</span><span>${st.san[i]}</span><span>${st.san[i+1]||""}</span>`);}
  M.scrollTop=M.scrollHeight;
  $("undo").disabled=busy||!st.moves.length;
}

function setStatus(h){$("status").innerHTML=h;}
function statusFromState(extra){
  if(st.over){const you=(st.result==="1-0"&&human==="w")||(st.result==="0-1"&&human==="b");
    const msg=st.result==="1/2-1/2"?"Draw":(you?"You win!":"Bot wins");setStatus(`<b>${msg}</b> (${st.result}, ${st.reason})`);return;}
  setStatus((extra||"")+(st.turn===human?"Your move"+(st.check?" &mdash; you are in check":""):"Bot to move"));
}

async function api(moves,botMove){
  const r=await fetch("/api/state",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({moves,botMove,depth:+$("depth").value,elo:+$("elo").value,margin:0.02})});
  const j=await r.json();if(!j.ok)throw new Error(j.error);return j;}

async function botTurn(){
  if(st.over||st.turn===human)return;
  busy=true;setStatus('<span class="think"></span>Bot is thinking…');draw();
  try{const t=await api(st.moves,true);st=t;statusFromState(`Bot played <b>${t.bot_san}</b> (${t.nodes.toLocaleString()} positions, ${(t.think_ms/1000).toFixed(1)} s)<br>`);}
  catch(e){setStatus("Error: "+e.message);}
  busy=false;draw();}

async function click(sq,pos){
  if(busy||st.over||st.turn!==human)return;
  const p=pos[sq];
  if(sel){
    const cands=st.legal.filter(u=>u.slice(0,4)===sel+sq);
    if(cands.length){const u=cands.length>1?sel+sq+$("promo").value:cands[0];sel=null;
      busy=true;try{st=await api([...st.moves,u],false);}catch(e){setStatus("Error: "+e.message);busy=false;return;}
      busy=false;draw();statusFromState();await botTurn();return;}
  }
  sel=(p&&p.c===human&&sel!==sq)?sq:null;draw();
}

async function newGame(start){
  human=$("color").value;flipped=human==="b";sel=null;
  st=await api(start||[],false);draw();statusFromState();await botTurn();}

// Optional URL parameters, e.g. /?moves=e2e4,e7e5&color=w&depth=2&select=g1 (start from a position, pre-select a piece)
const Q=new URLSearchParams(location.search);
for(const k of ["color","depth","elo"])if(Q.get(k))$(k).value=Q.get(k);

$("newgame").onclick=()=>newGame();
$("flip").onclick=()=>{flipped=!flipped;draw();};
$("undo").onclick=async()=>{if(busy)return;let m=st.moves.slice();
  m.pop();if(m.length&&(m.length%2===0?"w":"b")!==human)m.pop();
  sel=null;st=await api(m,false);draw();statusFromState();await botTurn();};
newGame(Q.get("moves")?Q.get("moves").split(","):[]).then(()=>{if(Q.get("select")){sel=Q.get("select");draw();}});
</script></body></html>
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    a = ap.parse_args()
    MODEL_PATH = os.path.abspath(a.model)
    print(f"model {MODEL_PATH}\nopen http://localhost:{a.port}  (Ctrl+C to stop)")
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()
