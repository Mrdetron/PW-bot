import json
import asyncio
import httpx

BASE = "https://api.penpencil.co"
BATCH = "upsc-ncert-foundation--hinglish--888340"
SUBJECT = "polity-829529"

with open("session.json") as f:
    token = next(iter(json.load(f).values()))

async def main():
    headers = {
        "Authorization": f"Bearer {token}",
        "client-type": "MOBILE"
    }

    async with httpx.AsyncClient(timeout=30) as client:
        url = f"{BASE}/v2/batches/{BATCH}/subject/{SUBJECT}/topics"
        r = await client.get(url, params={"page": 1}, headers=headers)

        print("STATUS:", r.status_code)
        print(json.dumps(r.json(), indent=2)[:15000])

asyncio.run(main())
