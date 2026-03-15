# Requirements: プロジェクト基盤セットアップ

## Overview

開発を開始するための基盤を整備する。Python/Node環境、DB初期化、Backend/Frontendの空アプリが起動できる状態にする。

## User Stories

- As a developer, I want to run `uvicorn app.main:app --reload` and get a running FastAPI server so that I can start implementing features
- As a developer, I want to run `npm run dev` and get a running Vite dev server so that I can start building the UI
- As a developer, I want the SQLite database to be auto-initialized on first startup so that I don't need manual setup steps

## Functional Requirements

### Backend起動

WHEN the developer runs `uvicorn app.main:app --reload` from `backend/`, the system SHALL start a FastAPI server on port 8000 with a health check endpoint `GET /health` returning `{"status": "ok"}`.

### Frontend起動

WHEN the developer runs `npm run dev` from `frontend/`, the system SHALL start a Vite dev server with a placeholder page.

### DB接続基盤

WHEN the FastAPI server starts, the system SHALL initialize the DB connection infrastructure (`~/.task-manager/` directory creation, aiosqlite接続管理, マイグレーション実行の枠組み). Actual table schemas are defined in Phase 1.

### 開発ツール

The project SHALL have ruff (format + lint) configured for Python and Biome configured for TypeScript.

## Acceptance Criteria

- [ ] `cd backend && uvicorn app.main:app --reload` でサーバー起動、`GET /health` が200を返す
- [ ] `cd frontend && npm run dev` でVite開発サーバーが起動する
- [ ] 初回起動時に `~/.task-manager/db.sqlite` が作成される（テーブルはPhase 1で追加）
- [ ] `cd backend && pytest` が通る（最低限のテスト）
- [ ] ruff check / ruff format --check がクリーン
- [ ] Biome check がクリーン

## Out of Scope

- タスクCRUDのAPI実装（Phase 1）
- CLI実装（Phase 1）
- tmux連携（Phase 2）
