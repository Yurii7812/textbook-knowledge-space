# 評価

- `<case>/`：出力品質のテストケース（`prompt.md`、`case.yaml`、`graders/`、必要に応じ `files/` と `place-files.sh`）。skill-creator のケース形式。
- `trigger-evals.json`：説明文の発火精度用のクエリ（should_trigger true 9件／false 11件）。false は近接領域の紛らわしい依頼を中心にしている。

実行方法：skill-creator スキルに「このスキルの evals を回して」と頼む。Claude Code があれば、スキルのディレクトリで `claude plugin eval . --allow-tools Write,Edit,Bash,WebSearch,WebFetch` も使える（実際のモデル実行で課金される）。
フィクスチャ（記述統計）の資料は評価用の架空のもので、実在の書籍ではない。
