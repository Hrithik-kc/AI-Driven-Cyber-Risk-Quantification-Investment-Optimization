"""Role-Based Access Control (RBAC) definitions and permission mappings (FR-34).

Defines default enterprise roles, permission hierarchies, and verification utilities.
"""

from __future__ import annotations

from enum import Enum
from typing import Any


class RoleEnum(str, Enum):
    """Default enterprise roles per PRD v2.1 FR-34."""
    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    SECURITY_ANALYST = "security_analyst"
    RISK_MANAGER = "risk_manager"
    VIEWER = "viewer"


class PermissionEnum(str, Enum):
    """Granular permissions for enterprise operations."""
    # Dashboards
    DASHBOARD_EXECUTIVE = "dashboard:view_executive"
    DASHBOARD_TECHNICAL = "dashboard:view_technical"
    DASHBOARD_VIEW = "dashboard:view_executive"

    # Assets & Vulnerabilities
    ASSETS_READ = "assets:read"
    ASSETS_WRITE = "assets:write"
    ASSETS_DELETE = "assets:delete"
    ASSET_MANAGE = "assets:write"

    VULNERABILITIES_READ = "vulnerabilities:read"
    VULNERABILITIES_WRITE = "vulnerabilities:write"
    VULNERABILITIES_DELETE = "vulnerabilities:delete"
    VULN_MANAGE = "vulnerabilities:write"

    # Risk Engine & Simulations
    ASSESSMENTS_READ = "assessments:read"
    ASSESSMENTS_EXECUTE = "assessments:execute"
    SIMULATION_RUN = "assessments:execute"
    SCENARIOS_READ = "scenarios:read"
    SCENARIOS_SIMULATE = "scenarios:simulate"
    SCENARIOS_MANAGE = "scenarios:manage"
    STRESS_TESTS_READ = "stress_tests:read"
    STRESS_TESTS_EXECUTE = "stress_tests:execute"

    # Optimization & Remediations
    OPTIMIZATION_READ = "optimization:read"
    OPTIMIZATION_EXECUTE = "optimization:execute"
    OPTIMIZER_RUN = "optimization:execute"
    REMEDIATION_READ = "remediation:read"
    REMEDIATION_MANAGE = "remediation:manage"

    # Maturity & Governance
    MATURITY_READ = "maturity:read"
    MATURITY_ASSESS = "maturity:assess"
    GOVERNANCE_READ = "governance:read"
    GOVERNANCE_MANAGE = "governance:manage"

    # Ingestion & Integrations
    INGESTION_READ = "ingestion:read"
    INGESTION_UPLOAD = "ingestion:upload"
    SOURCES_READ = "sources:read"
    SOURCES_MANAGE = "sources:manage"
    SOURCES_REFRESH = "sources:refresh"
    MONITORING_VIEW = "sources:read"

    # Reporting
    REPORTS_READ = "reports:read"
    REPORTS_EXPORT = "reports:export"
    REPORT_VIEW = "reports:read"

    # Administration & Enterprise Management
    USERS_READ = "users:read"
    USERS_MANAGE = "users:manage"
    USER_VIEW = "users:read"
    USER_MANAGE = "users:manage"
    TENANTS_READ = "tenants:read"
    TENANTS_MANAGE = "tenants:manage"
    TENANT_MANAGE = "tenants:manage"
    WEBHOOKS_READ = "webhooks:read"
    WEBHOOKS_MANAGE = "webhooks:manage"
    WEBHOOK_MANAGE = "webhooks:manage"
    SYSTEM_CONFIGURE = "system:configure"
    SYSTEM_MANAGE = "system:configure"


# Map each role to its grantable set of permissions
ROLE_PERMISSIONS: dict[str, set[str]] = {
    RoleEnum.SUPER_ADMIN.value: {p.value for p in PermissionEnum},

    RoleEnum.ADMIN.value: {
        # All permissions except system-wide global tenant overrides
        PermissionEnum.DASHBOARD_EXECUTIVE.value,
        PermissionEnum.DASHBOARD_TECHNICAL.value,
        PermissionEnum.ASSETS_READ.value,
        PermissionEnum.ASSETS_WRITE.value,
        PermissionEnum.ASSETS_DELETE.value,
        PermissionEnum.VULNERABILITIES_READ.value,
        PermissionEnum.VULNERABILITIES_WRITE.value,
        PermissionEnum.VULNERABILITIES_DELETE.value,
        PermissionEnum.ASSESSMENTS_READ.value,
        PermissionEnum.ASSESSMENTS_EXECUTE.value,
        PermissionEnum.SCENARIOS_READ.value,
        PermissionEnum.SCENARIOS_SIMULATE.value,
        PermissionEnum.SCENARIOS_MANAGE.value,
        PermissionEnum.STRESS_TESTS_READ.value,
        PermissionEnum.STRESS_TESTS_EXECUTE.value,
        PermissionEnum.OPTIMIZATION_READ.value,
        PermissionEnum.OPTIMIZATION_EXECUTE.value,
        PermissionEnum.REMEDIATION_READ.value,
        PermissionEnum.REMEDIATION_MANAGE.value,
        PermissionEnum.MATURITY_READ.value,
        PermissionEnum.MATURITY_ASSESS.value,
        PermissionEnum.GOVERNANCE_READ.value,
        PermissionEnum.GOVERNANCE_MANAGE.value,
        PermissionEnum.INGESTION_READ.value,
        PermissionEnum.INGESTION_UPLOAD.value,
        PermissionEnum.SOURCES_READ.value,
        PermissionEnum.SOURCES_MANAGE.value,
        PermissionEnum.SOURCES_REFRESH.value,
        PermissionEnum.REPORTS_READ.value,
        PermissionEnum.REPORTS_EXPORT.value,
        PermissionEnum.USERS_READ.value,
        PermissionEnum.USERS_MANAGE.value,
        PermissionEnum.TENANTS_READ.value,
        PermissionEnum.WEBHOOKS_READ.value,
        PermissionEnum.WEBHOOKS_MANAGE.value,
    },

    RoleEnum.SECURITY_ANALYST.value: {
        PermissionEnum.DASHBOARD_TECHNICAL.value,
        PermissionEnum.ASSETS_READ.value,
        PermissionEnum.ASSETS_WRITE.value,
        PermissionEnum.VULNERABILITIES_READ.value,
        PermissionEnum.VULNERABILITIES_WRITE.value,
        PermissionEnum.SOURCES_READ.value,
        PermissionEnum.SOURCES_REFRESH.value,
        PermissionEnum.INGESTION_READ.value,
        PermissionEnum.INGESTION_UPLOAD.value,
        PermissionEnum.REMEDIATION_READ.value,
        PermissionEnum.GOVERNANCE_READ.value,
        PermissionEnum.REPORTS_READ.value,
        PermissionEnum.REPORTS_EXPORT.value,
    },

    RoleEnum.RISK_MANAGER.value: {
        PermissionEnum.DASHBOARD_EXECUTIVE.value,
        PermissionEnum.DASHBOARD_TECHNICAL.value,
        PermissionEnum.ASSETS_READ.value,
        PermissionEnum.VULNERABILITIES_READ.value,
        PermissionEnum.ASSESSMENTS_READ.value,
        PermissionEnum.ASSESSMENTS_EXECUTE.value,
        PermissionEnum.SCENARIOS_READ.value,
        PermissionEnum.SCENARIOS_SIMULATE.value,
        PermissionEnum.SCENARIOS_MANAGE.value,
        PermissionEnum.STRESS_TESTS_READ.value,
        PermissionEnum.STRESS_TESTS_EXECUTE.value,
        PermissionEnum.OPTIMIZATION_READ.value,
        PermissionEnum.OPTIMIZATION_EXECUTE.value,
        PermissionEnum.REMEDIATION_READ.value,
        PermissionEnum.REMEDIATION_MANAGE.value,
        PermissionEnum.MATURITY_READ.value,
        PermissionEnum.MATURITY_ASSESS.value,
        PermissionEnum.GOVERNANCE_READ.value,
        PermissionEnum.GOVERNANCE_MANAGE.value,
        PermissionEnum.REPORTS_READ.value,
        PermissionEnum.REPORTS_EXPORT.value,
    },

    RoleEnum.VIEWER.value: {
        PermissionEnum.DASHBOARD_EXECUTIVE.value,
        PermissionEnum.DASHBOARD_TECHNICAL.value,
        PermissionEnum.ASSETS_READ.value,
        PermissionEnum.VULNERABILITIES_READ.value,
        PermissionEnum.ASSESSMENTS_READ.value,
        PermissionEnum.SCENARIOS_READ.value,
        PermissionEnum.REMEDIATION_READ.value,
        PermissionEnum.GOVERNANCE_READ.value,
        PermissionEnum.REPORTS_READ.value,
    },
}


def get_role_permissions(role: str) -> set[str]:
    """Retrieve all granular permissions granted to a given role."""
    normalized_role = role.lower().strip()
    return ROLE_PERMISSIONS.get(normalized_role, set())


def has_permission(role: str, permission: str | PermissionEnum) -> bool:
    """Check if a given role possesses a specific permission."""
    perm_val = permission.value if isinstance(permission, PermissionEnum) else str(permission)
    return perm_val in get_role_permissions(role)


def list_all_roles() -> list[dict[str, Any]]:
    """List all available roles and their respective permissions."""
    return [
        {
            "role": r.value,
            "permissions": sorted(list(ROLE_PERMISSIONS.get(r.value, set()))),
            "description": f"Standard {r.name.replace('_', ' ').title()} role",
        }
        for r in RoleEnum
    ]
