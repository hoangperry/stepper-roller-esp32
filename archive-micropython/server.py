"""Web server async cho bảng test động cơ bước.

Phục vụ 1 trang điều khiển + các endpoint:
  GET /            -> trang HTML
  GET /run?...     -> bắt đầu một lượt chạy (nền)
  GET /stop        -> yêu cầu dừng
  GET /status      -> JSON trạng thái hiện tại
"""

import asyncio
from stepper import Stepper

motor = None


class _State:
    def __init__(self):
        self.running = False
        self.stop = False
        self.msg = "san sang"


state = _State()


def _parse(path):
    """Tách path -> (route, dict params) từ query string."""
    route, _, query = path.partition("?")
    params = {}
    if query:
        for kv in query.split("&"):
            key, _, val = kv.partition("=")
            params[key] = val
    return route, params


async def _run_job(rpm, rev, cw, spr, loop):
    state.running = True
    state.stop = False
    motor.steps_per_rev = spr
    motor.enable()
    try:
        direction = cw
        while True:
            state.msg = "quay %s ~%g vong @ %g RPM (spr=%d)" % (
                "CW" if direction else "CCW", rev, rpm, spr)
            await motor.rotate(rev, rpm, direction, should_stop=lambda: state.stop)
            if state.stop:
                state.msg = "da dung"
                break
            if not loop:
                state.msg = "xong"
                break
            direction = not direction
            for _ in range(5):           # nghỉ ngắn giữa 2 chiều, vẫn nghe Stop
                if state.stop:
                    break
                await asyncio.sleep(0.1)
            if state.stop:
                state.msg = "da dung"
                break
    finally:
        state.running = False
        state.stop = False
        motor.disable()   # nhả dòng khi nghỉ -> motor mát hơn (mất holding torque)


async def _send(writer, ctype, body, status="200 OK"):
    if isinstance(body, str):
        body = body.encode()
    head = "HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % (
        status, ctype, len(body))
    writer.write(head.encode())
    writer.write(body)
    await writer.drain()


async def _handle(reader, writer):
    try:
        line = await reader.readline()
        if not line:
            return
        try:
            path = line.decode().split(" ")[1]
        except Exception:
            path = "/"
        while True:                      # bỏ qua header còn lại
            h = await reader.readline()
            if h == b"\r\n" or not h:
                break

        route, p = _parse(path)
        if route == "/":
            await _send(writer, "text/html", PAGE)
        elif route == "/run":
            if state.running:
                await _send(writer, "application/json", '{"ok":false,"msg":"dang chay"}')
            else:
                rpm = float(p.get("rpm", "60"))
                rev = float(p.get("rev", "10"))
                cw = p.get("dir", "cw") == "cw"
                spr = int(p.get("spr", "200"))
                loop = p.get("loop", "0") == "1"
                asyncio.create_task(_run_job(rpm, rev, cw, spr, loop))
                await _send(writer, "application/json", '{"ok":true}')
        elif route == "/stop":
            state.stop = True
            await _send(writer, "application/json", '{"ok":true}')
        elif route == "/status":
            body = '{"running":%s,"msg":"%s"}' % (
                "true" if state.running else "false", state.msg)
            await _send(writer, "application/json", body)
        else:
            await _send(writer, "text/plain", "404", status="404 Not Found")
    except Exception as e:
        try:
            await _send(writer, "text/plain", "err: " + str(e))
        except Exception:
            pass
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass


async def serve(step_pin, dir_pin, enable_pin, port=80):
    global motor
    motor = Stepper(step_pin, dir_pin, enable_pin, steps_per_rev=200)
    await asyncio.start_server(_handle, "0.0.0.0", port)
    print("HTTP server dang chay tren cong", port)
    while True:
        await asyncio.sleep(3600)


PAGE = """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stepper Roller - Test</title>
<style>
  :root{--bg:#0f1115;--card:#181b22;--line:#262b36;--txt:#e6e9ef;--mut:#8a93a6;--acc:#5ad1a0;--warn:#ff6b6b}
  *{box-sizing:border-box}
  body{margin:0;font-family:ui-monospace,Menlo,Consolas,monospace;background:var(--bg);color:var(--txt);
       display:flex;min-height:100vh;align-items:center;justify-content:center;padding:20px}
  .card{width:100%;max-width:420px;background:var(--card);border:1px solid var(--line);
        border-radius:16px;padding:24px;box-shadow:0 20px 60px rgba(0,0,0,.45)}
  h1{margin:0 0 4px;font-size:18px;letter-spacing:.5px}
  .sub{color:var(--mut);font-size:12px;margin-bottom:20px}
  label{display:block;font-size:12px;color:var(--mut);margin:14px 0 6px}
  input,select{width:100%;padding:10px 12px;background:#11141a;border:1px solid var(--line);
               color:var(--txt);border-radius:10px;font-size:14px;font-family:inherit}
  .row{display:flex;gap:12px}.row>div{flex:1}
  .chk{display:flex;align-items:center;gap:8px;margin-top:16px;color:var(--txt);font-size:13px}
  .chk input{width:auto}
  .btns{display:flex;gap:12px;margin-top:22px}
  button{flex:1;padding:13px;border:0;border-radius:10px;font-size:14px;font-weight:600;
         cursor:pointer;font-family:inherit;transition:transform .08s ease,filter .15s ease}
  button:active{transform:translateY(1px)}
  .run{background:var(--acc);color:#06231a}.run:hover{filter:brightness(1.08)}
  .stop{background:#241318;color:var(--warn);border:1px solid var(--warn)}.stop:hover{filter:brightness(1.15)}
  .status{margin-top:20px;padding:12px 14px;background:#11141a;border:1px solid var(--line);
          border-radius:10px;font-size:13px}
  .dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--mut);margin-right:8px}
  .dot.on{background:var(--acc);box-shadow:0 0 8px var(--acc)}
</style>
</head>
<body>
  <div class="card">
    <h1>Stepper Roller</h1>
    <div class="sub">DRV8825 · ESP32-S3 · điều khiển qua WiFi</div>

    <div class="row">
      <div><label>Tốc độ (RPM)</label><input id="rpm" type="number" value="120" min="1" step="1"></div>
      <div><label>Số vòng</label><input id="rev" type="number" value="10" min="1" step="1"></div>
    </div>

    <label>Chiều quay</label>
    <select id="dir"><option value="cw">Thuận (CW)</option><option value="ccw">Nghịch (CCW)</option></select>

    <label>Vi bước (phải khớp DIP switch)</label>
    <select id="spr">
      <option value="200" selected>Full step — 200 step/vòng</option>
      <option value="400">1/2 — 400</option>
      <option value="800">1/4 — 800</option>
      <option value="1600">1/8 — 1600</option>
      <option value="3200">1/16 — 3200</option>
    </select>

    <div class="chk"><input id="loop" type="checkbox"><label style="margin:0">Lặp + tự đổi chiều</label></div>

    <div class="btns">
      <button class="run" onclick="run()">▶ Chạy</button>
      <button class="stop" onclick="stop()">■ Dừng</button>
    </div>

    <div class="status"><span id="dot" class="dot"></span><span id="msg">san sang</span></div>
  </div>
<script>
function v(id){return document.getElementById(id).value}
async function run(){
  var q="/run?rpm="+v("rpm")+"&rev="+v("rev")+"&dir="+v("dir")+"&spr="+v("spr")
        +"&loop="+(document.getElementById("loop").checked?1:0);
  await fetch(q);
}
async function stop(){ await fetch("/stop"); }
async function poll(){
  try{
    var r=await fetch("/status"); var s=await r.json();
    document.getElementById("msg").textContent=s.msg;
    document.getElementById("dot").className="dot"+(s.running?" on":"");
  }catch(e){}
}
setInterval(poll,800); poll();
</script>
</body>
</html>"""
