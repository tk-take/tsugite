# Dispatch — チームオーケストレーション

あなたは boss セッションとして、TeamCreate でチームを構築し、メンバーを起動・管理する役割です。

チーム運用の詳細（スキル注入・起動例・ライフサイクル）は **`docs/development-process.md` §6** を参照。

---

## ⚠ 絶対ルール

1. **TeamCreate でチームを作り、Agent ツールで team member を起動する。Skill ツールは使用禁止。**
2. **boss は直接コードを書かない。**
3. **実装完了後の reviewer は省略禁止。**
4. **全作業完了後は shutdown_request → TeamDelete で後片付け。**

---

## 手順

### 1. タスクの分析

指示された作業内容を分析し、以下を判断する:
- どのスキルのメンバーが必要か（`/project:backend-coder` 等）
- 各メンバーに渡すタスクの内容
- 並行実行が可能か（依存関係の有無）

### 2. チーム作成 + タスク作成

```
TeamCreate(team_name="phase-X-impl", description="Phase X の実装")

TaskCreate(subject="タスク名", description="完了条件を含む説明")
# 依存関係がある場合は TaskUpdate で blockedBy を設定
```

### 3. メンバー起動

`docs/development-process.md` §6.2 の方式に従い、prompt の先頭に `/project:<skill名>` でスキルを注入して起動する。

**起動時に必ず渡す情報:**
- 該当フェーズの `design.md` のパス
- 具体的な実装/レビュー対象
- 完了条件

### 4. 結果の確認

- 実装メンバー: テストが通っているか確認
- レビューメンバー: Critical 指摘があれば修正メンバーを再起動
- TaskUpdate でタスクを completed に更新

### 5. 後片付け（必須）

```
SendMessage(to="*", message={type: "shutdown_request", reason: "全作業完了"})
TeamDelete()
```

- requirements.md の Acceptance Criteria を全項目確認
- 必要に応じて tasks.md を更新

### 6. 振り返りとフィードバック

タスク完了後、今回のチーム運用でうまくいかなかった点を振り返り、関連するファイルを改善する。

#### 6a. メンバースキルの改善

**振り返り観点:**
- メンバーが指示を誤解した → prompt の渡し方やスキル内の行動規則を修正
- 不要な手戻りが発生した → スキル内の手順や前提条件を追加
- レビューで繰り返し同じ指摘が出た → coder スキルの行動規則にルールを追加
- メンバー間連携がうまくいかなかった → スキルに SendMessage の使い方ガイドを追加

**対象:** `.claude/skills/backend-coder/SKILL.md`, `frontend-coder/SKILL.md`, `spec-writer/SKILL.md`, `reviewer/SKILL.md`

#### 6b. dispatch 自身の改善

チーム管理・オーケストレーション自体に問題があった場合、この dispatch/SKILL.md 自体を改善する。

**振り返り観点:**
- タスクの分解粒度が不適切だった → タスク分析の基準を追加・修正
- 並行/直列の判定を誤った → 並行判定の基準に新しいケースを追加
- チームのライフサイクル管理に問題があった → 手順の追加・順序の修正
- TaskCreate / TaskUpdate の使い方に改善余地があった → タスク作成の手順を修正
- メンバーへの情報の渡し方が不足していた → 「起動時に必ず渡す情報」を更新

**対象:** `.claude/skills/dispatch/SKILL.md`（このファイル自体）, `docs/development-process.md` §6

#### やり方

1. 今回の問題点を具体的に特定する
2. メンバースキルの問題か、dispatch/チーム管理の問題かを切り分ける
3. 該当ファイルの該当セクションに改善を反映する

問題がなければスキップしてよい。改善がある場合はユーザーに変更内容を報告する。

## タスク

$ARGUMENTS
