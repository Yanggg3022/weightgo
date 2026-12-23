# -*- coding: utf-8 -*-
"""
配線モニター (wire_monitor.py)

HX711 を読み続け、異常が起きた瞬間にその種類を表示します。
動かしている間に線を 1 本ずつ軽く揺らすと、どの線がゆるいかが分かります。

  異常の種類と、疑わしい場所:
    応答なし   … HX711 からデータが来ない     → ラズパイ側（VCC・GND・DT・SCK）
    すべて 0   … DT が LOW のまま             → ラズパイ側（DT・VCC）
    振り切れ   … 入力が浮いている             → センサー側（A+・A-、または E-）
    急な変化   … 何もしていないのに値が跳ぶ   → 揺らしている線の接触不良

使い方:
  1. server を止める（同じ GPIO を同時に使えないため）
  2. このファイルを hx711_v2.py（または hx711.py）と同じフォルダ、
     または scripts/ に置く（その場合は ../backend/ のドライバを使う）
  3. ターミナルで  python3 wire_monitor.py
  4. 最初の 10 秒は何も触らない（基準値をとる）
  5. 次の順に、1 本ずつ 5 秒くらい軽く揺らす・押さえる:
       ラズパイ側: VCC(黄) → GND(赤) → DT(白) → SCK(紫)
       センサー側: E+(赤) → E-(黒) → A-(白) → A+(緑)
     異常が表示されたら、そのとき揺らしていた線が原因です。
  6. Ctrl + C で終了 → まとめが表示されます
"""

import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# hx711 のドライバを次の順に探す（どちらのフォルダ構成でも動くように）
#   1. このファイルと同じフォルダ（ラズパイで全部を 1 つのフォルダに置いた場合）
#   2. ../backend/           （GitHub の構成: scripts/ と backend/ に分けた場合）
#   3. 1 つ上のフォルダ
DRIVER_DIRS = [
    BASE_DIR,
    os.path.join(BASE_DIR, "..", "backend"),
    os.path.join(BASE_DIR, ".."),
]
for _d in reversed(DRIVER_DIRS):
    _d = os.path.abspath(_d)
    if os.path.isdir(_d) and _d not in sys.path:
        sys.path.insert(0, _d)

import RPi.GPIO as GPIO
try:
    from hx711_v2 import HX711      # CPU 使用率対策版があればそちらを使う
except ImportError:
    from hx711 import HX711

DT_PIN = 5              # DT  → GPIO5（物理29番ピン）
SCK_PIN = 6             # SCK → GPIO6（物理31番ピン）
READY_TIMEOUT = 0.5     # これ以上データが来なければ「応答なし」（10Hz なら通常 0.1 秒）
SATURATION = 8000000    # これ以上は「振り切れ」
JUMP = 5000             # 何もしていないときに、これ以上跳んだら「急な変化」（約 50g）
BASELINE_SEC = 10       # 最初に基準値をとる秒数
STATUS_EVERY = 1.0      # 状態を表示する間隔（秒）

ADVICE = {
    "応答なし": "ラズパイ側（VCC黄・GND赤・DT白・SCK紫）がゆるい／外れている",
    "すべて0": "ラズパイ側（DT白・VCC黄）がゆるい／外れている",
    "振り切れ": "センサー側（A+緑・A-白、または E-黒）が外れている",
    "急な変化": "そのとき揺らしていた線の接触不良（センサー側に多い）",
}


def now():
    return time.strftime("%H:%M:%S")


def wake_hx711():
    """SCK を LOW にして HX711 を起こす"""
    GPIO.output(SCK_PIN, False)
    time.sleep(0.1)


def wait_ready(hx, timeout=READY_TIMEOUT):
    start = time.time()
    while not hx.is_ready():
        if time.time() - start > timeout:
            return False
        time.sleep(0.001)
    return True


def main():
    GPIO.setwarnings(False)
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(SCK_PIN, GPIO.OUT, initial=GPIO.LOW)
    GPIO.setup(DT_PIN, GPIO.IN)
    time.sleep(0.5)

    # HX711() の作成は応答がないと止まってしまうので、先に確認する
    start = time.time()
    while GPIO.input(DT_PIN) == 1:
        if time.time() - start > 2.0:
            print("× HX711 から応答がありません。")
            print("  → " + ADVICE["応答なし"])
            print("    電源を切ってから差し直してください。")
            return
        time.sleep(0.001)

    hx = HX711(DT_PIN, SCK_PIN)
    hx.set_reading_format("MSB", "MSB")
    hx.reset()

    print("=" * 60)
    print(" 配線モニター（Ctrl + C で終了）")
    print("=" * 60)
    print("最初の {0} 秒は何も触らないでください（基準値をとります）...".format(BASELINE_SEC))

    counts = dict((k, 0) for k in ADVICE)
    recent = []
    baseline = None
    baseline_values = []
    zero_run = 0
    last_event = None
    t_start = time.time()
    last_status = time.time()
    reads = 0

    try:
        while True:
            # ---- 1 回読む ----
            if not wait_ready(hx):
                event, value = "応答なし", None
                wake_hx711()
            else:
                value = hx.read_long()
                reads += 1
                event = None
                if value == 0:
                    zero_run += 1
                    if zero_run >= 5:
                        event = "すべて0"
                else:
                    zero_run = 0
                if event is None and abs(value) >= SATURATION:
                    event = "振り切れ"

            # ---- 基準値 ----
            if baseline is None:
                if value is not None and event is None:
                    baseline_values.append(value)
                if time.time() - t_start >= BASELINE_SEC:
                    if baseline_values:
                        baseline_values.sort()
                        baseline = baseline_values[len(baseline_values) // 2]
                        spread = baseline_values[-1] - baseline_values[0]
                        print("基準値: {0}（ばらつき {1}）".format(baseline, spread))
                        if spread > JUMP:
                            print("  ※ 触っていないのに値が大きくばらついています。どこかの接触が不安定です。")
                    else:
                        baseline = 0
                        print("基準値がとれませんでした（最初から異常が続いています）。")
                    print("\n線を 1 本ずつ軽く揺らしてください。")
                    print("ラズパイ側: VCC(黄) → GND(赤) → DT(白) → SCK(紫)")
                    print("センサー側: E+(赤) → E-(黒) → A-(白) → A+(緑)\n")
            elif event is None and value is not None:
                recent.append(value)
                recent = recent[-5:]
                med = sorted(recent)[len(recent) // 2]
                if abs(med - baseline) > JUMP:
                    event = "急な変化"

            # ---- 異常を表示（同じ異常が続く間は 1 回だけ）----
            if event and event != last_event:
                counts[event] += 1
                print("{0}  ★ {1}  (値: {2})  → {3}".format(
                    now(), event, value, ADVICE[event]))
            elif event is None and last_event is not None:
                print("{0}  ○ 正常に戻りました (値: {1})".format(now(), value))
                if last_event == "急な変化":
                    recent = []
            last_event = event

            # ---- 状態表示 ----
            if baseline is not None and time.time() - last_status >= STATUS_EVERY and value is not None:
                print("{0}  値 {1:>9}   基準との差 {2:>9}".format(
                    now(), value, value - baseline), end="\r")
                last_status = time.time()

    except KeyboardInterrupt:
        pass
    finally:
        GPIO.cleanup()

    # ---------- まとめ ----------
    print("\n\n" + "=" * 60)
    print(" まとめ（{0:.0f} 秒・{1} 回読み取り）".format(time.time() - t_start, reads))
    print("=" * 60)
    found = False
    for k in ADVICE:
        if counts[k]:
            found = True
        print("  {0:<6}: {1:>3} 回   {2}".format(k, counts[k], ADVICE[k] if counts[k] else ""))
    print("")
    if not found:
        print("■ 異常は検出されませんでした。配線は安定しています。")
        print("  画面が「未接続」になるなら、ネットワーク側を monitor_weight.py で確認してください。")
    else:
        print("■ ★ が出たときに揺らしていた線を、差し直すか、はんだ付けしてください。")


if __name__ == "__main__":
    main()
