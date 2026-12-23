# WeightGo

Raspberry Pi とロードセル（HX711）で手荷物の重さを測り、スマホの Web 画面に表示するアプリです。
航空会社ごとの無料受託手荷物の制限と比べて、残りの重さや重量超過料金の目安を表示します。

Team5 / GitHub × Raspberry Pi × AI 開発

## 画面を開く

| 用途 | URL |
|---|---|
| 入口・デモモード（GitHub Pages） | https://yanggg3022.github.io/weightgo/ |
| 実際の重量（ラズパイと同じ Wi-Fi に接続して） | `http://ラズパイのIP:5000/` または `http://miraitoy005.local:5000/` |

- GitHub Pages のページでは、手入力やスライダーで動作を試せます（デモモード）。
- 「Raspberry Pi に接続」を押すと、ラズパイが配信しているページへ移動し、実際の重量が表示されます。
- iPhone では Safari の「ホーム画面に追加」で、アプリのように使えます。

## 主な機能

- 重量のリアルタイム表示（0.3 秒ごとに更新、計量が安定すると「計量安定」）
- 航空会社の選択（JAL・ANA・春秋航空・ジェットスター・Peach）と、制限までの残り重量
- 制限に近づいたときの警告、超過したときの超過料金の目安
- ゼロ点調整（画面のボタンから）
- 計量履歴の保存（ブラウザに保存）
- デモ倍率（例: 1kg を 10kg として表示）

## フォルダ構成

```
weightgo/
├── index.html                 # Web 画面（GitHub Pages とラズパイで共通）
├── backend/
│   ├── server_v2.py           # Flask サーバー（/、/weight、/tare）
│   ├── hx711_v2.py            # HX711 ドライバ（hx711py を一部変更）
│   └── LICENSE-hx711          # hx711py のライセンス（Apache License 2.0）
├── scripts/
│   ├── monitor_weight.py      # 通信モニター（未接続の原因の切り分け）
│   ├── wire_check.py          # 配線チェック（線を 1 本ずつ外して確認）
│   └── wire_monitor.py        # 配線モニター（線を揺らして接触不良を探す）
├── docs/
│   ├── architecture.md        # システム構成・配線・API
│   ├── latency.md             # 遅延・「未接続」の調査結果
│   └── deploy.md              # 更新と復旧の手順
└── .github/
    └── copilot-instructions.md  # AI（Copilot）向けのチームルール
```

## 必要なもの

### ハードウェア
- Raspberry Pi 3 Model B+
- ロードセル（20kg）
- HX711 モジュール
- ジャンパーワイヤ

### ソフトウェア
- Raspbian（Stretch）、Python 3.5 で動作確認
- Flask
- RPi.GPIO（Raspbian に最初から入っています）

## 配線

| ロードセル | HX711 | | HX711 | Raspberry Pi |
|---|---|---|---|---|
| 赤 | E+ | | VCC | 1 番ピン（3.3V） |
| 黒 | E- | | GND | 6 番ピン（GND） |
| 白 | A- | | DT | 29 番ピン（GPIO5） |
| 緑 | A+ | | SCK | 31 番ピン（GPIO6） |

- **VCC・GND を 5V のピン（2 番・4 番）に挿さないでください**（HX711 が発熱します）。
- ロードセルの線はクリップではなく、はんだ付けなど確実な方法で接続してください。
- 詳しくは [docs/architecture.md](docs/architecture.md) を参照。

## セットアップ（ラズパイ）

```bash
# 1. Flask をインストール（Python 3.5 の場合）
sudo apt update
sudo apt install -y python3-flask

# 2. リポジトリを取得
git clone https://github.com/Yanggg3022/weightgo.git
cd weightgo

# 3. 実行用のフォルダに、必要な 3 つのファイルをまとめる
#    （server_v2.py は同じフォルダの index.html と hx711_v2.py を使うため）
mkdir -p ~/weightgo-run
cp backend/server_v2.py backend/hx711_v2.py index.html ~/weightgo-run/
```

## 起動と停止

```bash
cd ~/weightgo-run
python3 server_v2.py              # 実際の重量を表示
python3 server_v2.py --demo 10    # デモ倍率（1kg を 10kg として表示）
```

- **起動するときは、ロードセルに何も載せないでください**（起動時にゼロ点調整をします）。
- `[INFO] ゼロ点調整完了` と表示されたら、ブラウザで `http://ラズパイのIP:5000/` を開きます。
- ラズパイの IP は `hostname -I` で確認できます。
- **止めるときは Ctrl + C** を押してください（GPIO が正しく解放されます）。

## 校正（重さの係数を合わせる）

1. `server_v2.py` の `REFERENCE_UNIT` を `1` にして起動する。
2. 重さの分かる物（例: 水 400g）を載せ、`http://ラズパイのIP:5000/weight` の `raw_grams` を読む。
3. `REFERENCE_UNIT = raw_grams ÷ 重さ(g)` にする（例: 40000 ÷ 400 = **100**）。
4. 載せると値がマイナスになる場合は、`REFERENCE_UNIT` をマイナスの値にする。

## うまく動かないとき

| 症状 | 確認すること |
|---|---|
| 画面が「未接続」 | `scripts/monitor_weight.py` で、ネットワークの問題かセンサーの問題かを切り分ける |
| 画面が「センサー異常」 | server を止めて `scripts/wire_monitor.py` で配線を確認する |
| 重量が 0 のまま | `/weight` の `raw_grams` がマイナスなら向きが逆（校正の 4 を参照） |
| server が起動途中で止まる | HX711 の配線（特に VCC・DT）を確認し、ラズパイを再起動する |

詳しい手順は [docs/deploy.md](docs/deploy.md)、測定結果は [docs/latency.md](docs/latency.md) を参照してください。

## ライセンス

- `backend/hx711_v2.py` は [hx711py](https://github.com/tatobari/hx711py) の `hx711.py` をもとに変更したもので、Apache License 2.0 に従います（`backend/LICENSE-hx711`）。
