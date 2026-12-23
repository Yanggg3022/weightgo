# -*- coding: utf-8 -*-
"""
WeightGo サーバー（Raspberry Pi 用）

example.py をベースに、HX711 の計量結果を Web API で返すようにしたものです。

  ブラウザ（Raspberry Pi 上）
      http://127.0.0.1:5000/        … 画面（index.html）
      http://127.0.0.1:5000/weight  … 現在の重量（JSON）
      http://127.0.0.1:5000/tare    … ゼロ点調整（POST）

使い方:
  1. このファイル・index.html・hx711_v2.py を同じフォルダに置く
  2. Flask をインストール（Python 3.5 の場合: sudo apt install python3-flask）
  3. 何も載せない状態で、ターミナルから  python3 server_v2.py  を実行
     （デモ倍率を使う場合: python3 server_v2.py --demo 10）
  4. ブラウザで http://127.0.0.1:5000（他の端末からは http://ラズパイのIP:5000）を開く
  5. 止めるときはターミナルで Ctrl + C（GPIO が正しく解放される）

変更履歴:
  v2: Python 3.5 対応（f文字列を使わない）、IPv4/IPv6 両方で待ち受け、
      HX711 ドライバを hx711_v2.py（CPU 使用率対策版）に変更、
      起動時に SCK を LOW にして HX711 を確実に起こす（前回の強制終了対策）
"""

import argparse
import os
import sys
import threading
import time
from collections import deque

# 同じフォルダの hx711_v2.py を読み込む
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

import RPi.GPIO as GPIO
from hx711_v2 import HX711
from flask import Flask, jsonify, request, send_from_directory

# ---------------- 設定 ----------------
DT_PIN = 5              # DT  → GPIO5（物理29番ピン）
SCK_PIN = 6             # SCK → GPIO6（物理31番ピン）
REFERENCE_UNIT = 100    # 校正係数：400g で約 40000 → 40000 / 400 = 100
SAMPLES = 5             # 1回の計量で読む回数（example.py と同じ）
DEADBAND_G = 20         # ±20g 以内のふらつきは 0 として扱う
STABLE_WINDOW = 5       # 直近何回分で安定判定するか
STABLE_RANGE_G = 30     # その範囲内の変動が 30g 以内なら「安定」
STALE_SEC = 5           # この秒数以上更新がなければセンサー異常とみなす

# ---------------- 共有データ ----------------
state_lock = threading.Lock()
state = {
    "grams": 0.0,          # 平滑化後の重量（g）
    "stable": False,
    "updated": 0.0,        # 最終更新時刻
    "error": None,
}
recent = deque(maxlen=STABLE_WINDOW)
tare_request = threading.Event()
tare_done = threading.Event()
stop_event = threading.Event()

# 前回の強制終了で SCK が HIGH のまま残っていると、HX711 が休止状態のままになり
# HX711() の作成で止まってしまう。先に SCK を LOW にして HX711 を起こしておく。
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
GPIO.setup(SCK_PIN, GPIO.OUT, initial=GPIO.LOW)
time.sleep(0.5)

hx = HX711(DT_PIN, SCK_PIN)


def setup_sensor():
    """example.py と同じ初期化処理"""
    hx.set_reading_format("MSB", "MSB")
    hx.set_reference_unit(REFERENCE_UNIT)
    hx.reset()
    hx.tare()


def median3(values):
    """直近3回の中央値（突発的な異常値を除くため）"""
    last = list(values)[-3:]
    return sorted(last)[len(last) // 2]


def sensor_loop():
    """バックグラウンドで計量を続けるスレッド"""
    while not stop_event.is_set():
        try:
            # ゼロ点調整の要求があればここで実行（GPIO の同時アクセスを避けるため）
            if tare_request.is_set():
                hx.tare()
                recent.clear()
                tare_request.clear()
                tare_done.set()

            val = hx.get_weight(SAMPLES)   # 単位：g
            recent.append(val)

            grams = median3(recent)
            if abs(grams) < DEADBAND_G:
                grams = 0.0

            stable = (len(recent) == recent.maxlen and
                      max(recent) - min(recent) <= STABLE_RANGE_G)

            with state_lock:
                state["grams"] = grams
                state["stable"] = stable
                state["updated"] = time.time()
                state["error"] = None

            hx.power_down()
            hx.power_up()
            time.sleep(0.05)

        except Exception as e:  # センサー読み取り失敗時も止まらないように
            with state_lock:
                state["error"] = str(e)
            time.sleep(0.5)


# ---------------- Web サーバー ----------------
app = Flask(__name__)
demo_scale = 1


@app.after_request
def add_cors_headers(resp):
    # index.html をファイルとして直接開いた場合でも通信できるようにする
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return resp


@app.route("/")
def index():
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/weight")
def weight():
    with state_lock:
        grams = state["grams"]
        stable = state["stable"]
        updated = state["updated"]
        error = state["error"]

    if error or time.time() - updated > STALE_SEC:
        return jsonify({
            "status": "error",
            "message": error or "センサーからの応答がありません",
        }), 503

    kg = max(grams, 0.0) / 1000.0 * demo_scale
    return jsonify({
        "status": "success",
        "weight": round(kg, 2),      # 画面表示用（kg、デモ倍率適用後）
        "raw_grams": round(grams, 1),  # 実際の重量（g）
        "stable": stable,
        "demo_scale": demo_scale,
    })


@app.route("/tare", methods=["POST", "OPTIONS"])
def tare():
    if request.method == "OPTIONS":
        return "", 204
    tare_done.clear()
    tare_request.set()
    ok = tare_done.wait(timeout=15)
    if ok:
        return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "ゼロ点調整がタイムアウトしました"}), 504


def main():
    global demo_scale
    parser = argparse.ArgumentParser(description="WeightGo HX711 server")
    parser.add_argument("--demo", type=float, default=1,
                        help="デモ倍率（例: 10 なら 1kg を 10kg として表示）")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    demo_scale = args.demo

    print("[INFO] ゼロ点調整中です。何も載せないでください...")
    setup_sensor()
    print("[INFO] ゼロ点調整完了")
    if demo_scale != 1:
        print("[INFO] デモモード：表示倍率 ×{:g}".format(demo_scale))

    threading.Thread(target=sensor_loop, daemon=True).start()
    print("[INFO] ブラウザで http://127.0.0.1:{} を開いてください".format(args.port))

    try:
        try:
            # IPv4 と IPv6 の両方で待ち受ける
            # （パソコンによっては miraitoy005.local が IPv6 アドレスに解決されるため）
            app.run(host="::", port=args.port, threaded=True)
        except OSError:
            # IPv6 が使えない環境では IPv4 のみで待ち受ける
            app.run(host="0.0.0.0", port=args.port, threaded=True)
    finally:
        stop_event.set()
        GPIO.cleanup()
        print("Bye!")


if __name__ == "__main__":
    main()
