"""M5 asset inheritance (A-owned).

Called from the continue_as seam in service.py: the successor receives
the deceased's owned homes/cars/possessions at current value WITH their
attached loans/policies (a mortgaged home can sink an heir); rented
tenancies end (free). M2's cash succession is untouched.
"""

from src.game.features.assets.state import ensure


def inherit_assets(env, deceased, successor):
    """Move owned assets (with attached loans/policies) from the
    deceased to the successor; end rented tenancies. Returns the list of
    inherited asset ids (for journaling by the caller)."""
    a = ensure(env)
    dead_id = deceased.person_id
    new_id = successor.person_id
    inherited = []
    moved_loans = set()
    for pool_name in ("homes", "cars", "possessions"):
        for asset_key, record in list(a[pool_name].items()):
            if record.get("office_held"):
                continue  # M12: crown estates transfer with the office
            if record.get("owner_id") != dead_id:
                continue
            if record["status"] == "owned":
                record["owner_id"] = new_id
                inherited.append(record["asset_id"])
                for key in ("mortgage_id", "loan_id"):
                    lid = record.get(key)
                    if lid and lid in a["loans"]:
                        moved_loans.add(lid)
            elif record["status"] == "rented":
                # the tenancy ends (free); a rental is not an asset
                del a[pool_name][asset_key]
    for policy in a["policies"].values():
        if policy.get("owner_id") == dead_id \
                and policy.get("asset_id") in inherited:
            policy["owner_id"] = new_id
    for lid in moved_loans:
        a["loans"][lid]["owner_id"] = new_id
    for loan in a["loans"].values():
        if loan.get("owner_id") == dead_id and loan["status"] == "active" \
                and loan["loan_id"] not in moved_loans \
                and loan.get("secured_by") is None:
            # unsecured debt dies with the deceased (never inherited)
            loan["owner_id"] = None
    return inherited
