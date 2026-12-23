# -*- coding: utf-8 -*-
"""
通信モニター (monitor_weight.py)

server_v2.py の /weight に、Web 画面と同じ間隔（0.3 秒ごと・タイムアウト 2 秒）で
問い合わせ続け、失敗の種類を数えます。
「未接続」になる原因が ネットワーク なのか センサー（配線）なのか を切り分けるためのものです。

  ・タイムアウト / 接続エラー が多い  → ネットワーク（Wi-Fi）か、ラズパイの処理が重い
  ・センサー異常（status: error）が多い → HX711 や配線の問題（wire_monitor.py で調べる）

使い方（Python 3 が入っていれば PC でもラズパイでも動きます）:
  python3 monitor_weight.py                                  # ラズパイ上で（127.0.0.1）
  python  monitor_weight.py http://192.168.12.185:5000/weight  # PC から
  止めるときは Ctrl + C → 最後にまとめが表示されます

  ※ PC とラズパイの両方で同時に動かすと比較できます。
     ラズパイ上（127.0.0.1）は正常で、PC だけ失敗する → Wi-Fi の問題。
"""

import json
import socket
import sys
import time
import urllib.error
import urllib.request

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000/weight"
INTERVAL = 0.3          # 画面と同じ取得間隔
TIMEOUT = 2.0           # 画面と同じタイムアウト（index.html の REQUEST_TIMEOUT_MS = 2000 に合わせる）
SLOW_MS = 300           # これより遅い応答を「遅い」として数える
REPORT_EVERY = 5.0      # まとめを表示する間隔（秒）

KINDS = ["OK", "遅い(OK)", "センサー異常", "タイムアウト", "接続エラー", "その他エラー"]


def now():
    return time.strftime("%H:%M:%S")


def check_once():
    """1 回問い合わせて (種類, 応答時間ms, 詳細) を返す"""
    start = time.time()
    try:
        with urllib.request.urlopen(URL, timeout=TIMEOUT) as resp:
            body = resp.read().decode("utf-8")
        ms = (time.time() - start) * 1000
        data = json.loads(body)
        if data.get("status") == "success":
            kind = "遅い(OK)" if ms > SLOW_MS else "OK"
            return kind, ms, "raw_grams={0}".format(data.get("raw_grams"))
        return "センサー異常", ms, data.get("message", "")
    except urllib.error.HTTPError as e:
        ms = (time.time() - start) * 1000
        try:
            data = json.loads(e.read().decode("utf-8"))
            return "センサー異常", ms, data.get("message", "HTTP {0}".format(e.code))
        except Exception:
            return "その他エラー", ms, "HTTP {0}".format(e.code)
    except (socket.timeout, TimeoutError):
        return "タイムアウト", (time.time() - start) * 1000, ""
    except urllib.error.URLError as e:
        ms = (time.time() - start) * 1000
        if isinstance(e.reason, socket.timeout):
            return "タイムアウト", ms, ""
        return "接続エラー", ms, str(e.reason)
    except Exception as e:
        return "その他エラー", (time.time() - start) * 1000, str(e)


def main():
    print("通信モニター開始: " + URL)
    print("（{0} 秒ごとにまとめを表示 / Ctrl + C で終了）\n".format(int(REPORT_EVERY)))

    total = dict((k, 0) for k in KINDS)
    period = dict((k, 0) for k in KINDS)
    ok_times = []
    period_times = []
    last_kind = None
    last_report = time.time()
    started = time.time()

    try:
        while True:
            kind, ms, detail = check_once()
            total[kind] += 1
            period[kind] += 1
            if kind in ("OK", "遅い(OK)"):
                ok_times.append(ms)
                period_times.append(ms)

            # 状態が変わったときだけ 1 行表示
            if kind != last_kind and not (kind in ("OK", "遅い(OK)") and last_kind in ("OK", "遅い(OK)")):
                print("{0}  → {1}  ({2:.0f} ms) {3}".format(now(), kind, ms, detail))
                last_kind = kind

            if time.time() - last_report >= REPORT_EVERY:
                fails = sum(period[k] for k in KINDS[2:])
                avg = sum(period_times) / len(period_times) if period_times else 0
                mx = max(period_times) if period_times else 0
                print("{0}  [直近{1:.0f}秒] 成功 {2}  失敗 {3}  平均 {4:.0f} ms  最大 {5:.0f} ms".format(
                    now(), REPORT_EVERY, period["OK"] + period["遅い(OK)"], fails, avg, mx))
                period = dict((k, 0) for k in KINDS)
                period_times = []
                last_report = time.time()

            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        pass

    # ---------- まとめ ----------
    n = sum(total.values())
    print("\n" + "=" * 52)
    print(" まとめ（{0:.0f} 秒間・{1} 回）".format(time.time() - started, n))
    print("=" * 52)
    for k in KINDS:
        print("  {0:<10}: {1:>5} 回".format(k, total[k]))
    if ok_times:
        ok_times.sort()
        print("  応答時間: 平均 {0:.0f} ms / 中央値 {1:.0f} ms / 最大 {2:.0f} ms".format(
            sum(ok_times) / len(ok_times), ok_times[len(ok_times) // 2], ok_times[-1]))

    net = total["タイムアウト"] + total["接続エラー"]
    sensor = total["センサー異常"]
    print("")
    if n == 0:
        print("■ 判定できるデータがありません。")
    elif net == 0 and sensor == 0:
        print("■ 失敗はありませんでした。")
        if total["遅い(OK)"] > n * 0.1:
            print("  ただし応答が遅いことがあります（Wi-Fi やラズパイの負荷）。")
    elif net >= sensor:
        print("■ 主な原因は ネットワーク か ラズパイの負荷 です（センサーの配線ではない可能性が高い）。")
        print("  ・ラズパイ上で 127.0.0.1 に対しても実行し、そちらが正常なら Wi-Fi の問題")
        print("  ・ラズパイの Wi-Fi 省電力を切る: sudo iw dev wlan0 set power_save off")
        print("  ・VNC を閉じる、テザリングの接続台数を減らす、スマホを近づける")
        print("  ・ps aux | grep python で CPU 使用率が高いプロセスがないか確認")
    else:
        print("■ 主な原因は センサー（HX711・配線）です。")
        print("  → server を止めて wire_monitor.py を実行し、線を 1 本ずつ揺らして確認してください。")


if __name__ == "__main__":
    main()
