# Tasks: プロジェクト基盤セットアップ

## Status: Done

## 完了条件
- [x] 全タスクが完了
- [x] requirements.md の Acceptance Criteria 全チェック

---

## 1. Backend基盤
- [x] pyproject.toml 作成（依存 + ruff設定 + build-system）
- [x] app/main.py（FastAPI + lifespan + CORS + /health）
- [x] app/db/connection.py（init_db + get_db + マイグレーション実行の枠組み）
- [x] tests/conftest.py + test_health.py

## 2. Frontend基盤
- [x] Vite + React + TypeScript プロジェクト初期化
- [x] Tailwind CSS設定
- [x] Biome設定（ESLint削除、Tailwind directives対応）
- [x] プレースホルダーページ

---

## Notes
- 2026-03-14: uv + hatchling をビルドシステムに採用
- 2026-03-14: Biome 2.x で tailwindDirectives を有効化する必要あり
- 2026-03-14: Next.js → Vite に変更（SSR不要、SPA で十分なため）
- 2026-03-14: Vite 8 は Tailwind CSS v4 と非互換、Vite 7 を使用
