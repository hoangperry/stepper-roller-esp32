"""Kết nối WiFi chế độ STA cho ESP32 (MicroPython)."""

import network
import time


def connect_wifi(ssid, password, timeout_s=20):
    """Kết nối tới `ssid`, trả về địa chỉ IP. Ném OSError nếu quá thời gian."""
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(ssid, password)
        t0 = time.ticks_ms()
        while not wlan.isconnected():
            if time.ticks_diff(time.ticks_ms(), t0) > timeout_s * 1000:
                raise OSError("WiFi timeout: khong ket noi duoc '%s'" % ssid)
            time.sleep_ms(200)
    return wlan.ifconfig()[0]
