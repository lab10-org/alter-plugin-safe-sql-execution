from . import schemas
from .tools.execute import execute


def register(ctx):
    ctx.register_tool(
        name="execute",
        toolset="safe-sql-execution",
        schema=schemas.EXECUTE,
        handler=execute,
    )
