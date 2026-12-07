# 知識モデル仕様

## 理論と実装の境界
Doignon & FalmagneのKSTは、領域Qと可能な習得項目の集合族Kを扱う。知識空間は空集合と全領域を含み、和集合に関して閉じる。学習空間はさらに段階的学習に関する条件を満たす。本実装は有限のDAGに対する下方閉集合（前提をすべて含む状態）に限定する。DAGが正しく構築されていればこの状態族は知識空間かつ学習空間になる。ただし実際の人間の習得状態がそのDAGに従うかは別問題であり、実証が必要。

- Qの要素は単なる語ではなく、達成可能な能力・問題型とする。例：「標準偏差を定義し計算できる」「記憶の検索失敗と保持失敗を実験例で区別できる」。
- 確定したAND前提のみ `requires` に入れる。矢印の向きは前提→後続。習得の推論は後続→前提だが、観察の代用としない。
- 代替前提（OR）、複数能力の組合せ、循環的理解、推奨順序は `relations` に置き、当面の計算モデルに入れない。必要なら外部KSTエンジンを明示的に導入し別モデルを検証する。
- 分類・関連・対立・引用は前提ではない。哲学の特定の立場への賛同を習得条件としない。学説を理解・批判できることを到達目標にする。

## JSON契約
例はすべて `assets/` にある。スクリプトは `validate` で以下を検査し、誤り（exit 1）と警告（exit 0、`--strict` で exit 1）を分けて報告する。

### model.json
- 最上位：`domain`、`version`（文字列）、`items`（配列）、任意の `relations`、`migrations`。
- `items[]`：`id`（安定した文字列）・`title`・`objective` は必須。`requires` は**確定した** AND 前提の ID 配列。`sources` は出典 ID 配列。任意で `type`,`level`,`chapter`。
- `items[].evidence[]`：`requires` の各前提に1件ずつ置く。`id`（前提ID）、`reason`、`sources`、`confidence`（`high`|`medium`|`low`）。`requires` にない ID への evidence は誤り。evidence のない前提、confidence の欠落、low の確定前提は警告。low なら `relations` の仮説に移すことを検討する。
- `relations[]`：`from`、`to`、`kind`、`status`、`reason`、`sources`、任意で `confidence`。
  - `kind`：`prerequisite`（未確定の前提）、`or_prerequisite`（`from` を2つ以上の ID 配列にし、いずれか1つが前提）、`recommended_order`、`part_of`、`instance_of`、`related`、`contrast`、`analogy`、`cites`。
  - `status`：`confirmed`、`hypothesis`、`rejected`（既定は confirmed）。`rejected` は検討して棄却した関係の記録として残す。
  - 確定した前提は `requires` に置き、`kind: prerequisite, status: confirmed` は誤りとする。計算モデル（`next`, `states`）は `requires` だけを使い、`relations` は使わない。
  - 自分自身への関係と未知の kind・status は誤り。
- `migrations[]`：`from_version`、`to_version`、`reason`、`map`（旧ID → 新ID | `null`（廃止） | `{"to": 新ID|null, "reassess": true}`（意味が変わったので mastered を review に戻す））。map にない ID は同じ ID のまま引き継ぐ。人が読む説明は `revisions.md` にも書く。

### sources.json
`{"sources": [...]}`。各出典：`id`、`citation`（書誌）、`url`（または DOI、無ければ null）、`type`（textbook, syllabus, review, primary, handbook など）、`access`、`scope`（実際に読んだ範囲）、`checked`（確認日）、`notes`。
- `access`：`read_full`（本文を読了）、`read_partial`、`abstract_only`、`toc_only`（目次だけ）、`unavailable`。
- `--sources` を付けると、モデル中の未知の出典 ID は誤り、`toc_only`/`unavailable` の出典を前提・関係の根拠に使っている箇所は警告になる。

### learner.json
`model_version` と `states`（ID → 状態）。状態は文字列（`unknown`|`learning`|`mastered`|`review`）か `{"state": ..., "evidence": [評価ID...], "updated": 日時}`。未記載は unknown。mastered は直接の評価証拠に基づく暫定判定であり、依存関係から推定してはならない。evidence のない mastered は警告する（自己申告だけの状態）。`history` には移行前の状態を残す（`migrate` が追記する）。

### assessment.jsonl
1行1記録の追記専用。既存の行は書き換えない（訂正は新しい行で行う）。各行：`id`、`time`（ISO 8601）、`model_version`、`item`、`task_type`（自己説明、再現、適用、新規例の判定、誤りの発見、比較など）、`prompt`、`response_summary`、`rubric`、`score`、`result`（`correct`|`partial`|`incorrect`|`no_answer`）、`rationale`、`evaluator`。`no_answer` は不合格ではない。個人情報は最小限にし、回答全文が必要なら別ファイルを参照する。`--log` を付けると、learner が存在しない評価 ID を参照していれば誤りになる。

### 版の移行
モデルの版を上げたら `migrations` に対応表を追加し、`python scripts/space.py migrate model.json learner.json > learner.new.json` を実行する。ログを確認してから置き換える。旧 learner.json は `history` に残る。統合された項目は弱い方の状態を取り、評価証拠は合算する。対応表が欠けていれば失敗する（推測で移行しない）。

## 次の候補の決定
M=mastered の集合。全前提がMにある未習得項目をfrontierとする。Mが下方閉でないなら矛盾を報告し、その項目と依存する項目を候補判定の根拠にしない。reviewの項目は優先再診断の候補。未知の前提を一つずつ診断し、証拠を得て更新する。すべての状態を列挙する必要はなく、任意の独立したn項目は2^n状態になる。小規模な例だけ `states` で列挙して構造を確認する。

## 評価の実務
1. 対象項目の到達目標を明示し、独立課題を原則2種類以上設計する。難易度・形式は分野に合わせる。
2. 答えを先に提示しない。説明、適用、新規例、誤りの発見などを使う。採点ルーブリックで部分理解を記す。
3. 誤答をただちに知識欠如と断定しない。ケアレスミス、言語、問題文の曖昧さを確認。
4. 保持・転移を後日確認し、必要ならreviewに戻す。固定の正答率は実証された基準がない限り便宜的なものと明記。
5. 知識構造と評価結果の矛盾はモデル修正または再評価で解決する。証拠を消さない。

## 参考文献
- Doignon, J.-P. & Falmagne, J.-C. (2015), Knowledge Spaces and Learning Spaces, https://arxiv.org/abs/1511.06757
- Falmagne, J.-C. & Doignon, J.-P. (2011), Learning Spaces, https://doi.org/10.1007/978-3-642-01039-2
- Vanderbilt Data Science Institute, Knowledge Spaces (実装例), https://github.com/vanderbilt-data-science/knowledge-spaces
