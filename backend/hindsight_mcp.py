
import asyncio
from mcp.server.fastmcp import FastMCP
from band_memory import retrieve_memory

mcp = FastMCP("IncidentMind Hindsight")


@mcp.tool()
async def search_incident_memory(query: str) -> dict:
    """Retrieve historical incident evidence from Hindsight."""

    try:
        result = await asyncio.to_thread(
            retrieve_memory, query
        )
        return result

    except Exception as exc:
        return {
            "provider": "Hindsight",
            "status": "failed",
            "error_type": type(exc).__name__
        }


if __name__ == "__main__":
    mcp.run(transport="stdio")

