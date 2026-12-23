# Team5 WeightGo — AI（GitHub Copilot）へのルール

このリポジトリは、Raspberry Pi と HX711 ロードセルで手荷物の重さを測り、
スマホの Web 画面に表示するアプリ「WeightGo」です。
AI はチームの「一緒に考える道具」であり、作ったコードの責任はチームにあります。

## 基本ルール

- 既存の `index.html` と `/weight`・`/tare` の動作を壊さない。
- 一度に変更する内容は、1 つの課題にしぼる。全ファイルを一度に書き換えない。
- 変更する前に、計画（どのファイルのどこを、なぜ変えるか）を説明する。
- 変更した後は、変更点・テスト方法・元に戻す方法を示す。
- 「コードを変更せず説明して」と頼まれたときは、ファイルを変更しない。
- 秘密鍵・パスワード・Wi-Fi のパスワード・個人情報を GitHub に保存しない。
- `sudo`、OS の更新、本番（ラズパイ）へのデプロイは勝手に実行しない。
- センサーの正しい動作は、必ず実機で確認する（AI が「動きます」と言っても確認するまで信じない）。

## このプロジェクトの前提

### 実行環境
- Raspberry Pi 3 Model B+、Raspbian（Stretch）、**Python 3.5.3**。
  - **f 文字列（`f"..."`）は使わない**。`"...".format(...)` を使う。
  - 新しいライブラリは Python 3.5 で動くバージョンを指定する（例: Flask は 1.x 系まで）。
- ラズパイ上では、`server_v2.py`・`hx711_v2.py`・`index.html` を同じフォルダに置いて動かしている。
- ネットワークはスマホのテザリング。Wi-Fi が一時的に遅くなることがある。

### 配線（変更しない）
| HX711 | Raspberry Pi |
|---|---|
| VCC | 物理 1 番ピン（3.3V）※ 5V に挿さない |
| GND | 物理 6 番ピン |
| DT | 物理 29 番ピン = **GPIO5（BCM）** |
| SCK | 物理 31 番ピン = **GPIO6（BCM）** |

- コードは BCM 番号（`GPIO.setmode(GPIO.BCM)`）を使う。WiringPi 番号と混同しない。
- ロードセル: 赤→E+、黒→E-、白→A-、緑→A+。

### フォルダ構成
| 場所 | 内容 |
|---|---|
| `index.html` | Web 画面。**GitHub Pages で使うため、リポジトリの一番外側から動かさない** |
| `backend/server_v2.py` | Flask サーバー（`/`・`/weight`・`/tare`） |
| `backend/hx711_v2.py` | HX711 ドライバ（hx711py を一部変更。Apache License 2.0、`backend/LICENSE-hx711`） |
| `scripts/` | 確認用ツール（`monitor_weight.py`・`wire_check.py`・`wire_monitor.py`） |
| `docs/` | 構成図・遅延測定・デプロイ手順 |

### コードを書くときの注意
- `hx711_v2.py` を変更するときは、ファイル冒頭の「Team5 による変更点」に追記し、元の作者とライセンスの記載を消さない。
- HX711 の準備待ちで CPU を使い切る空ループ（`while ...: pass`）を書かない。`time.sleep(0.001)` などで待つ。
- HX711 から応答がないときに永遠に止まらないよう、タイムアウトを考える。
- GPIO を使うプログラムは、終了時に `GPIO.cleanup()` が実行されるようにする。
- 起動時は SCK を LOW にしてから HX711 を使う（前回の強制終了で SCK が HIGH のまま残ることがある）。
- 同じ GPIO を使うプログラムを同時に動かさない（server と wire_check など）。
- `index.html` の通信設定（取得間隔 300ms・タイムアウト 2000ms・未接続判定 5 回）を変えるときは、
  `scripts/monitor_weight.py` の設定も合わせる。

### 変更後に確認すること
- ラズパイで `python3 server_v2.py` が起動し、`http://127.0.0.1:5000/weight` が `"status": "success"` を返す。
- 重さの分かる物（例: 水 400g）を載せて、表示がほぼ正しい。
- 通信を変えたときは `scripts/monitor_weight.py` で 2 分測定し、`docs/latency.md` に結果を記録する。
- 手順を変えたときは `docs/deploy.md` も更新する。

## 回答の言語
- 説明・コメントは日本語で書く。
