"""Avisa Bing/Yandex (IndexNow) das páginas atualizadas. Google não usa IndexNow: depende do sitemap."""
import json, os, urllib.request
from build import BASE, INDEXNOW
urls = json.load(open(os.path.join(os.path.dirname(__file__), "..", "saida", "urls.json")))
corpo = json.dumps({"host": "arthcarvalho-blip.github.io", "key": INDEXNOW, "keyLocation": f"{BASE}/{INDEXNOW}.txt", "urlList": urls[:10000]}).encode()
r = urllib.request.urlopen(urllib.request.Request("https://api.indexnow.org/indexnow", data=corpo, headers={"Content-Type": "application/json; charset=utf-8"}), timeout=30)
print("IndexNow", r.status, len(urls), "urls")
