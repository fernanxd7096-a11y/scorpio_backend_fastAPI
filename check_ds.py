import httpx
r = httpx.get("http://127.0.0.1:8765/api/v1/datasets")
for d in r.json():
    print(f"ID: {d['id']} | {d['filename']} | {d['row_count']} filas")
