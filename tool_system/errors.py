"""Tool definition and lookup errors."""


class ToolDefinitionError(ValueError):
    pass


class ToolNotFoundError(LookupError):
    pass
