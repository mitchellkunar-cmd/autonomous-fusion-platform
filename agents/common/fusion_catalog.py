"""Curated catalog of common Oracle Fusion Cloud REST API resources.

This catalog grounds the query/action agents in real, known-good resource paths.
Claude sees these entries in its system prompt as examples; it is still free to
construct paths for resources not listed here (the FusionClient will return a 404
if the path is wrong, and the tool-use loop will let Claude self-correct).

Resources are grouped by pillar: SCM, ERP, HCM, COMMON.

Each entry includes:
- ``path``        : the REST resource path (relative to the Fusion base URL)
- ``description``: a one-line description of what the resource represents
- ``key_fields`` : a short list of frequently-useful response fields
- ``filters``    : example query parameters (`?q=`, `?onlyData=`, etc.)
- ``writable``   : whether POST/PUT/PATCH/DELETE is meaningful for this resource
"""

from __future__ import annotations

from typing import NotRequired, TypedDict


class CatalogEntry(TypedDict):
    pillar: str
    path: str
    description: str
    key_fields: list[str]  # SUGGESTED — must be verified via /describe before use in q= or fields=
    filters: list[str]
    writable: bool
    verified: NotRequired[bool]  # True only if the key_fields list was confirmed against a live Fusion tenant. Default False.


FUSION_REST_VERSION = "11.13.18.05"


def _scm(path: str) -> str:
    return f"/fscmRestApi/resources/{FUSION_REST_VERSION}/{path}"


def _hcm(path: str) -> str:
    return f"/hcmRestApi/resources/{FUSION_REST_VERSION}/{path}"


CATALOG: list[CatalogEntry] = [
    # ---------------- SCM: Inventory ----------------
    {
        "pillar": "SCM/Inventory",
        "path": _scm("inventoryOrganizations"),
        "description": "Inventory organizations (plants, warehouses, distribution centers).",
        "key_fields": [
            "OrganizationId", "OrganizationCode", "OrganizationName",
            "ManagementBusinessUnitId", "ManagementBusinessUnitName",
            "LegalEntityId", "LegalEntityName",
            "ProfitCenterBusinessUnitId", "ProfitCenterBusinessUnitName",
            "Status", "LocationId", "LocationCode",
            "InventoryFlag", "ManufacturingPlantFlag",
            "MasterOrganizationId", "MasterOrganizationCode", "MasterOrganizationName",
        ],
        "filters": [
            "q=OrganizationCode=US1",
            "q=ManagementBusinessUnitName='US1 Business Unit' AND Status='A'",
            "onlyData=true",
        ],
        "writable": True,
        "verified": True,
    },
    {
        "pillar": "SCM/Inventory",
        "path": _scm("itemsV2"),
        "description": "Item master records.",
        "key_fields": ["ItemId", "ItemNumber", "ItemDescription", "OrganizationId", "ItemClass", "PrimaryUOMValue", "LifecyclePhaseValue"],
        "filters": ["q=ItemNumber=ABC123", "q=OrganizationId=300000001234567", "limit=25", "offset=0"],
        "writable": True,
    },
    {
        "pillar": "SCM/Inventory",
        "path": _scm("onhandBalances"),
        "description": "On-hand inventory balances by organization, subinventory, and locator.",
        "key_fields": ["OrganizationCode", "ItemNumber", "SubinventoryCode", "LocatorName", "OnhandQuantity", "PrimaryUOM"],
        "filters": ["q=OrganizationCode=US1 AND ItemNumber=ABC123"],
        "writable": False,
    },
    {
        "pillar": "SCM/Inventory",
        "path": _scm("inventoryTransactions"),
        "description": "Inventory transaction history (receipts, issues, transfers, adjustments).",
        "key_fields": ["TransactionId", "TransactionTypeName", "ItemNumber", "OrganizationCode", "TransactionDate", "TransactionQuantity"],
        "filters": ["q=TransactionDate>='2025-01-01'", "q=TransactionTypeName='Miscellaneous Issue'"],
        "writable": False,
    },
    # ---------------- SCM: Purchasing ----------------
    {
        "pillar": "SCM/Purchasing",
        "path": _scm("purchaseOrders"),
        "description": "Purchase orders (header level).",
        "key_fields": ["POHeaderId", "OrderNumber", "Supplier", "SupplierSite", "Buyer", "Status", "DocumentStyle", "CurrencyCode", "TotalAmount"],
        "filters": ["q=Status=Open", "q=Supplier='ACME Corp'", "q=OrderDate>='2025-01-01'"],
        "writable": True,
    },
    {
        "pillar": "SCM/Purchasing",
        "path": _scm("purchaseOrders") + "/{POHeaderId}/child/lines",
        "description": "Purchase order line items. Replace {POHeaderId} with a parent ID.",
        "key_fields": ["POLineId", "LineNumber", "ItemNumber", "Quantity", "UnitPrice", "Description"],
        "filters": [],
        "writable": True,
    },
    {
        "pillar": "SCM/Purchasing",
        "path": _scm("purchaseRequisitions"),
        "description": "Purchase requisitions awaiting approval or conversion to POs.",
        "key_fields": ["RequisitionHeaderId", "Requisition", "Preparer", "Status", "RequisitioningBU", "TotalAmount"],
        "filters": ["q=Status='Approved'", "q=Status='Incomplete'"],
        "writable": True,
    },
    {
        "pillar": "SCM/Purchasing",
        "path": _scm("suppliers"),
        "description": "Supplier master records.",
        "key_fields": ["SupplierId", "Supplier", "SupplierNumber", "SupplierType", "TaxOrganizationType", "BusinessRelationship", "Status"],
        "filters": ["q=Supplier='ACME Corp'", "q=Status=ACTIVE"],
        "writable": True,
    },
    # ---------------- SCM: Order Management ----------------
    {
        "pillar": "SCM/OrderManagement",
        "path": _scm("salesOrdersForOrderHub"),
        "description": "Sales orders (Order Hub view).",
        "key_fields": ["OrderKey", "OrderNumber", "SourceOrderSystem", "CustomerName", "Status", "OrderedDate", "TotalAmount"],
        "filters": ["q=Status=Open", "q=CustomerName='Acme Inc.'"],
        "writable": False,
    },
    # ---------------- SCM: Receiving ----------------
    {
        "pillar": "SCM/Receiving",
        "path": _scm("receivingReceiptRequests"),
        "description": "Receipt headers (advance shipment notices, receipts in progress).",
        "key_fields": ["ReceiptNumber", "VendorName", "OrganizationCode", "ReceiptDate", "ShipmentNumber"],
        "filters": ["q=OrganizationCode=US1", "q=ReceiptDate>='2025-01-01'"],
        "writable": True,
    },
    # ---------------- ERP: General Ledger ----------------
    {
        "pillar": "ERP/Financials",
        "path": _scm("journals"),
        "description": "GL journal entries.",
        "key_fields": ["JournalBatchName", "Journal", "Source", "Category", "Status", "AccountingDate", "EnteredDr", "EnteredCr"],
        "filters": ["q=Status=Posted", "q=AccountingDate>='2025-01-01'"],
        "writable": True,
    },
    {
        "pillar": "ERP/Financials",
        "path": _scm("ledgerBalances"),
        "description": "Ledger account balances for reporting.",
        "key_fields": ["LedgerName", "Account", "Period", "BeginningBalance", "PeriodNetDr", "PeriodNetCr", "EndingBalance"],
        "filters": ["q=Period='2025-Jan' AND LedgerName='US Primary Ledger'"],
        "writable": False,
    },
    # ---------------- ERP: Payables ----------------
    {
        "pillar": "ERP/Payables",
        "path": _scm("invoices"),
        "description": "AP invoices (header level).",
        "key_fields": ["InvoiceId", "InvoiceNumber", "Supplier", "InvoiceDate", "InvoiceAmount", "InvoiceCurrency", "PaymentStatus", "ApprovalStatus"],
        "filters": ["q=ApprovalStatus='Approved'", "q=PaymentStatus='Unpaid'", "q=Supplier='ACME Corp'"],
        "writable": True,
    },
    {
        "pillar": "ERP/Payables",
        "path": _scm("payables"),
        "description": "Payables payments / disbursements.",
        "key_fields": ["PaymentNumber", "PaymentDate", "PaymentAmount", "Supplier", "PaymentMethod", "PaymentStatus"],
        "filters": ["q=PaymentDate>='2025-01-01'", "q=PaymentStatus=Paid"],
        "writable": False,
    },
    # ---------------- ERP: Receivables ----------------
    {
        "pillar": "ERP/Receivables",
        "path": _scm("receivablesInvoices"),
        "description": "AR invoices.",
        "key_fields": ["InvoiceId", "TransactionNumber", "Customer", "TransactionDate", "EnteredAmount", "DueDate", "OpenBalance"],
        "filters": ["q=Customer='Acme Inc.'", "q=DueDate<='2025-12-31'"],
        "writable": True,
    },
    {
        "pillar": "ERP/Receivables",
        "path": _scm("customers"),
        "description": "Customer master records.",
        "key_fields": ["PartyId", "PartyName", "PartyNumber", "PartyType", "Status"],
        "filters": ["q=PartyName='Acme Inc.'", "q=Status=A"],
        "writable": True,
    },
    # ---------------- ERP: Projects / Costing ----------------
    {
        "pillar": "ERP/Projects",
        "path": _scm("projects"),
        "description": "Project Financial Management records.",
        "key_fields": ["ProjectId", "ProjectName", "ProjectNumber", "ProjectStatus", "ProjectType"],
        "filters": ["q=ProjectStatus=Active"],
        "writable": True,
    },
    # ---------------- HCM ----------------
    {
        "pillar": "HCM",
        "path": _hcm("workers"),
        "description": "Worker (employee/contingent) records.",
        "key_fields": ["PersonId", "PersonNumber", "DisplayName", "BusinessTitle", "DepartmentName", "ManagerName", "HireDate"],
        "filters": ["q=BusinessTitle='Senior Manager'", "q=DepartmentName='Finance'"],
        "writable": True,
    },
    {
        "pillar": "HCM",
        "path": _hcm("publicWorkers"),
        "description": "Public worker directory (limited fields, no PII).",
        "key_fields": ["PersonNumber", "DisplayName", "BusinessTitle", "WorkEmail", "DepartmentName"],
        "filters": ["q=DisplayName LIKE '*Smith*'"],
        "writable": False,
    },
    {
        "pillar": "HCM",
        "path": _hcm("departments"),
        "description": "Department / organization unit records.",
        "key_fields": ["DepartmentId", "DepartmentName", "Manager", "BusinessUnitName", "EffectiveStartDate"],
        "filters": ["q=BusinessUnitName='US1 Business Unit'"],
        "writable": True,
    },
    # ---------------- Common / Setup ----------------
    {
        "pillar": "Common",
        "path": _scm("businessUnits"),
        "description": "Business units (transaction-processing organizations).",
        "key_fields": ["BusinessUnitId", "Name", "PrimaryLedgerName", "LocationName", "Status"],
        "filters": ["q=Status=A", "q=Name='US1 Business Unit'"],
        "writable": True,
    },
    {
        "pillar": "Common",
        "path": _scm("locations"),
        "description": "Physical locations (used by HR, Inventory, Procurement).",
        "key_fields": ["LocationId", "LocationCode", "LocationName", "Country", "State", "City"],
        "filters": ["q=Country=US", "q=LocationCode=DALLAS01"],
        "writable": True,
    },
    {
        "pillar": "Common",
        "path": _scm("legalEntities"),
        "description": "Legal entities (Oracle Fusion legal organizations).",
        "key_fields": ["LegalEntityId", "Name", "RegistrationNumber", "Country", "Status"],
        "filters": ["q=Country=US"],
        "writable": True,
    },
    {
        "pillar": "Common",
        "path": _scm("ledgers"),
        "description": "Accounting ledgers.",
        "key_fields": ["LedgerId", "Name", "Currency", "ChartOfAccountsName", "AccountingMethodName"],
        "filters": ["q=Currency=USD"],
        "writable": False,
    },
    # ---------------- Scheduled Processes (ESS) ----------------
    {
        "pillar": "Common/ESS",
        "path": _scm("erpintegrations"),
        "description": "ERP integrations — submit scheduled processes (FBDI loads, OTBI exports, etc.). POST to submit.",
        "key_fields": ["OperationName", "DocumentId", "JobName", "JobPackageName", "ParameterList", "ProcessStatus"],
        "filters": [],
        "writable": True,
    },
    {
        "pillar": "Common/ESS",
        "path": _scm("processConfigurations"),
        "description": "Scheduled process configurations and history.",
        "key_fields": ["RequestId", "RequestName", "Status", "SubmittedTime", "ScheduledTime"],
        "filters": ["q=Status=SUCCEEDED", "q=RequestId=12345"],
        "writable": False,
    },
    # ---------------- SCM: Inventory (extended) ----------------
    {
        "pillar": "SCM/Inventory",
        "path": _scm("itemCategoriesV2"),
        "description": "Item categories (used to group items for reporting, planning, and accounting).",
        "key_fields": ["CategoryId", "CategoryCode", "CategoryName", "CategoryDescription", "CatalogCode"],
        "filters": ["q=CategoryCode=FURN", "q=CatalogCode=MISC"],
        "writable": True,
    },
    {
        "pillar": "SCM/Inventory",
        "path": _scm("subinventoryLocations"),
        "description": "Subinventory locations within an inventory organization.",
        "key_fields": ["SecondaryInventoryName", "OrganizationCode", "Description", "LocatorControlCode"],
        "filters": ["q=OrganizationCode=US1"],
        "writable": True,
    },
    {
        "pillar": "SCM/Inventory",
        "path": _scm("itemLots"),
        "description": "Item lot records (lot-controlled inventory).",
        "key_fields": ["LotNumber", "ItemNumber", "OrganizationCode", "ExpirationDate", "Active"],
        "filters": ["q=Active='Y'", "q=ExpirationDate<='2025-12-31'"],
        "writable": True,
    },
    {
        "pillar": "SCM/Inventory",
        "path": _scm("itemSerials"),
        "description": "Item serial number records.",
        "key_fields": ["SerialNumber", "ItemNumber", "OrganizationCode", "CurrentSubinventoryCode", "Status"],
        "filters": [],
        "writable": True,
    },
    # ---------------- SCM: Manufacturing ----------------
    {
        "pillar": "SCM/Manufacturing",
        "path": _scm("workOrders"),
        "description": "Manufacturing work orders.",
        "key_fields": ["WorkOrderNumber", "OrganizationCode", "ItemNumber", "Status", "PlannedStartDate", "CompletedQuantity"],
        "filters": ["q=Status='Released'", "q=OrganizationCode=US1"],
        "writable": True,
    },
    {
        "pillar": "SCM/Manufacturing",
        "path": _scm("workDefinitions"),
        "description": "Work definitions (BOMs + routings for manufactured items).",
        "key_fields": ["WorkDefinitionId", "ItemNumber", "OrganizationCode", "WorkDefinitionName", "VersionNumber"],
        "filters": ["q=OrganizationCode=US1"],
        "writable": True,
    },
    # ---------------- SCM: Shipping ----------------
    {
        "pillar": "SCM/Shipping",
        "path": _scm("shipmentLines"),
        "description": "Outbound shipment lines.",
        "key_fields": ["ShipmentLine", "OrderNumber", "Item", "RequestedQuantity", "ShippedQuantity", "ShipmentStatusCode"],
        "filters": ["q=ShipmentStatusCode='Confirmed'"],
        "writable": False,
    },
    {
        "pillar": "SCM/Shipping",
        "path": _scm("trackingEvents"),
        "description": "Inbound/outbound shipment tracking events.",
        "key_fields": ["EventCode", "EventDate", "ShipmentNumber", "Location"],
        "filters": ["q=ShipmentNumber=SHIP-12345"],
        "writable": False,
    },
    # ---------------- SCM: Costing ----------------
    {
        "pillar": "SCM/Costing",
        "path": _scm("itemCosts"),
        "description": "Item cost records (standard, actual, perpetual average).",
        "key_fields": ["ItemNumber", "CostOrganizationCode", "CostElement", "UnitCost", "CurrencyCode", "EffectiveStartDate"],
        "filters": ["q=ItemNumber=ABC123 AND CostOrganizationCode=US1"],
        "writable": False,
    },
    # ---------------- ERP: Payables (extended) ----------------
    {
        "pillar": "ERP/Payables",
        "path": _scm("invoices") + "/{InvoiceId}/child/lines",
        "description": "AP invoice line items. Replace {InvoiceId} with the parent invoice ID.",
        "key_fields": ["LineNumber", "LineAmount", "DistributionCombination", "Description", "QuantityInvoiced"],
        "filters": [],
        "writable": True,
    },
    {
        "pillar": "ERP/Payables",
        "path": _scm("supplierPayments"),
        "description": "Supplier payment requests / disbursements detail.",
        "key_fields": ["PaymentNumber", "Supplier", "PaymentDate", "PaymentAmount", "PaymentStatus", "BankAccount"],
        "filters": [],
        "writable": True,
    },
    # ---------------- ERP: Expenses ----------------
    {
        "pillar": "ERP/Expenses",
        "path": _scm("expenseReports"),
        "description": "Expense reports.",
        "key_fields": ["ExpenseReportNumber", "Person", "Status", "TotalAmount", "ReportCurrency", "SubmissionDate"],
        "filters": ["q=Status='Submitted'", "q=Person='J. Smith'"],
        "writable": True,
    },
    {
        "pillar": "ERP/Expenses",
        "path": _scm("expenses"),
        "description": "Individual expense lines on a report.",
        "key_fields": ["ExpenseId", "Category", "Amount", "Date", "Merchant", "Justification"],
        "filters": [],
        "writable": True,
    },
    # ---------------- ERP: Fixed Assets ----------------
    {
        "pillar": "ERP/Assets",
        "path": _scm("fixedAssets"),
        "description": "Fixed asset records.",
        "key_fields": ["AssetNumber", "AssetDescription", "AssetCategory", "OriginalCost", "DateInService", "Status"],
        "filters": ["q=Status='Active'"],
        "writable": True,
    },
    {
        "pillar": "ERP/Assets",
        "path": _scm("assetTransactions"),
        "description": "Fixed asset transactions (additions, retirements, transfers, depreciation).",
        "key_fields": ["TransactionType", "AssetNumber", "TransactionDate", "Amount", "BookTypeCode"],
        "filters": [],
        "writable": False,
    },
    # ---------------- ERP: Projects (extended) ----------------
    {
        "pillar": "ERP/Projects",
        "path": _scm("projectExpenditures"),
        "description": "Project expenditures (timecards, supplier costs, misc charges).",
        "key_fields": ["ProjectNumber", "TaskNumber", "ExpenditureType", "ExpenditureDate", "Quantity", "TransactionAmount"],
        "filters": ["q=ProjectNumber=PRJ-001"],
        "writable": True,
    },
    {
        "pillar": "ERP/Projects",
        "path": _scm("projectBudgets"),
        "description": "Project budgets and forecasts.",
        "key_fields": ["ProjectNumber", "BudgetVersion", "BudgetStatus", "TotalBudgetAmount"],
        "filters": [],
        "writable": True,
    },
    # ---------------- HCM (extended) ----------------
    {
        "pillar": "HCM",
        "path": _hcm("employees"),
        "description": "Employee assignments (richer than workers — includes assignment status, grade, position).",
        "key_fields": ["PersonNumber", "PersonName", "BusinessTitle", "DepartmentName", "AssignmentStatusType", "GradeName", "PositionCode"],
        "filters": ["q=AssignmentStatusType='ACTIVE'"],
        "writable": True,
    },
    {
        "pillar": "HCM",
        "path": _hcm("jobs"),
        "description": "Job catalog records.",
        "key_fields": ["JobCode", "JobName", "JobFamilyName", "FunctionCode", "EffectiveStartDate"],
        "filters": ["q=FunctionCode='Engineering'"],
        "writable": True,
    },
    {
        "pillar": "HCM",
        "path": _hcm("positions"),
        "description": "Position records (specific roles, not job templates).",
        "key_fields": ["PositionCode", "PositionName", "DepartmentName", "JobName", "HiringStatus"],
        "filters": ["q=HiringStatus='Approved'"],
        "writable": True,
    },
    {
        "pillar": "HCM",
        "path": _hcm("grades"),
        "description": "Grades / pay grades.",
        "key_fields": ["GradeCode", "GradeName", "GradeSetName", "EffectiveStartDate"],
        "filters": [],
        "writable": True,
    },
    # ---------------- HCM Payroll ----------------
    {
        "pillar": "HCM/Payroll",
        "path": _hcm("payrollFlows"),
        "description": "Payroll flow instances and status.",
        "key_fields": ["FlowName", "Status", "StartedDate", "CompletedDate", "PayrollName"],
        "filters": ["q=Status='Completed'"],
        "writable": False,
    },
    # ---------------- Common: Lookups & Profile Options ----------------
    {
        "pillar": "Common",
        "path": _scm("standardLookupsLOV"),
        "description": "Lookup-type list-of-values (system codes, e.g. PAYMENT_TERMS, ORDER_STATUS).",
        "key_fields": ["LookupType", "LookupCode", "Meaning", "Description", "EnabledFlag"],
        "filters": ["q=LookupType=PAYMENT_TERMS"],
        "writable": False,
    },
    {
        "pillar": "Common",
        "path": _scm("profileValues"),
        "description": "Profile option values (system-, site-, and user-level settings).",
        "key_fields": ["ProfileOptionCode", "ProfileLevelName", "ProfileValue", "UserName"],
        "filters": ["q=ProfileOptionCode='FND_LANGUAGE'"],
        "writable": True,
    },
    {
        "pillar": "Common",
        "path": _scm("flexfieldContexts"),
        "description": "Descriptive flexfield contexts (custom-attribute extensions).",
        "key_fields": ["FlexfieldCode", "ContextCode", "ContextName", "EnabledFlag"],
        "filters": [],
        "writable": False,
    },
    # ---------------- CRM ----------------
    {
        "pillar": "CRM",
        "path": "/crmRestApi/resources/" + FUSION_REST_VERSION + "/accounts",
        "description": "CRM customer accounts.",
        "key_fields": ["PartyId", "OrganizationName", "PartyNumber", "Type", "OwnerName"],
        "filters": ["q=Type='ACCOUNT'"],
        "writable": True,
    },
    {
        "pillar": "CRM",
        "path": "/crmRestApi/resources/" + FUSION_REST_VERSION + "/opportunities",
        "description": "Sales opportunities.",
        "key_fields": ["OpportunityNumber", "Name", "PrimaryRevenueAmount", "SalesStage", "WinProb", "TargetPartyName"],
        "filters": ["q=SalesStage='Qualification'"],
        "writable": True,
    },
    {
        "pillar": "CRM",
        "path": "/crmRestApi/resources/" + FUSION_REST_VERSION + "/leads",
        "description": "Sales leads.",
        "key_fields": ["LeadNumber", "Name", "Status", "Rank", "PrimaryContactName"],
        "filters": ["q=Status='QUALIFIED'"],
        "writable": True,
    },
]


def catalog_summary_for_prompt() -> str:
    """Render the catalog as a compact markdown block for inclusion in the LLM system prompt.

    Paths are authoritative (taken from Oracle REST API guide). Field lists are
    SUGGESTED — they have not been validated against a live Fusion tenant unless
    the entry has ``verified: True``. The LLM must call ``fusion_describe`` to
    get authoritative field names for any unverified resource before querying.
    """
    lines: list[str] = []
    by_pillar: dict[str, list[CatalogEntry]] = {}
    for entry in CATALOG:
        by_pillar.setdefault(entry["pillar"], []).append(entry)

    for pillar, entries in sorted(by_pillar.items()):
        lines.append(f"### {pillar}")
        for e in entries:
            verified = e.get("verified", False)
            tag = "" if verified else " [unverified fields — call fusion_describe first]"
            lines.append(f"- `{e['path']}` — {e['description']}{tag}")
            if e["key_fields"]:
                label = "Verified fields" if verified else "Suggested fields"
                lines.append(f"  - {label}: {', '.join(e['key_fields'][:6])}")
            if verified and e["filters"]:
                lines.append(f"  - Example filters: {'; '.join(e['filters'][:2])}")
        lines.append("")
    return "\n".join(lines)


def writable_paths() -> set[str]:
    """Set of resource paths that are documented as writable (POST/PUT/PATCH)."""
    return {e["path"] for e in CATALOG if e["writable"]}
