#!/usr/bin/env python3
import argparse
import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def search_arxiv(query: str, max_results: int = 5, categories: list[str] | None = None) -> None:
    server_params = StdioServerParameters(
        command="python",
        args=["-m", "arxiv_mcp_server"],
        env=None,
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            for tool in tools.tools:
                print("#"*20)
                print(tool.name)
                print(tool.description)
            # print(tools)
            tool_names = [tool.name for tool in tools.tools]
            search_tool_name = "search_papers" if "search_papers" in tool_names else "search"
            if search_tool_name not in tool_names:
                print("The ArXiv MCP server did not expose a search tool.")
                print("Available tools:", tool_names)
                return

            args = {"query": query, "max_results": max_results}
            if categories:
                args["categories"] = categories

            result = await session.call_tool(search_tool_name, args)
            content = result.content
            if not content:
                print("No results returned.")
                return

            for item in content:
                if hasattr(item, "text"):
                    payload = item.text
                else:
                    payload = str(item)

                try:
                    parsed = json.loads(payload)
                    papers = parsed.get("papers", [])
                    if not papers:
                        print("No papers found.")
                        return

                    for paper in papers[:max_results]:
                        print(f"- {paper.get('title', 'Untitled')}")
                        print(f"  Authors: {', '.join(paper.get('authors', [])) or 'N/A'}")
                        print(f"  Published: {paper.get('published', 'N/A')}")
                        print(f"  URL: {paper.get('url', 'N/A')}")
                        print()
                    return
                except json.JSONDecodeError:
                    print(payload)
                    return


def main() -> None:
    parser = argparse.ArgumentParser(description="Search ArXiv papers from the terminal using an MCP server")
    parser.add_argument("query", help="Search query, for example: 'machine learning'")
    parser.add_argument("--max-results", type=int, default=5, help="Number of papers to return")
    parser.add_argument("--category", action="append", default=None, help="ArXiv category, for example: cs.AI")
    args = parser.parse_args()

    if not args.query.strip():
        parser.error("query cannot be empty")

    asyncio.run(search_arxiv(args.query, max_results=args.max_results, categories=args.category))


if __name__ == "__main__":
    sys.exit(main())
