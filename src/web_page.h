#pragma once
#include <Arduino.h>

// Trang điều khiển — phục vụ tại "/"
const char INDEX_HTML[] PROGMEM = R"HTML(<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stepper Roller</title>
<style>
  :root{--bg:#0f1115;--card:#181b22;--line:#262b36;--txt:#e6e9ef;--mut:#8a93a6;--acc:#5ad1a0;--warn:#ff6b6b}
  *{box-sizing:border-box}
  body{margin:0;font-family:ui-monospace,Menlo,Consolas,monospace;background:var(--bg);color:var(--txt);
       display:flex;min-height:100vh;align-items:center;justify-content:center;padding:18px}
  .card{width:100%;max-width:440px;background:var(--card);border:1px solid var(--line);
        border-radius:16px;padding:24px;box-shadow:0 20px 60px rgba(0,0,0,.45)}
  h1{margin:0 0 2px;font-size:18px;letter-spacing:.5px}
  .sub{color:var(--mut);font-size:12px;margin-bottom:18px}
  label{display:block;font-size:12px;color:var(--mut);margin:12px 0 6px}
  input,select{width:100%;padding:10px 12px;background:#11141a;border:1px solid var(--line);
               color:var(--txt);border-radius:10px;font-size:14px;font-family:inherit}
  .row{display:flex;gap:12px}.row>div{flex:1}
  .chk{display:flex;align-items:center;gap:8px;margin-top:14px;font-size:13px}.chk input{width:auto}
  .btns{display:flex;gap:12px;margin-top:20px}
  button{flex:1;padding:13px;border:0;border-radius:10px;font-size:14px;font-weight:600;cursor:pointer;font-family:inherit}
  button:active{transform:translateY(1px)}
  .run{background:var(--acc);color:#06231a}.stop{background:#241318;color:var(--warn);border:1px solid var(--warn)}
  .status{margin-top:18px;padding:12px 14px;background:#11141a;border:1px solid var(--line);border-radius:10px;font-size:13px}
  .dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--mut);margin-right:8px}
  .dot.on{background:var(--acc);box-shadow:0 0 8px var(--acc)}
  .hint{color:var(--mut);font-size:11px;margin-top:6px;line-height:1.5}
</style>
</head>
<body>
  <div class="card">
    <h1>Stepper Roller</h1>
    <div class="sub">ESP32-S3 · DRV8825 · FastAccelStepper</div>

    <div class="row">
      <div><label>Tốc độ (RPM)</label><input id="rpm" type="number" value="60" min="1" step="1"></div>
      <div><label>Số vòng</label><input id="rev" type="number" value="10" min="1" step="1"></div>
    </div>
    <div class="row">
      <div><label>Gia tốc (step/s²)</label><input id="accel" type="number" value="6000" min="100" step="100"></div>
      <div>
        <label>Vi bước (khớp DIP!)</label>
        <select id="spr">
          <option value="200">Full · DIP tắt hết</option>
          <option value="400">1/2 · DIP MS1 ON</option>
          <option value="800">1/4 · DIP MS2 ON</option>
          <option value="1600" selected>1/8 · DIP MS1+MS2 ON</option>
          <option value="3200">1/16 · DIP MS3 ON</option>
        </select>
      </div>
    </div>
    <label>Chiều (khi không lặp)</label>
    <select id="dir"><option value="cw">Thuận (CW)</option><option value="ccw">Nghịch (CCW)</option></select>
    <div class="chk"><input id="loop" type="checkbox" checked><label style="margin:0">Lặp + tự đổi chiều</label></div>

    <div class="btns">
      <button class="run" onclick="run()">▶ Chạy</button>
      <button class="stop" onclick="stop()">■ Dừng</button>
    </div>

    <div class="status"><span id="dot" class="dot"></span><span id="msg">san sang</span></div>
    <div class="hint">⚠️ Ô "Vi bước" PHẢI gạt DIP đúng như ghi — nếu lệch, RPM thực sẽ sai (motor quay nhanh/chậm hơn). Microstep (1/8) chạy êm hơn full step nhiều.</div>
  </div>
<script>
function v(id){return document.getElementById(id).value}
function run(){
  var q="/run?rpm="+v("rpm")+"&rev="+v("rev")+"&accel="+v("accel")+"&spr="+v("spr")
        +"&dir="+v("dir")+"&loop="+(document.getElementById("loop").checked?1:0);
  fetch(q);
}
function stop(){ fetch("/stop"); }
async function poll(){
  try{
    var s=await (await fetch("/status")).json();
    document.getElementById("msg").textContent=s.msg+" · "+s.hz+" step/s";
    document.getElementById("dot").className="dot"+(s.running?" on":"");
  }catch(e){}
}
setInterval(poll,800); poll();
</script>
</body>
</html>)HTML";
