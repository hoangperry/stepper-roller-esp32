"""Driver động cơ bước A4988/DRV8825 (STEP/DIR) cho MicroPython — dùng RMT.

Xung STEP tạo bằng peripheral **RMT** của ESP32 (phần cứng, nhịp tuyệt đối,
không jitter/GC). Train xung chạy ở chế độ loop vô hạn; ramp gia/giảm tốc
thực hiện bằng cách đổi tần số train theo từng nấc. rotate() là coroutine
nên web server vẫn được phục vụ, và dừng được giữa chừng qua `should_stop`.
"""

import asyncio
import time
from machine import Pin
from esp32 import RMT

_RAMP_SEGMENTS = 20      # số nấc đổi tần số cho mỗi pha tăng/giảm tốc
_STOP_SLICE_S = 0.05     # lát ngủ để kịp phản hồi lệnh Stop
_CLOCK_DIV = 80          # 80MHz / 80 = 1 tick mỗi micro-giây
_MAX_TICKS = 32767       # giới hạn thời lượng mỗi entry RMT (15-bit)
_MIN_HALF_US = 2         # nửa chu kỳ tối thiểu (DRV8825 cần >= 1.9us)


def _scurve_vel(v_min, span, k, n):
    """Vận tốc theo đường cong S (smoothstep): jerk = 0 ở hai đầu → êm hơn
    ramp tuyến tính, giảm rung lúc khởi động/đổi chiều."""
    x = k / n
    return v_min + span * x * x * (3 - 2 * x)


class Stepper:
    """Điều khiển một động cơ bước qua driver STEP/DIR (A4988/DRV8825)."""

    def __init__(self, step_pin, dir_pin, enable_pin=None,
                 steps_per_rev=200, invert_enable=True, rmt_channel=0):
        self._step_num = step_pin
        self._step = Pin(step_pin, Pin.OUT, value=0)
        self._dir = Pin(dir_pin, Pin.OUT, value=0)
        self._enable = Pin(enable_pin, Pin.OUT) if enable_pin is not None else None
        self._invert_enable = invert_enable
        self.steps_per_rev = steps_per_rev
        self._chan = rmt_channel
        self._rmt = None
        self.enable()

    def enable(self):
        if self._enable is not None:
            self._enable.value(0 if self._invert_enable else 1)

    def disable(self):
        if self._enable is not None:
            self._enable.value(1 if self._invert_enable else 0)

    def _half_us(self, freq):
        """Nửa chu kỳ (us = tick) ứng với tần số step `freq` (Hz), đã giới hạn."""
        half = int(500000 / freq)
        if half < _MIN_HALF_US:
            half = _MIN_HALF_US
        elif half > _MAX_TICKS:
            half = _MAX_TICKS
        return half

    def _train(self, freq):
        """Bật train xung vô hạn ở tần số `freq` (Hz) qua RMT phần cứng."""
        half = self._half_us(freq)
        rmt = self._rmt
        rmt.loop(False)            # dừng train cũ
        try:
            rmt.wait_done()
        except Exception:
            pass
        rmt.loop(True)             # bật chế độ lặp rồi nạp 1 chu kỳ
        rmt.write_pulses((half, half), 1)

    def _stop_train(self):
        rmt = self._rmt
        if rmt is None:
            return
        try:
            rmt.loop(False)
            rmt.wait_done()
        except Exception:
            pass

    async def _segment(self, freq, n_steps, should_stop):
        """Chạy ~n_steps xung ở tần số freq; trả True nếu bị yêu cầu dừng."""
        if n_steps <= 0 or freq <= 0:
            return False
        self._train(freq)
        dur = n_steps / freq
        slept = 0.0
        while slept < dur:
            if should_stop and should_stop():
                return True
            s = _STOP_SLICE_S if (dur - slept) > _STOP_SLICE_S else (dur - slept)
            await asyncio.sleep(s)
            slept += s
        return False

    async def rotate(self, revolutions, rpm, clockwise=True,
                     accel_frac=0.15, start_rpm=None, should_stop=None):
        """Quay `revolutions` vòng @ `rpm`, ramp gia/giảm tốc hình thang."""
        self._dir.value(1 if clockwise else 0)
        time.sleep_us(5)  # DIR ổn định trước xung đầu tiên

        total = int(abs(revolutions) * self.steps_per_rev)
        if total <= 0:
            return

        v_max = rpm / 60 * self.steps_per_rev
        v_min = (start_rpm if start_rpm else rpm * 0.25) / 60 * self.steps_per_rev
        if v_min < 1:
            v_min = 1
        if v_min > v_max:
            v_min = v_max

        n_ramp = int(total * accel_frac)
        if n_ramp * 2 > total:
            n_ramp = total // 2
        seg = n_ramp // _RAMP_SEGMENTS
        cruise = total - 2 * seg * _RAMP_SEGMENTS
        span = v_max - v_min

        self._rmt = RMT(self._chan, pin=Pin(self._step_num), clock_div=_CLOCK_DIV)
        try:
            if seg:  # --- Tăng tốc ---
                for k in range(1, _RAMP_SEGMENTS + 1):
                    if await self._segment(_scurve_vel(v_min, span, k, _RAMP_SEGMENTS), seg, should_stop):
                        return
            if await self._segment(v_max, cruise, should_stop):  # --- Chạy đều ---
                return
            if seg:  # --- Giảm tốc ---
                for k in range(_RAMP_SEGMENTS - 1, -1, -1):
                    if await self._segment(_scurve_vel(v_min, span, k, _RAMP_SEGMENTS), seg, should_stop):
                        return
        finally:
            self._stop_train()
            try:
                self._rmt.deinit()
            except Exception:
                pass
            self._rmt = None
            self._step = Pin(self._step_num, Pin.OUT, value=0)  # giữ chân LOW
