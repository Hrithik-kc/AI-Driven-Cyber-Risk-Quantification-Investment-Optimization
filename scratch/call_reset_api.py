import urllib.request
import json

req = urllib.request.Request(
    "http://localhost:8000/api/data/reset",
    data=json.dumps({"preserve_controls": False, "reseed_sample_data": False}).encode(),
    headers={"Content-Type": "application/json"}
)
with urllib.request.urlopen(req) as resp:
    data = json.loads(resp.read().decode())
    print("STATUS:", data.get("status"))
    print("MESSAGE:", data.get("message"))
    print("CLEARED TABLES:", data.get("cleared_tables"))

# Check executive dashboard to verify everything is 0.0
req_exec = urllib.request.Request("http://localhost:8000/api/dashboard/executive")
with urllib.request.urlopen(req_exec) as resp:
    exec_data = json.loads(resp.read().decode())
    metrics = exec_data.get("metrics", {})
    print("\n--- DASHBOARD AFTER RESET ---")
    print("Baseline EAL:", metrics.get("baseline_eal", {}).get("value"))
    print("Residual EAL:", metrics.get("residual_eal", {}).get("value"))
    print("VaR 95%:", metrics.get("var_95", {}).get("baseline"))
    print("CVaR 95%:", metrics.get("cvar_95", {}).get("baseline"))
    print("Security Spend:", metrics.get("security_spend", {}).get("value"))
    print("ROSI:", metrics.get("rosi", {}).get("value"))
    print("Top Exposures Count:", len(exec_data.get("top_enterprise_exposures", [])))
