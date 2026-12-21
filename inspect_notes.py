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

    url = f"{BASE}/v2/batches/{BATCH}/subject/{SUBJECT}/contents"

    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(
            url,
            params={"contentType": "notes", "tag": TOPIC},
            headers=headers
        )

        print("STATUS:", r.status_code)
        data = r.json()

        for i, item in enumerate(data.get("data", []), 1):
            print(f"\n{i}. {item.get('topic') or item.get('name')}")
            print("ID:", item.get("_id"))
            print("ALL FIELDS:", list(item.keys()))
            print("RECORD:", json.dumps(item, indent=2)[:5000])

        print("\nPAGINATION:", data.get("paginate"))

asyncio.run(main())
