"""アプリケーション設定。

環境変数でオーバーライド可能なパス設定を提供する。
テスト時にtmpディレクトリを指定する用途を想定。
"""

import os
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# タスクMDファイルの保存ディレクトリ
TASKS_DIR = Path(
    os.environ.get("TSUGITE_TASKS_DIR", str(_PROJECT_ROOT / "taskbase" / "tasks"))
).expanduser()
# taskbase ルートディレクトリ（タスクMD・プロジェクト定義・DBなどの親）
TASKBASE_DIR = Path(
    os.environ.get("TSUGITE_TASKBASE_DIR", str(_PROJECT_ROOT / "taskbase"))
).expanduser()
