"""Run the official FastMCP server over a local stdio connection."""
import asyncio
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from src.server.tools.math_tool import calculate
from src.server.tools.sql_tool import read_query
from src.server.tools.weather_tool import weather

server = FastMCP("Event Dispatch Tools")

@server.tool()
async def query_database(sql_query: Annotated[str, Field(max_length=3000)]) -> dict:
    """Read one SELECT. Tables: orders(order_id, customer_id, sku, city, quantity,
    value_usd), inventory(sku, city, available_units), customers(customer_id, name).
    Join orders and inventory on both sku and city. Omit the semicolon."""
    return await asyncio.to_thread(read_query, sql_query)

@server.tool()
async def get_current_weather(city: Annotated[str, Field(max_length=65)]) -> dict:
    """Fetch current weather by city, optionally with a full region name."""
    return await weather(city)

@server.tool()
def calculate_expression(expression: Annotated[str, Field(max_length=256)]) -> dict:
    """Calculate numeric expressions with +, -, *, /, %, ** and parentheses."""
    return calculate(expression)

if __name__ == "__main__":
    server.run(transport="stdio")
