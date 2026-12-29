import asyncio
from dotenv import load_dotenv
from claude_agent_sdk import query, ClaudeAgentOptions

load_dotenv()


async def main():
    async for message in query(
        prompt="Say hello and confirm that you are working.",
        options=ClaudeAgentOptions(
            max_turns=1,
        ),
    ):
        print(message)


if __name__ == "__main__":
    asyncio.run(main())