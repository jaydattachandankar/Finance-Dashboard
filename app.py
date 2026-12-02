from flask import Flask, render_template, request, jsonify

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify({"status": "online", "service": "FinPulse Applied Finance API"})


# ==================== API 1: COST OF CAPITAL (WACC) ====================
@app.route("/api/wacc", methods=["POST"])
def calculate_wacc():
    data = request.get_json() or {}
    sources = data.get("sources", [])
    tax_rate = float(data.get("tax_rate", 25.0)) / 100.0

    total_capital = sum(float(s.get("amount", 0)) for s in sources)
    if total_capital <= 0:
        return jsonify({"error": "Total capital raised must be greater than zero."}), 400

    wacc = 0.0
    breakdown = []

    for s in sources:
        amt = float(s["amount"])
        cat = s["category"]
        rate_val = float(s["rateVal"])
        price_val = float(s["priceVal"])
        growth = float(s.get("growth", 0))
        redeem = float(s.get("redeem", price_val))
        years = float(s.get("years", 0))

        weight = amt / total_capital

        if cat == "Equity":
            cost = ((rate_val / price_val) * 100.0) + growth
        elif cat == "Preference":
            if years > 0:
                num = rate_val + ((redeem - price_val) / years)
                den = (redeem + price_val) / 2.0
                cost = (num / den) * 100.0
            else:
                cost = (rate_val / price_val) * 100.0
        elif cat == "Debt":
            after_tax_int = rate_val * (1.0 - tax_rate)
            if years > 0:
                num = after_tax_int + ((redeem - price_val) / years)
                den = (redeem + price_val) / 2.0
                cost = (num / den) * 100.0
            else:
                cost = (after_tax_int / price_val) * 100.0
        else:
            return jsonify({"error": f"Invalid classification: {cat}"}), 400

        weighted_cost = weight * cost
        wacc += weighted_cost

        breakdown.append({
            "name": s["name"],
            "category": cat,
            "amount": amt,
            "weight_pct": round(weight * 100.0, 2),
            "after_tax_cost_pct": round(cost, 2),
            "weighted_cost_pct": round(weighted_cost, 2),
        })

    return jsonify({
        "total_capital": round(total_capital, 2),
        "wacc_pct": round(wacc, 2),
        "breakdown": breakdown,
    })


# ==================== API 2: CAPITAL BUDGETING ====================
def compute_irr(cf0: float, flows: list[float]):
    low, high = -0.5, 5.0

    def npv_at(r: float) -> float:
        return -cf0 + sum(cf / ((1.0 + r) ** (t + 1)) for t, cf in enumerate(flows))

    if npv_at(low) * npv_at(high) > 0:
        return None

    for _ in range(80):
        mid = (low + high) / 2.0
        if npv_at(mid) > 0:
            low = mid
        else:
            high = mid

    return round(((low + high) / 2.0) * 100.0, 2)


@app.route("/api/capital-budgeting", methods=["POST"])
def calculate_capital_budgeting():
    data = request.get_json() or {}
    cf0 = float(data.get("initial_investment", 0))
    rate = float(data.get("discount_rate", 0)) / 100.0
    salvage = float(data.get("salvage_value", 0))
    raw_flows = [float(x) for x in data.get("cash_flows", [])]

    if cf0 <= 0 or not raw_flows:
        return jsonify({"error": "Initial investment and cash flows are required."}), 400

    n = len(raw_flows)
    flows = raw_flows.copy()
    flows[-1] += salvage

    pv_sum = 0.0
    cum_cf = -cf0
    cum_pv = -cf0
    payback = None
    disc_payback = None
    schedule = []

    for idx, cf in enumerate(flows):
        t = idx + 1
        pv_factor = 1.0 / ((1.0 + rate) ** t)
        pv = cf * pv_factor
        pv_sum += pv

        prev_cum_cf = cum_cf
        cum_cf += cf
        if payback is None and cum_cf >= 0 and cf > 0:
            payback = round((t - 1) + abs(prev_cum_cf) / cf, 2)

        prev_cum_pv = cum_pv
        cum_pv += pv
        if disc_payback is None and cum_pv >= 0 and pv > 0:
            disc_payback = round((t - 1) + abs(prev_cum_pv) / pv, 2)

        schedule.append({
            "year": t,
            "cash_inflow": round(cf, 2),
            "pv_factor": round(pv_factor, 4),
            "present_value": round(pv, 2),
            "cumulative_cf": round(cum_cf, 2),
            "cumulative_pv": round(cum_pv, 2),
        })

    npv = pv_sum - cf0
    pi = pv_sum / cf0
    irr = compute_irr(cf0, flows)

    annual_dep = (cf0 - salvage) / n
    avg_cash_inflow = sum(raw_flows) / n
    arr = ((avg_cash_inflow - annual_dep) / cf0) * 100.0

    return jsonify({
        "npv": round(npv, 2),
        "irr_pct": irr,
        "profitability_index": round(pi, 2),
        "payback_years": payback,
        "discounted_payback_years": disc_payback,
        "arr_pct": round(arr, 2),
        "feasible": npv > 0 and pi > 1.0,
        "schedule": schedule,
    })


# ==================== API 3: WORKING CAPITAL ESTIMATION ====================
@app.route("/api/working-capital", methods=["POST"])
def calculate_working_capital():
    data = request.get_json() or {}
    prod_cost = float(data.get("production_cost", 0))
    credit_sales = float(data.get("credit_sales", 0))
    rm = float(data.get("raw_material", 0))
    wip = float(data.get("wip", 0))
    fg = float(data.get("finished_goods", 0))
    debtors = float(data.get("debtors", 0))
    creditors = float(data.get("creditors", 0))
    days = int(data.get("days_in_year", 365))

    if prod_cost <= 0 or credit_sales <= 0:
        return jsonify({"error": "Production cost and credit sales must be positive."}), 400

    rm_days = (rm / prod_cost) * days
    wip_days = (wip / prod_cost) * days
    fg_days = (fg / prod_cost) * days
    inv_days = rm_days + wip_days + fg_days

    deb_days = (debtors / credit_sales) * days
    cred_days = (creditors / prod_cost) * days
    ccc = inv_days + deb_days - cred_days
    nwc = (rm + wip + fg + debtors) - creditors

    suggestions = []
    if deb_days > 45:
        suggestions.append(
            f"<b>Tighten Receivables ({deb_days:.0f} days):</b> Offer a 1.5% early-settlement discount (2/10 net 45) or TReDS invoice discounting to unlock blocked cash."
        )
    if inv_days > 60:
        suggestions.append(
            f"<b>Lean Inventory Control ({inv_days:.0f} days):</b> Apply ABC classification and Economic Order Quantity (EOQ) to trim buffer stock holding costs."
        )
    if cred_days < 35:
        suggestions.append(
            f"<b>Extend Supplier Credit ({cred_days:.0f} days):</b> Negotiate 45–60 day credit windows with core raw material vendors to lower net cash lock-up."
        )
    if not suggestions:
        suggestions.append(
            f"<b>Healthy Liquidity Cycle ({ccc:.1f} days):</b> Working capital ratios are well-aligned. Continue monthly debtor aging audits."
        )

    return jsonify({
        "rm_days": round(rm_days),
        "wip_days": round(wip_days),
        "fg_days": round(fg_days),
        "inventory_holding_days": round(inv_days, 1),
        "debtors_collection_days": round(deb_days, 1),
        "creditors_payment_days": round(cred_days, 1),
        "cash_conversion_cycle_days": round(ccc, 1),
        "net_working_capital": round(nwc, 2),
        "suggestions": suggestions,
    })


if __name__ == "__main__":
    app.run(debug=True, port=5000)