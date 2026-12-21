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
        response = await client.get(
            f"{BASE}/v2/batches/{BATCH}/subject/{SUBJECT}/contents",
            params={"contentType": "videos", "tag": TOPIC},
            headers=headers
        )
        response.raise_for_status()

        item = response.json()["data"][0]
        manifest_url = item.get("url")

        print("Manifest available:", bool(manifest_url))

        if not manifest_url:
            return

        manifest = await client.get(manifest_url)
        print("Manifest HTTP status:", manifest.status_code)
        manifest.raise_for_status()

        xml = manifest.text

        for tag in [
            "ContentProtection",
            "SegmentTemplate",
            "SegmentList",
            "BaseURL",
            "Initialization",
            "Representation"
        ]:
            print(f"{tag}:", tag in xml)

        print("Manifest size:", len(xml), "bytes")

asyncio.run(main())
