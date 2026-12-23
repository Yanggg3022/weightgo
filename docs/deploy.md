# 更新（デプロイ）と復旧の手順（deploy）

STEP 10「手動デプロイ」の手順です。ラズパイで動いているプログラムを、安全に新しい版へ更新し、問題があれば元に戻すための手順をまとめます。

## 前提

| 項目 | 内容 |
|---|---|
| ラズパイの実行フォルダ | `~/デスクトップ/hx711py-master/hx711py-master/` |
| 必要なファイル | `server_v2.py`・`hx711_v2.py`・`index.html`（同じフォルダに置く） |
| ラズパイの IP | `hostname -I` で確認（例: `192.168.12.185`） |
| 接続 | PC とラズパイを同じ Wi-Fi（テザリング）に接続 |

## 1. 更新の前に（バックアップ）

### 1-1. いま動いている版を記録する

GitHub のリポジトリの画面で、今の main の **commit ID**（例: `238d172`）をメモしておく。

### 1-2. ラズパイの現在のファイルをバックアップする

```bash
cd ~/デスクトップ/hx711py-master/hx711py-master
D=$(date +%Y%m%d_%H%M)                      # 例: 20261223_1500
mkdir -p backup/$D
cp server_v2.py hx711_v2.py index.html backup/$D/
ls backup/
```

## 2. 新しいファイルをテストする

1. 変更したファイルを、まず PC 上で確認する（変更点を説明できること）。
2. 可能なら、本番とは別のフォルダにコピーして動かし、問題がないか確認する。
3. 先生（または他のメンバー）に確認してもらってから本番へ反映する。

## 3. 本番へ反映する

### 3-1. PC からラズパイへファイルを送る（PowerShell）

```powershell
scp "送るファイル1" "送るファイル2" pi@192.168.12.185:~/
```

例：

```powershell
scp "D:\system development\hx711py-master\Claude outputs\server_v2.py" "D:\system development\hx711py-master\Claude outputs\hx711_v2.py" pi@192.168.12.185:~/
```

### 3-2. ラズパイで実行フォルダへ移す

```bash
mv ~/server_v2.py ~/hx711_v2.py ~/デスクトップ/hx711py-master/hx711py-master/
```

### 3-3. server を再起動する

1. server を動かしているターミナルで **Ctrl + C**（GPIO が正しく解放される）
2. ほかに Python のプロセスが残っていないか確認する

   ```bash
   ps aux | grep python
   ```

   残っていたら `kill PID番号`（止まらなければ `kill -9 PID番号`）。
3. **何も載せない状態で** server を起動する

   ```bash
   cd ~/デスクトップ/hx711py-master/hx711py-master
   python3 server_v2.py
   ```

   `[INFO] ゼロ点調整完了` と表示されれば起動成功。

※ `index.html` だけを更新した場合は、server の再起動は不要。ブラウザで再読み込みする（古いページが表示される場合は URL の後ろに `?v=2` を付ける）。

## 4. 動作確認

| 確認すること | 方法 | 正常な状態 |
|---|---|---|
| server が動いている | ラズパイで `http://127.0.0.1:5000/weight` | `"status": "success"` |
| 他の端末から見える | PC・スマホで `http://ラズパイのIP:5000/` | 画面に「Raspberry Pi 接続中」 |
| 重量が正しい | 重さの分かる物（例: 水 400g）を載せる | 表示がほぼ同じ重さ |
| 通信が安定している | `monitor_weight.py` を 2 分動かす | タイムアウト・センサー異常がほぼ 0 |

## 5. 問題があったときに元へ戻す（復旧）

### 5-1. バックアップから戻す

```bash
cd ~/デスクトップ/hx711py-master/hx711py-master
ls backup/                                   # 戻したい日時のフォルダを確認
cp backup/20261223_1500/* ./                 # 例：12/23 15:00 の版に戻す
```

その後、「3-3. server を再起動する」と同じ手順で再起動し、「4. 動作確認」をする。

### 5-2. GitHub の過去の版から戻す

1. GitHub のリポジトリで「History」（または commit 一覧）を開く。
2. 1-1 でメモした commit ID の版を開き、必要なファイルをダウンロードする。
3. 3-1〜3-3 と同じ手順でラズパイへ送り、再起動する。

## 6. GitHub Pages（index.html）の更新

1. ラズパイで新しい `index.html` の動作を確認してから更新する。
2. GitHub で「Add file」→「Upload files」→ `index.html` をアップロード（同じ名前のファイルは上書きされる）。
3. 新しいブランチを作って Pull Request を出し、確認後に main へ取り込む。
4. 1〜2 分後に `https://yanggg3022.github.io/weightgo/` に反映される。

## 7. よくあるトラブル

| 症状 | 原因と対処 |
|---|---|
| `RuntimeWarning: This channel is already in use` | 前回の強制終了で GPIO が解放されていないだけ。動作には影響しない |
| server が起動途中で止まり、CPU が 100% | HX711 から応答がない。前回の強制終了で SCK が HIGH のまま、または配線（VCC・GND・DT・SCK）の問題。ラズパイを再起動するか、`server_v2.py`（起動時に SCK を LOW にする版）を使う |
| 画面が「センサー異常」 | HX711 の応答が止まっている。`wire_monitor.py` で配線を確認 |
| 画面が「未接続」 | 通信の失敗。`monitor_weight.py` でネットワークかセンサーかを切り分ける |
| 重量が 0 のまま、`raw_grams` がマイナス | 向きが逆。`REFERENCE_UNIT` をマイナスにするか、A+ と A- を入れ替える |
| `SyntaxError`（`f"..."` の行） | ラズパイは Python 3.5。f 文字列を使わない版（server_v2.py）を使う |
