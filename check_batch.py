import json
import asyncio
import httpx

BASE = "https://api.penpencil.co"
SLUG = "upsc-ncert-foundation--hinglish--888340"

with open("session.json") as f:
    sessions = json.load(f)

token = next(iter(sessions.values()))

async def main():
    headers = {
        "Authorization": f"Bearer {token}",
        "client-type": "MOBILE"
    }

    async with httpx.AsyncClient(timeout=30) as client:
        url = f"{BASE}/v3/batches/{SLUG}/details"
        r = await client.get(url, headers=headers)
        r.raise_for_status()

        data = r.json()["data"]

        print("\nBATCH:", data.get("name"))
        print("\nSUBJECTS:")

        for subject in data.get("subjects", []):
            print(json.dumps(subject, indent=2))

asyncio.run(main())
