"""tsugite CLIのエントリポイント。

Typerアプリにサブコマンド（new, list, status, dispatch, attach, finish）を登録する。
"""

import typer

from cli.commands.attach import attach
from cli.commands.dispatch import dispatch
from cli.commands.finish import finish
from cli.commands.list import list_tasks
from cli.commands.new import new
from cli.commands.status import status

app = typer.Typer(name="task")
app.command()(new)
app.command(name="list")(list_tasks)
app.command()(status)
app.command()(dispatch)
app.command()(attach)
app.command()(finish)

if __name__ == "__main__":
    app()
