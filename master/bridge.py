"""Shared resolver for the two independent data importers."""
from collections import defaultdict
from pathlib import Path

from .catalog import combo, key, read, is_cjk

ROOT = Path(__file__).resolve().parent


class LegacyDrugs:
    """Resolve only if the destination module has exactly one existing record."""
    def __init__(self, module, ids, directory=ROOT / "dist"):
        self.legacy = defaultdict(set)
        data = read(directory / "drugs.json", {})
        self.index = data.get("keys", {})
        self.aliases = data.get("aliases", {})
        self.maps = read(directory / "crosswalk.json", {})
        self.mids = self.maps.get(module, {})
        for i in ids:
            if self.mids.get(i):
                self.legacy[self.mids[i]].add(i)

    def resolve(self, name, company=None):
        if not name or combo(name):
            return set()
        row = self.index.get(key(name), {})
        eligible = [mid for mid in row.get("ids", []) if not row["scopes"].get(mid)
                    or company in row["scopes"][mid]]
        if len(eligible) != 1:
            return set()
        return self.legacy.get(eligible[0], set())

    def names(self, did):
        return [n for n in self.aliases.get(self.mids.get(did), []) if self.resolve(n) == {did}]


def connect_catalyst(data, catalog):
    """Attach checked product IDs to the generated snapshot, never to the raw source."""
    for did, d in data["drugs"].items():
        mid = catalog.maps["catalyst_drugs"].get(did)
        d["mid"] = mid
        if mid:
            d["aliases"] = [a["text"] for a in catalog.names_for(mid)]
    for t in data["tickers"]:
        t["mid"] = catalog.maps["catalyst_companies"].get(t["id"])
        for a in t.get("assets") or []:
            d = data["drugs"].get(a["id"]) or {}
            a["mid"] = d.get("mid")
            a["al"] = list(dict.fromkeys(d.get("aliases", []) + (a.get("al") or [])))
        for x in t.get("xa") or []:
            prg = catalog.maps["assets"].get(x["id"])
            x["program"] = prg
            x["mid"] = catalog.maps["pyramid_drugs"].get(x.get("drug"))
        prod = (data["fin"].get(t["id"]) or {}).get("prod") or {}
        for it in prod.get("items", []):
            s = catalog.sales.get(str(t.get("dash")) + "/" + it["m"]) if prod["axis"] == "product" else None
            it["mid"] = s["sub"] if s and s["product"] else None
            it["product"] = s["product"] if s else None
            if it["product"]:
                for a in catalog.names_for(it["mid"], it["product"]):
                    if a["type"] == "brand" and is_cjk(a["text"]):
                        it["n"] = a["text"]
                        break
    for e in data["events"]:
        e["mid"] = catalog.maps["catalyst_drugs"].get(e.get("drug"))
        if not e.get("drug"):
            e["mid"] = catalog.matcher.resolve(e.get("dn") or "")["id"]
            eid = catalog.eids.get(e["mid"], "")
            if eid[5:] in data["drugs"]:
                e["drug"] = eid[5:]
        e["trialMid"] = catalog.maps["catalyst_trials"].get(e.get("trial"))
