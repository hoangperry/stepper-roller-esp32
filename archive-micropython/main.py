"""Chương trình chính: kết nối WiFi rồi chạy bảng test web điều khiển stepper.

Sau khi boot, mở trình duyệt tới IP in ra ở console để điều khiển động cơ.
Chân (ESP32-S3): STEP=GPIO5, DIR=GPIO6, EN=GPIO7.
"""

import asyncio
import secrets
from wifi import connect_wifi
import server

STEP_PIN = 5
DIR_PIN = 6
ENABLE_PIN = 7


def main():
    try:
        ip = connect_wifi(secrets.SSID, secrets.PASSWORD)
    except Exception as e:
        print("Loi WiFi:", e)
        return
    print("WiFi OK -> mo trinh duyet: http://%s/" % ip)
    asyncio.run(server.serve(STEP_PIN, DIR_PIN, ENABLE_PIN))


main()
