from dataclasses import dataclass


@dataclass(frozen=True)
class PermissionDefinition:
    code: str
    description: str
    module: str


PERMISSION_CATALOG = (
    PermissionDefinition("PATIENT_VIEW", "View patient records", "patients"),
    PermissionDefinition("PATIENT_CREATE", "Register patients", "patients"),
    PermissionDefinition("PATIENT_UPDATE", "Update patient records", "patients"),
    PermissionDefinition("OPD_VIEW", "View OPD encounters", "opd"),
    PermissionDefinition("OPD_CREATE", "Create OPD encounters", "opd"),
    PermissionDefinition("OPD_UPDATE", "Update OPD encounters", "opd"),
    PermissionDefinition("IPD_VIEW", "View IPD admissions", "ipd"),
    PermissionDefinition("IPD_CREATE", "Create IPD admissions", "ipd"),
    PermissionDefinition("IPD_UPDATE", "Update IPD admissions", "ipd"),
    PermissionDefinition("BILLING_VIEW", "View invoices", "billing"),
    PermissionDefinition("BILLING_CREATE", "Create invoices", "billing"),
    PermissionDefinition("BILLING_UPDATE", "Update permitted invoice drafts", "billing"),
    PermissionDefinition("PAYMENT_COLLECT", "Collect patient payments", "billing"),
    PermissionDefinition("PHARMACY_VIEW", "View pharmacy records", "pharmacy"),
    PermissionDefinition("PHARMACY_OPERATE", "Perform pharmacy operations", "pharmacy"),
    PermissionDefinition("LAB_VIEW", "View laboratory records", "laboratory"),
    PermissionDefinition("LAB_OPERATE", "Perform laboratory operations", "laboratory"),
    PermissionDefinition("REPORTS_VIEW", "View operational reports", "reports"),
    PermissionDefinition("AUDIT_VIEW", "View restricted security audit events", "audit"),
    PermissionDefinition("STAFF_VIEW", "View staff accounts", "staff"),
    PermissionDefinition("STAFF_CREATE", "Create staff accounts", "staff"),
    PermissionDefinition("STAFF_UPDATE", "Update staff accounts", "staff"),
    PermissionDefinition("PERMISSIONS_MANAGE", "Assign staff permissions", "access"),
    PermissionDefinition("SETTINGS_MANAGE", "Manage system settings", "settings"),
    PermissionDefinition(
        "FINANCIAL_APPROVAL",
        "Approve restricted financial operations",
        "billing",
    ),
)
