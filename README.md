# 教科書 → 知識空間 → 教科書

## 導入
ZIPを展開し、`textbook-knowledge-space/` フォルダをAgent Skills対応エージェントが指定するスキルディレクトリへ配置する。Codex / Claude Code等の具体的な配置先・呼出方法はバージョンと設定に従う。対応していないチャットでは SKILL.md と references/ の文書を添付・指示として利用できるが、ファイル永続化やスクリプト実行は環境依存。

## 使用例
- 「このスキルで西洋哲学史を基礎から大学院への準備水準まで体系的に学びたい。既存の教科書・大学のシラバス・原典を調査して設計して」
- 「次の章を教科書水準で生成。要約で済ませないで」
- 「今の習得状態を診断して、次に学ぶべき候補を選んで」
- 「この本を資料に追加し、学習モデルと関係する章を改訂して」

外部スキルのインストールは必須ではない。独自の運用仕様とPythonの構造検証ツールを同梱。ウェブアクセスと資料の入手可能性に依存する。学習効果の実証検証、すべてのKST数学モデルへの対応、各エージェントの実環境における動作検証は行っていない。

## ローカル検証（Python 3.9+）
```sh
python scripts/space.py validate assets/model.example.json \
  --sources assets/sources.example.json \
  --learner assets/learner.example.json \
  --log assets/assessment.example.jsonl
python scripts/space.py next assets/model.example.json assets/learner.example.json
python scripts/space.py states assets/model.example.json
python scripts/space.py migrate assets/model.example.json assets/learner.v0.9.example.json
```
架空の動作例は4項目で、6つの前提閉状態がある。Aを習得したときの候補はBとC。`migrate` の例では、旧版の B0 が B に改称され到達目標が変わったため mastered が review に戻り、廃止された X は履歴にだけ残る。誤りは exit 1、警告は exit 0（`--strict` で exit 1）。実際の分野では出典と到達目標を設計し、学習者の直接の評価証拠を蓄積する。
