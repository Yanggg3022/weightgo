# -*- coding: utf-8 -*-
"""
ロードセル配線チェック (wire_check.py)

HX711 とロードセルをつなぐ 4 本の線（E+ / E- / A+ / A-）のうち、
どれが正しくつながっていないかを、1 本ずつ外して確かめるプログラムです。

HX711 は A+ と A- の電圧の差しか読めないため、線を 1 本ずつ外して
「外す前と外した後で読み取り値が大きく変わるか」で判断します。
  - 大きく変わる   → その線は（外す前）ちゃんとつながっていた
  - ほとんど変わらない → その線は最初からつながっていなかった可能性が高い

使い方:
  1. server.py を止める（同じ GPIO を同時に使えないため）
  2. このファイルを hx711_v2.py（または hx711.py）と同じフォルダ、または scripts/ に置く
     （その場合は ../backend/ のドライバを使う）
  3. python3 wire_check.py （または Thonny で Run）
  4. 画面の指示どおりに線を外す・戻すをして Enter を押す

注意:
  - 外したクリップや線が、ほかのピンや金属に触れないようにしてください。
  - E+ と E- が触れ合うと、センサーの電源がショートします。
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

# ---------------- 設定 ----------------
DT_PIN = 5                    # DT  → GPIO5（物理29番ピン）
SCK_PIN = 6                   # SCK → GPIO6（物理31番ピン）
SAMPLES = 15                  # 1 回の測定で読む回数
PRESS_THRESHOLD = 3000        # 押したときにこれ以上変われば正常（約 30g 以上）
DISCONNECT_THRESHOLD = 20000  # 線を外してこれ以上変われば「その線はつながっていた」
SATURATION = 8000000          # これ以上は振り切れ（入力が浮いている状態）

# (端子名, ロードセルの線の色, 役割)
WIRES = [
    ("E+", "赤", "センサーの電源 +"),
    ("E-", "黒", "センサーの電源 -"),
    ("A+", "緑", "信号 +"),
    ("A-", "白", "信号 -"),
]


def wait_ready(hx, timeout=1.0):
    """HX711 がデータを出すまで待つ（応答がなければ False）"""
    start = time.time()
    while not hx.is_ready():
        if time.time() - start > timeout:
            return False
        time.sleep(0.001)
    return True


def measure(hx, n=SAMPLES):
    """n 回読んで中央値と幅を返す。HX711 が応答しなければ None"""
    values = []
    for _ in range(n):
        if not wait_ready(hx):
            return None
        values.append(hx.read_long())
    values.sort()
    return {
        "median": values[len(values) // 2],
        "spread": values[-1] - values[0],
        "all_zero": all(v == 0 for v in values),
    }


def show(label, m):
    print("  {0}: 中央値 {1:>10}   ばらつき {2:>8}".format(
        label, m["median"], m["spread"]))


def ask(message):
    print("")
    input(">>> " + message + "  （準備ができたら Enter）")


def is_saturated(value):
    return abs(value) >= SATURATION


def main():
    print("=" * 56)
    print(" ロードセル配線チェック")
    print("=" * 56)

    # ---------- 0. ラズパイ ↔ HX711 の通信チェック ----------
    print("\n[0] Raspberry Pi と HX711 の通信を確認します...")

    # hx711.py は HX711() を作るときに応答を待ち続けて止まってしまうため、
    # 先に DT の信号が来るかを自分で確認する
    GPIO.setwarnings(False)
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(SCK_PIN, GPIO.OUT)
    GPIO.output(SCK_PIN, False)   # SCK を LOW にして HX711 を起こす
    GPIO.setup(DT_PIN, GPIO.IN)
    time.sleep(0.5)
    start = time.time()
    while GPIO.input(DT_PIN) == 1:
        if time.time() - start > 2.0:
            print("  × HX711 から応答がありません（DT が HIGH のまま）。")
            print("    → HX711 が動いていないか、Raspberry Pi 側の配線が外れています。")
            print("      電源を切ってから、次の 4 本を両端とも差し直してください:")
            print("      VCC→1番ピン(黄) / GND→6番ピン(赤) / DT→29番ピン(白) / SCK→31番ピン(紫)")
            return
        time.sleep(0.001)

    hx = HX711(DT_PIN, SCK_PIN)
    hx.set_reading_format("MSB", "MSB")
    hx.reset()

    m = measure(hx, 10)
    if m is None:
        print("  × HX711 から応答がありません。")
        print("    → VCC(1番ピン)・GND(6番ピン)・DT(29番ピン) の配線を確認してください。")
        return
    if m["all_zero"]:
        print("  × 読み取り値がすべて 0 です。")
        print("    → HX711 に電源が来ていないか、DT の線が外れています。")
        print("      VCC(1番ピン)・GND(6番ピン)・DT(29番ピン) を確認してください。")
        return
    show("通信OK", m)

    # ---------- 1. 押したときに反応するか ----------
    ask("センサーに何も載せず、触らないでください")
    base = measure(hx)
    show("何も載せない", base)

    ask("センサーの浮いている側を指で強く押したままにしてください")
    pressed = measure(hx)
    show("押したまま  ", pressed)
    delta = pressed["median"] - base["median"]
    print("  → 変化量: {0}".format(delta))

    if abs(delta) >= PRESS_THRESHOLD and not is_saturated(pressed["median"]):
        print("\n◎ 押すとしっかり反応しています。配線は正常です。")
        if delta < 0:
            print("  ※ 押すと値が小さく（マイナス方向に）なります。")
            print("    server.py の REFERENCE_UNIT を -100 にするか、")
            print("    A+（緑）と A-（白）を入れ替えてください。")
        return

    print("\n押してもほとんど反応しません。線を 1 本ずつ確認します。")
    print("（指を離して、何も載せない状態に戻してください）")
    ask("指を離しました")
    base = measure(hx)
    show("基準値", base)

    # ---------- 2. 1 本ずつ外して確認 ----------
    results = []
    for terminal, color, role in WIRES:
        print("\n" + "-" * 56)
        print(" 【{0}】（ロードセルの{1}線・{2}）".format(terminal, color, role))
        ask("HX711 の {0} につないでいる線（またはクリップ）だけを外してください".format(terminal))
        removed = measure(hx)
        if removed is None:
            print("  × HX711 の応答が止まりました。線がほかのピンに触れていないか確認してください。")
            removed_median = base["median"]
        else:
            show("外した状態", removed)
            removed_median = removed["median"]

        change = abs(removed_median - base["median"])
        connected = change >= DISCONNECT_THRESHOLD or is_saturated(removed_median)
        results.append((terminal, color, connected, change))
        if connected:
            print("  → 値が大きく変わりました（変化 {0}）。この線はつながっていました。".format(change))
        else:
            print("  → 値がほとんど変わりません（変化 {0}）。この線はつながっていなかった可能性があります。".format(change))

        ask("{0} の線を元に戻してください（ほかのクリップと触れないように）".format(terminal))
        base = measure(hx) or base

    # ---------- 3. まとめ ----------
    print("\n" + "=" * 56)
    print(" 結果")
    print("=" * 56)
    bad = []
    for terminal, color, connected, change in results:
        mark = "○ つながっている" if connected else "× つながっていない可能性"
        print("  {0:<3}（{1}）: {2}   (変化 {3})".format(terminal, color, mark, change))
        if not connected:
            bad.append(terminal)

    print("")
    if bad:
        print("■ 確認してほしい線: " + "、".join(bad))
        if "E+" in bad or "E-" in bad:
            print("  ・E+/E- がつながっていないと、センサーに電源が届かず、押しても反応しません。")
        if "A+" in bad or "A-" in bad:
            print("  ・A+/A- がつながっていないと、センサーの信号が HX711 に届きません。")
        print("  ・クリップが線のビニール（被覆）だけをはさんでいないか、")
        print("    中の銅線にしっかり触れているかを確認してください。")
    else:
        print("■ 4 本とも電気的にはつながっているようですが、押しても反応しませんでした。")
        print("  考えられる原因:")
        print("  ・A+ と A- のクリップ同士が触れてショートしている")
        print("  ・2 つのクリップがロードセルの同じ線をはさんでいる")
        print("  ・色の対応が違う（E+赤 / E-黒 / A-白 / A+緑 になっているか）")
        print("  ・ロードセルの固定・押し方（片側を固定し、矢印の向きに押す）")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n中断しました。")
    finally:
        GPIO.cleanup()
