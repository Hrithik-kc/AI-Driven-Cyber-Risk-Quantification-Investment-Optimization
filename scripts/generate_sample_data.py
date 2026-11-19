"""Generate realistic synthetic CSV datasets for user upload (FR-01, FR-02).

Outputs:
  - data/synthetic_assets.csv
  - data/synthetic_vulnerabilities.csv
  - data/synthetic_controls.csv
"""

import os
from pathlib import Path
from datetime import datetime, timezone

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

# 1. Synthetic Assets
assets_csv_content = f"""asset_id,asset_type,criticality,asset_value_inr,internet_exposed,owner,service_id,source,source_date
AST-SRV-101,server,Critical,8500000,true,SecOps,SRV-PAYMENT,SyntheticGen,{now_iso}
AST-DB-102,database,Critical,15000000,false,DBATeam,SRV-CORE-DB,SyntheticGen,{now_iso}
AST-API-103,cloud_resource,High,4500000,true,CloudInfra,SRV-PORTAL,SyntheticGen,{now_iso}
AST-AUTH-104,server,Critical,6000000,false,IAMTeam,SRV-AUTH,SyntheticGen,{now_iso}
AST-WS-105,workstation,Low,200000,false,EndUserIT,SRV-INTERNAL,SyntheticGen,{now_iso}
AST-APP-106,application,High,3200000,true,DevOps,SRV-PORTAL,SyntheticGen,{now_iso}
AST-DB-107,database,High,7500000,false,DataTeam,SRV-ANALYTICS,SyntheticGen,{now_iso}
AST-GW-108,network_device,Critical,5000000,true,NetOps,SRV-EDGE,SyntheticGen,{now_iso}
"""

# 2. Synthetic Vulnerabilities
vulns_csv_content = f"""cve_id,asset_id,cvss_score,known_exploited,status,source,source_date
CVE-2024-21413,AST-SRV-101,9.8,true,open,SyntheticScanner,{now_iso}
CVE-2023-38606,AST-DB-102,7.5,false,open,SyntheticScanner,{now_iso}
CVE-2024-3400,AST-GW-108,10.0,true,open,SyntheticScanner,{now_iso}
CVE-2023-4863,AST-API-103,8.8,true,open,SyntheticScanner,{now_iso}
CVE-2024-21338,AST-AUTH-104,7.8,false,in_progress,SyntheticScanner,{now_iso}
CVE-2023-22515,AST-APP-106,9.8,true,open,SyntheticScanner,{now_iso}
CVE-2022-30190,AST-WS-105,7.8,false,open,SyntheticScanner,{now_iso}
CVE-2024-20674,AST-DB-107,6.5,false,mitigated,SyntheticScanner,{now_iso}
"""

assets_path = DATA_DIR / "synthetic_assets.csv"
vulns_path = DATA_DIR / "synthetic_vulnerabilities.csv"

with open(assets_path, "w", encoding="utf-8") as f:
    f.write(assets_csv_content)

with open(vulns_path, "w", encoding="utf-8") as f:
    f.write(vulns_csv_content)

print(f"Generated synthetic asset dataset: {assets_path}")
print(f"Generated synthetic vulnerability dataset: {vulns_path}")
