# WeightGo システム構成（architecture）

Team5 / 重量計測アプリ「WeightGo」の構成をまとめたものです。

## 全体の流れ

```mermaid
flowchart LR
    LC["ロードセル<br>（20kg）"] -->|E+ E- A+ A-| HX["HX711<br>（24bit A/D 変換）"]
    HX -->|DT / SCK| PI["Raspberry Pi 3B+<br>backend/server_v2.py"]
    PI -->|HTTP :5000<br>Wi-Fi（テザリング）| PH["スマホ・PC<br>ブラウザ（index.html）"]
    GH["GitHub Pages<br>index.html"] -.->|「Raspberry Pi に接続」<br>でページ移動| PI
```

| 段階 | 役割 |
|---|---|
| ロードセル | 重さでわずかに変形し、その変化を mV 単位の電圧として出す |
| HX711 | 微小な電圧を 24bit のデジタル値に変換する（10Hz = 1 秒に 10 回） |
| Raspberry Pi（server_v2.py） | HX711 の値を読み、グラムに換算し、Web API と画面を配信する |
| ブラウザ（index.html） | 0.3 秒ごとに `/weight` を取得し、重量・航空会社の制限・超過料金を表示する |
| GitHub Pages | 固定 URL の入口。デモモードと、ラズパイのページへ移動するボタンがある |

## 配線

### ロードセル → HX711

| ロードセルの線 | HX711 の端子 |
|---|---|
| 赤 | E+ |
| 黒 | E- |
| 白 | A- |
| 緑 | A+ |

※ 押したときに値がマイナスになる場合は、白と緑を入れ替えるか、`REFERENCE_UNIT` をマイナスにする。

### HX711 → Raspberry Pi

| HX711 | Raspberry Pi（物理ピン番号） | BCM 番号 |
|---|---|---|
| VCC | 1 番（3.3V） | — |
| GND | 6 番（GND） | — |
| DT | 29 番 | GPIO5 |
| SCK | 31 番 | GPIO6 |

※ VCC・GND を 5V のピン（2 番・4 番）に挿さないこと。実際に GND を 5V に挿して HX711 が発熱したことがある。
※ ピン配置図によっては WiringPi 番号（29 番ピン =「GPIO 21」など）で書かれているので注意。

## ソフトウェア

| ファイル | 役割 |
|---|---|
| `index.html` | Web 画面。GitHub Pages とラズパイの両方で同じファイルを使う |
| `backend/server_v2.py` | Flask サーバー。センサーを読み続け、`/`・`/weight`・`/tare` を提供 |
| `backend/hx711_v2.py` | HX711 ドライバ（hx711py の hx711.py を CPU 使用率対策として一部変更） |
| `backend/LICENSE-hx711` | hx711py のライセンス（Apache License 2.0） |
| `scripts/monitor_weight.py` | 通信モニター（ネットワークとセンサーの失敗を切り分ける） |
| `scripts/wire_check.py` | 配線チェック（線を 1 本ずつ外して確認） |
| `scripts/wire_monitor.py` | 配線モニター（線を揺らして接触不良を見つける） |

### Web API（server_v2.py）

| URL | 内容 |
|---|---|
| `GET /` | 画面（index.html） |
| `GET /weight` | 現在の重量（JSON）。例: `{"status": "success", "weight": 0.4, "raw_grams": 400.0, "stable": true, "demo_scale": 1}` |
| `POST /tare` | ゼロ点調整 |

センサーから 5 秒以上データが来ないと、`/weight` は `{"status": "error"}`（HTTP 503）を返し、画面に「センサー異常」と表示される。

### 主な設定値

| 場所 | 設定 | 値 |
|---|---|---|
| server_v2.py | 校正係数 `REFERENCE_UNIT` | 100（400g で約 40000） |
| server_v2.py | 1 回の計量で読む回数 `SAMPLES` | 5 |
| server_v2.py | 0 とみなす範囲 `DEADBAND_G` | ±20g |
| server_v2.py | 安定判定 | 直近 5 回の変動が 30g 以内 |
| index.html | 取得間隔 | 300ms |
| index.html | タイムアウト `REQUEST_TIMEOUT_MS` | 2000ms（800ms から変更） |
| index.html | 「未接続」にする連続失敗回数 | 5 回（3 回から変更） |

## 画面の 2 つのモード

| 開き方 | 動作 |
|---|---|
| `https://yanggg3022.github.io/weightgo/`（GitHub Pages） | 接続画面とデモモード（手入力・スライダー）。HTTPS のページから HTTP のラズパイへは直接通信できないため、ボタンでラズパイのページへ移動する |
| `http://ラズパイのIP:5000/` または `http://miraitoy005.local:5000/` | ラズパイから実際の重量を取得して表示する |

## 実行環境

| 項目 | 内容 |
|---|---|
| 機種 | Raspberry Pi 3 Model B+ |
| OS | Raspbian（Stretch） |
| Python | 3.5.3（f 文字列が使えない） |
| ホスト名 | miraitoy005 |
| ネットワーク | スマホのテザリング（現在 2.4GHz） |
| リモート操作 | SSH・VNC（RealVNC）・SCP |
