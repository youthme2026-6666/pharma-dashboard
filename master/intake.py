"""Check the proposed CSV against previous source identities before UnifiedStore.save.
Never rewrite SEC names, keys, regions, or amounts. New unmatched rows remain searchable.
"""
from pathlib import Path
from agent.core.segment_names import public_en, public_zh
from .catalog import key, read, combo


class Intake:
    def __init__(self, folder):
        folder = Path(folder)
        self.prior = read(folder / "sales.json", {})
        self.drugs = read(folder / "drugs.json", {}).get("keys", {})
        self.maps = read(folder / "crosswalk.json", {})
        self.products = read(folder / "products.json", {})

    def check(self, cid, rows):
        failures, pending = set(), set()
        for r in rows:
            if r["axis"] != "product" or r["value"] in (None, ""):
                continue
            name = public_en(r) or r["member"]
            zh = public_zh(r)
            earlier = self.prior.get(cid + "/" + r["member"], {})
            if [name, zh] in earlier.get("labels", []):
                continue
            sub, product = set(), set()
            blocked = False
            for text in (name, zh):
                if not text:
                    continue
                if combo(text):
                    blocked = True
                    continue
                k = key(text)
                record = self.drugs.get(k, {})
                for mid in record.get("ids", []):
                    companies = record["scopes"].get(mid)
                    if not companies or self.maps.get("dashboard", {}).get(cid) in companies:
                        sub.add(mid)
                product.update(self.products.get(k, []))
            if (len(product) > 1 or len(sub) > 1
                    or (earlier.get("product") and (product != {earlier["product"]} or blocked))
                    or (earlier.get("sub") and earlier["sub"] not in sub)):
                failures.add("%s → %s" % (r["member"], name))
            elif blocked or not product:
                pending.add(name)
        return sorted(failures), sorted(pending)
