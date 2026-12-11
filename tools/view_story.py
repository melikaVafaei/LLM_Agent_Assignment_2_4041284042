"""Open an output JSON as a readable RTL page.  Usage: python tools/view_story.py out.json"""
import html, json, sys, webbrowser
from pathlib import Path

data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
paras = "".join(f"<p>{html.escape(p)}</p>" for p in data["story"].split("\n\n"))
page = f"""<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">
<body style="font-family:Tahoma,sans-serif;max-width:720px;margin:40px auto;line-height:2.1;font-size:19px">
<h1>{html.escape(data['title'])}</h1>{paras}<hr>
<p><b>پیام:</b> {html.escape(data['moral'])}<br><b>بازه سنی:</b> {data['age_range']}
<br><b>تعداد کلمات:</b> {len(data['story'].split())}</p></body></html>"""
out = Path(sys.argv[1]).with_suffix(".html")
out.write_text(page, encoding="utf-8")
webbrowser.open(out.resolve().as_uri())
