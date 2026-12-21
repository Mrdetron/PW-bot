import asyncio
import json
import pw_backend

async def main():
    data = json.load(open("session.json"))
    print("Session keys:", list(data.keys()))

asyncio.run(main())
