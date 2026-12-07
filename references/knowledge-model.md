# 知識モデル仕様

## 理論と実装の境界
Doignon & FalmagneのKSTは、領域Qと可能な習得項目の集合族Kを扱う。知識空間は空集合と全領域を含み、和集合に関して閉じる。学習空間はさらに段階的学習に関する条件を満たす。本実装は有限のDAGに対する下方閉集合（前提をすべて含む状態）に限定する。DAGが正しく構築されていればこの状態族は知識空間かつ学習空間になる。ただし実際の人間の習得状態がそのDAGに従うかは別問題であり、実証が必要。

- Qの要素は単なる語ではなく、達成可能な能力・問題型とする。例：「標準偏差を定義し計算できる」「記憶の検索失敗と保持失敗を実験例で区別できる」。
- 確定したAND前提のみ `requires` に入れる。矢印の向きは前提→後続。習得の推論は後続→前提だが、観察の代用としない。
- 代替前提（OR）、複数能力の組合せ、循環的理解、推奨順序は `relations` に置き、当面の計算モデルに入れない。必要なら外部KSTエンジンを明示的に導入し別モデルを検証する。
- 分類・関連・対立・引用は前提ではない。哲学の特定の立場への賛同を習得条件としない。学説を理解・批判できることを到達目標にする。

## JSON契約
`model.json` は `domain`、`version`、`items`（配列）、任意の `relations` を持つ。各項目の `id` は安定した文字列、`title`、`objective` は必須、`requires` は前提ID配列、`sources` は出典ID配列、`evidence` は前提とその理由の配列（`id`,`reason`,`sources`）。任意 `type`,`level`,`chapter`。`relations` は `from`,`to`,`kind`,`reason`,`sources` を持つ。
`learner.json` は `model_version` と `states`（ID→状態）。状態は `unknown`, `learning`, `mastered`, `review` のいずれか。未記載は unknown。mastered は直接の評価証拠に基づく暫定判定であり、依存関係だけで推定してはならない。別途 assessment log に証拠を記録する。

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
