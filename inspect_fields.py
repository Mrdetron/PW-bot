import json
import asyncio
import httpx

BASE = "https://api.penpencil.co"
BATCH = "upsc-ncert-foundation--hinglish--888340"
SUBJECT = "polity-829529"
TOPIC = "polity-798256"

with open("session.json") as f:
    token = next(iter(json.load(f).values()))

async def main():
    headers = {
        "Authorization": f"Bearer {token}",
        "client-type": "MOBILE"
    }

    async with httpx.AsyncClient(timeout=30) as client:
        url = f"{BASE}/v2/batches/{BATCH}/subject/{SUBJECT}/contents"

        r = await client.get(
            url,
            params={"contentType": "notes", "tag": TOPIC},
            headers=headers
        )

        print("STATUS:", r.status_code)
        data = r.json()

        if "data" not in data:
            print("API RESPONSE:", r.text[:3000])
            return

        if not data["data"]:
            print("No records found.")
            return

        item = data["data"][0]

        print("TOP-LEVEL FIELDS:")
        print(list(item.keys()))

        print("\nFULL FIRST RECORD:")
        print(json.dumps(item, indent=2)[:10000])

asyncio.run(main())
