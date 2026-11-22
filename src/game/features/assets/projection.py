"""M5 assets projection (A-owned, additive `_state["assets"]`).

B renders exactly this; net_worth = cash + current value of owned
assets - outstanding loan principal (future interest NOT subtracted).
arrears_months equivalent: arrears derives missed_years per liability
on every projection.
"""

from src.game.features.assets.state import ensure


def _owned(records, owner_id, pool):
    return [r for r in records
            if r.get("owner_id") == owner_id and r["status"] == "owned"]


def assets_view(env):
    a = ensure(env)
    player = env["player"]
    pid = player.person_id
    homes_out = []
    for h in a["homes"].values():
        if h.get("owner_id") != pid:
            continue
        item = {
            "asset_id": h["asset_id"], "label": h["label"],
            "tier": h["tier"], "status": h["status"],
            "current_value": h["current_value"],
            "condition": h["condition"],
            "mortgage_id": h.get("mortgage_id"),
            "tenancy": h.get("tenancy"),
            "payments": None,
        }
        if h["status"] == "owned" and h.get("mortgage_id") in a["loans"]:
            loan = a["loans"][h["mortgage_id"]]
            if loan["status"] == "active":
                item["payments"] = {"per_year": loan["payment_per_year"]}
        elif h["status"] == "rented" and h.get("tenancy"):
            item["payments"] = {"rent_per_year":
                                h["tenancy"]["rent_per_year"]}
        homes_out.append(item)
    cars_out = [{
        "asset_id": c["asset_id"], "label": c["label"],
        "status": c["status"], "current_value": c["current_value"],
        "condition": c["condition"], "age_years": c.get("age_years", 0),
        "loan_id": c.get("loan_id"), "policy_id": c.get("policy_id"),
    } for c in _owned(a["cars"].values(), pid, a["cars"])]
    pos_out = [{
        "asset_id": p["asset_id"], "label": p["label"],
        "category": p.get("category"),
        "status": p["status"], "current_value": p["current_value"],
        "condition": p.get("condition"),
    } for p in _owned(a["possessions"].values(), pid, a["possessions"])]
    loans_out = []
    arrears = []
    for loan in a["loans"].values():
        if loan.get("owner_id") != pid:
            continue
        item = {
            "loan_id": loan["loan_id"], "kind": loan["kind"],
            "principal_remaining": loan["principal_remaining"],
            "payment_per_year": loan["payment_per_year"],
            "missed_years": loan["missed_years"],
            "status": loan["status"],
            "secured_by": loan.get("secured_by"),
        }
        loans_out.append(item)
        if loan["status"] == "active" and loan["missed_years"] > 0:
            arrears.append({
                "loan_id": loan["loan_id"],
                "missed_years": loan["missed_years"],
                "amount_due": loan["payment_per_year"],
            })
    policies_out = [{
        "policy_id": p["policy_id"], "kind": p["kind"],
        "asset_id": p["asset_id"],
        "premium_per_year": p["premium_per_year"],
        "since_turn": p["since_turn"],
    } for p in a["policies"].values() if p.get("owner_id") == pid]
    asset_value = sum(h["current_value"] for h in homes_out
                      if h["status"] == "owned")
    asset_value += sum(c["current_value"] for c in cars_out)
    asset_value += sum(p["current_value"] for p in pos_out)
    debt = sum(l["principal_remaining"] for l in loans_out
               if l["status"] == "active")
    return {
        "net_worth": player.money + asset_value - debt,
        "homes": homes_out,
        "cars": cars_out,
        "possessions": pos_out,
        "loans": loans_out,
        "policies": policies_out,
        "arrears": arrears,
    }
