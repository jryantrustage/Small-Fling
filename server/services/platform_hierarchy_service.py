"""
Platform Hierarchy & Dependency Discovery Service (`server/services/platform_hierarchy_service.py`).

Automatically discovers and maintains the hierarchical architecture of the Platform Master
Registry rooted at the frontend application `dixui` (`DIXUI`):
  1. Parses `package.json` files (from `platform_master_files`, `vfs_files`, `document_lines`,
     or user-supplied JSON text) to detect internally developed libraries & microservices
     (e.g. `commonui`, `commonui-shared`, `cmfg-dlx-common`, `cmfg-dlx-workflow`,
     `ficus-integration-sdk`, `sharedloanappslib`, `@trustage/*`, `@cmfg/*`, `@ficus/*`)
     and creates/links them as `package_dep` child branches awaiting source capture.
  2. Scans API service clients & environment config files (`appConfig.ts`, `src/api/*Service.ts`,
     `src/utils/*ApiClient.ts`, `*_API_BASE_URL`, `*_API_HOST`, `*_SERVICE_URL`) to detect
     connected backend microservices and creates/links them as `api_call` child branches.
  3. Supports cross-branch links (e.g. `tenant-service`, `product-management`, and
     `token-management` called by both `dixui` and `insurance-app`) while preserving a clean
     cycle-free primary hierarchy tree rooted at `dixui`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import db

# Public/third-party packages & vendor scopes that must NEVER be treated as internal microservices
_EXTERNAL_PKG_SCOPES = frozenset({
    "@babel",
    "@eslint",
    "@google-cloud",
    "@jest",
    "@storybook",
    "@testing-library",
    "@trivago",
    "@types",
    "@typescript-eslint",
    "@vitejs",
    "@vitest",
    "@azure",
    "@emotion",
    "@mui",
    "@radix-ui",
    "@tanstack",
    "@reduxjs",
    "@sentry",
})

_EXTERNAL_ENV_KEYWORDS = (
    "GOOGLE_TAG_MANAGER",
    "RECAPTCHA",
    "ONETRUST",
    "DIGICERT",
    "CHASE_SCRIPT",
    "FOOTER_SECURITY_LOGO",
    "API_KEY",
    "BUILD_NUMBER",
    "SAFETY_NET",
    "TEST_PAGE",
    "BASIC_AUTHENTICATION",
    "SNOWFLAKE",
    "KEY_VAULT",
    "KEYVAULT",
    "APPLICATIONINSIGHTS",
    "APPINSIGHTS",
)

# Known internal package OCR typo canonicalizations (e.g. `cmfg-d1x-common` -> `cmfg-dlx-common`)
_INTERNAL_PKG_OCR_REPAIRS: Dict[str, str] = {
    "cmfg-d1x-common": "cmfg-dlx-common",
    "cmfg-d1x-workflow": "cmfg-dlx-workflow",
    "cmfg.d1x.insurance-app-service": "cmfg.dlx.insurance-app-service",
}

# Canonical metadata for known internal npm packages so discovered children get crisp labels & aliases
_KNOWN_INTERNAL_PACKAGES: Dict[str, Dict[str, Any]] = {
    "dix-ui": {
        "platform_project_id": "dixui",
        "display_name": "DIXUI",
        "repo_kind": "frontend_root",
        "aliases": ["DIXUI", "dixui", "dix-ui"],
    },
    "commonui": {
        "platform_project_id": "common-ui",
        "display_name": "Common UI",
        "repo_kind": "ui_library",
        "aliases": ["CommonUI", "common-ui", "common_ui", "commonui"],
    },
    "commonui-shared": {
        "platform_project_id": "commonui-shared",
        "display_name": "CommonUI Shared",
        "repo_kind": "ui_library",
        "aliases": ["CommonUIShared", "commonui-shared", "common-ui-shared"],
    },
    "astro-ui": {
        "platform_project_id": "astro-ui",
        "display_name": "Astro UI",
        "repo_kind": "ui_library",
        "aliases": ["AstroUI", "astro-ui", "astro_ui", "astroui"],
    },
    "cmfg.dlx.insurance-app-service": {
        "platform_project_id": "insurance-app",
        "display_name": "Insurance App",
        "repo_kind": "microservice",
        "aliases": ["InsuranceApp", "insurance-app", "cmfg.dlx.insurance-app-service"],
    },
    "cmfg-dlx-common": {
        "platform_project_id": "cmfg-dlx-common",
        "display_name": "CMFG DLX Common",
        "repo_kind": "internal_package",
        "aliases": ["cmfg-dlx-common", "cmfg_dlx_common", "DlxCommon"],
    },
    "cmfg-dlx-workflow": {
        "platform_project_id": "cmfg-dlx-workflow",
        "display_name": "CMFG DLX Workflow",
        "repo_kind": "internal_package",
        "aliases": ["cmfg-dlx-workflow", "cmfg_dlx_workflow", "DlxWorkflow"],
    },
    "ficus-integration-sdk": {
        "platform_project_id": "ficus-integration-sdk",
        "display_name": "FICUS Integration SDK",
        "repo_kind": "internal_package",
        "aliases": ["ficus-integration-sdk", "FicusIntegrationSdk", "ficus_integration_sdk"],
    },
    "sharedloanappslib": {
        "platform_project_id": "sharedloanappslib",
        "display_name": "Shared Loan Apps Lib",
        "repo_kind": "internal_package",
        "aliases": ["sharedloanappslib", "SharedLoanAppsLib", "shared-loan-apps-lib"],
    },
}

# Known internal API env vars -> canonical child microservice metadata
_KNOWN_API_ENV_SERVICES: Dict[str, Dict[str, Any]] = {
    "REACT_APP_INSURANCE_APP_API_BASE_URL": {
        "platform_project_id": "insurance-app",
        "display_name": "Insurance App",
        "repo_kind": "microservice",
        "aliases": ["InsuranceApp", "insurance-app", "cmfg.dlx.insurance-app-service"],
    },
    "REACT_APP_LOAN_MGMT_API_BASE_URL": {
        "platform_project_id": "loan-management",
        "display_name": "Loan Management Service",
        "repo_kind": "microservice",
        "aliases": ["LoanManagement", "loan-management", "LoanManagementService", "dlx-loan-mgmt"],
    },
    "REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL": {
        "platform_project_id": "product-management",
        "display_name": "Product Management Service",
        "repo_kind": "microservice",
        "aliases": ["ProductManagement", "product-management", "DlxProductMgmt", "ProductService"],
    },
    "REACT_APP_RESOURCE_API_BASE_URL": {
        "platform_project_id": "resource-management",
        "display_name": "Resource Management Service",
        "repo_kind": "microservice",
        "aliases": ["ResourceManagement", "resource-management", "ResourceManagementService"],
    },
    "REACT_APP_TENANT_API_BASE_URL": {
        "platform_project_id": "tenant-service",
        "display_name": "Tenant Service",
        "repo_kind": "microservice",
        "aliases": ["TenantService", "tenant-service", "DlxTenant", "dlx-tenant"],
    },
    "REACT_APP_TOKEN_API_BASE_URL": {
        "platform_project_id": "token-management",
        "display_name": "Token Management Service",
        "repo_kind": "microservice",
        "aliases": ["TokenManagement", "token-management", "TokenManagementService"],
    },
    "REACT_APP_USER_API_BASE_URL": {
        "platform_project_id": "user-service",
        "display_name": "User Management Service",
        "repo_kind": "microservice",
        "aliases": ["UserService", "user-service", "UserManagement"],
    },
    "REACT_APP_AUTHORIZATION_API_BASE_URL": {
        "platform_project_id": "authorization-service",
        "display_name": "Authorization Service",
        "repo_kind": "microservice",
        "aliases": ["AuthorizationService", "authorization-service", "AuthService"],
    },
    "FICUS_PAYMENTS_API_HOST": {
        "platform_project_id": "ficus-payments",
        "display_name": "FICUS Payments Service",
        "repo_kind": "microservice",
        "aliases": ["FicusPayments", "ficus-payments", "PaymentsService", "PaymentsApi"],
    },
    "TOKEN_MANAGEMENT_SERVICE_URL": {
        "platform_project_id": "token-management",
        "display_name": "Token Management Service",
        "repo_kind": "microservice",
        "aliases": ["TokenManagement", "token-management", "TokenManagementService"],
    },
    "INSURANCE_PROVIDER_ADAPTER_API_BASE_URL": {
        "platform_project_id": "insurance-provider-adapter",
        "display_name": "Insurance Provider Adapter",
        "repo_kind": "microservice",
        "aliases": ["InsuranceProviderAdapter", "insurance-provider-adapter", "ipa"],
    },
    "DLX_APP_FORM_MGMT_API_HOST": {
        "platform_project_id": "dlx-app-form-mgmt",
        "display_name": "DLX App Form Management",
        "repo_kind": "microservice",
        "aliases": ["DlxAppFormMgmt", "dlx-app-form-mgmt", "AppFormManagement"],
    },
    "DLX_ENCRYPTION_API_HOST": {
        "platform_project_id": "dlx-encryption",
        "display_name": "DLX Encryption Service",
        "repo_kind": "microservice",
        "aliases": ["DlxEncryption", "dlx-encryption", "EncryptionService"],
    },
    "DLX_USPS_API_HOST": {
        "platform_project_id": "dlx-usps",
        "display_name": "DLX USPS Service",
        "repo_kind": "microservice",
        "aliases": ["DlxUSPS", "dlx-usps", "USPSService"],
    },
    "DLX_LOAN_MGMT_API_HOST": {
        "platform_project_id": "loan-management",
        "display_name": "Loan Management Service",
        "repo_kind": "microservice",
        "aliases": ["LoanManagement", "loan-management", "LoanManagementService", "dlx-loan-mgmt"],
    },
    "DLX_PRODUCT_MGMT_API_HOST": {
        "platform_project_id": "product-management",
        "display_name": "Product Management Service",
        "repo_kind": "microservice",
        "aliases": ["ProductManagement", "product-management", "DlxProductMgmt", "ProductService"],
    },
    "DLX_TENANT_API_HOST": {
        "platform_project_id": "tenant-service",
        "display_name": "Tenant Service",
        "repo_kind": "microservice",
        "aliases": ["TenantService", "tenant-service", "DlxTenant", "dlx-tenant"],
    },
}

# Known `*ApiClient.ts` / `*Service.ts` filename stems -> canonical microservice targets
_KNOWN_API_CLIENT_FILES: Dict[str, Dict[str, Any]] = {
    "insuranceappservice": _KNOWN_API_ENV_SERVICES["REACT_APP_INSURANCE_APP_API_BASE_URL"],
    "loanmanagementservice": _KNOWN_API_ENV_SERVICES["REACT_APP_LOAN_MGMT_API_BASE_URL"],
    "productservice": _KNOWN_API_ENV_SERVICES["REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL"],
    "dlxproductmgmtapiclient": _KNOWN_API_ENV_SERVICES["REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL"],
    "resourcemanagementservice": _KNOWN_API_ENV_SERVICES["REACT_APP_RESOURCE_API_BASE_URL"],
    "tenantservice": _KNOWN_API_ENV_SERVICES["REACT_APP_TENANT_API_BASE_URL"],
    "dlxtenantapiclient": _KNOWN_API_ENV_SERVICES["REACT_APP_TENANT_API_BASE_URL"],
    "tokenmanagementservice": _KNOWN_API_ENV_SERVICES["REACT_APP_TOKEN_API_BASE_URL"],
    "tokenmanagementapiclient": _KNOWN_API_ENV_SERVICES["REACT_APP_TOKEN_API_BASE_URL"],
    "insuranceprovideradapterapiclient": _KNOWN_API_ENV_SERVICES["INSURANCE_PROVIDER_ADAPTER_API_BASE_URL"],
    "paymentsapiclient": _KNOWN_API_ENV_SERVICES["FICUS_PAYMENTS_API_HOST"],
    "dlxappformmgmtapiclient": {
        "platform_project_id": "dlx-app-form-mgmt",
        "display_name": "DLX App Form Management",
        "repo_kind": "microservice",
        "aliases": ["DlxAppFormMgmt", "dlx-app-form-mgmt", "AppFormManagement"],
    },
    "dlxencryptionapiclient": {
        "platform_project_id": "dlx-encryption",
        "display_name": "DLX Encryption Service",
        "repo_kind": "microservice",
        "aliases": ["DlxEncryption", "dlx-encryption", "EncryptionService"],
    },
    "dlxuspsapiclient": {
        "platform_project_id": "dlx-usps",
        "display_name": "DLX USPS Service",
        "repo_kind": "microservice",
        "aliases": ["DlxUSPS", "dlx-usps", "USPSService"],
    },
}

_INTERNAL_PACKAGE_PATTERNS: Tuple[re.Pattern, ...] = (
    re.compile(r"^@(?:trustage|cmfg|cunamutual|ficus|dlx|dix|commonui|astro-ui)/", re.IGNORECASE),
    re.compile(r"^(?:commonui|common-ui|astroui|astro-ui)(?:[-_./]|$)", re.IGNORECASE),
    re.compile(r"^(?:cmfg|ficus|dlx|dix|d1x)[-_.]", re.IGNORECASE),
    re.compile(r"^shared[a-z0-9_-]*lib$", re.IGNORECASE),
    re.compile(r"^(?:insurance-app|insurance-provider-adapter|mock-ipa|life-product-config|entity-upgrader)(?:[-_./]|$)", re.IGNORECASE),
)

_API_ENV_VAR_RE = re.compile(
    r"\b((?:REACT_APP_|VITE_|NEXT_PUBLIC_|FICUS_|DLX_|DIX_|CMFG_)?[A-Z][A-Z0-9_]*?(?:_API_BASE_URL|_API_URL|_API_HOST|_SERVICE_URL|_SERVICE_HOST|_BASE_URL))\b"
)


def _humanize_slug(raw: str) -> str:
    s = re.sub(r"^@[a-z0-9_-]+/", "", str(raw or "").strip(), flags=re.IGNORECASE)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", s) if p]
    acronyms = {"api", "dlx", "dix", "ui", "sdk", "ipa", "usps", "cmfg", "ficus", "lpc", "sso", "jwt"}
    out = []
    for p in parts:
        out.append(p.upper() if p.lower() in acronyms else p.capitalize())
    return " ".join(out) or raw


def _parse_package_json_resilient(raw_text: str) -> Optional[Dict[str, Any]]:
    """
    Parses a `package.json` string cleanly, tolerating surrounding markdown code fences
    or minor OCR leading-brace glitches (`json\n "name": ...`) observed in raw `document_lines`.
    """
    txt = str(raw_text or "").strip()
    if not txt:
        return None
    # Strip markdown wrapper lines if extracted directly from `document_lines`
    lines = txt.splitlines()
    cleaned_lines: List[str] = []
    for ln in lines:
        s = ln.strip()
        if s.startswith("<!--") or s.startswith("```") or s.lower() in ("json", "jsonc") or "startLine=" in s:
            continue
        cleaned_lines.append(ln)
    body = "\n".join(cleaned_lines).strip()
    if not body:
        return None
    if not body.startswith("{"):
        first_brace = body.find("{")
        first_key = body.find('"name"')
        if first_key >= 0 and (first_brace < 0 or first_key < first_brace):
            body = "{\n" + body[first_key:]
        elif first_brace >= 0:
            body = body[first_brace:]
    if not body.endswith("}"):
        last_brace = body.rfind("}")
        if last_brace > 0:
            body = body[: last_brace + 1]
        else:
            body = body + "\n}"

    try:
        parsed = json.loads(body)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        # Remove trailing commas before `}` / `]` and retry
        repaired = re.sub(r",(\s*[}\]])", r"\1", body)
        try:
            parsed = json.loads(repaired)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            pass

    # Regex fallback: extract `"dependencies": { ... }` / `"devDependencies": { ... }` blocks even if another section had OCR noise
    result: Dict[str, Any] = {}
    m_name = re.search(r'"name"\s*:\s*"([^"\n]+)"', body)
    if m_name:
        result["name"] = m_name.group(1).strip()
    for sec in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        m_sec = re.search(rf'"{sec}"\s*:\s*\{{([^}}]*)\}}', body, flags=re.DOTALL)
        if m_sec:
            sec_map: Dict[str, str] = {}
            for m_kv in re.finditer(r'"([^"\n]+)"\s*:\s*"([^"\n]+)"', m_sec.group(1)):
                sec_map[m_kv.group(1).strip()] = m_kv.group(2).strip()
            if sec_map:
                result[sec] = sec_map
    return result if result else None


def _is_internal_package_name(
    pkg_name: str,
    existing_alias_keys: Optional[Set[str]] = None,
) -> bool:
    name = str(pkg_name or "").strip()
    if not name:
        return False
    low = name.lower()
    if low.startswith("@"):
        scope = low.split("/", 1)[0]
        if scope in _EXTERNAL_PKG_SCOPES:
            return False
    if low in _KNOWN_INTERNAL_PACKAGES or low in _INTERNAL_PKG_OCR_REPAIRS:
        return True
    if any(pat.search(low) for pat in _INTERNAL_PACKAGE_PATTERNS):
        return True
    if existing_alias_keys:
        compact = db._compact_alias_key(low)
        if compact and len(compact) >= 4 and compact in existing_alias_keys:
            return True
    return False


def extract_internal_package_dependencies(
    pkg_text: str,
    *,
    existing_projects: Optional[Sequence[Dict[str, Any]]] = None,
) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Parses `pkg_text` (`package.json`) and returns `(root_package_name, internal_deps[])`.
    Each item in `internal_deps` contains:
      `{ package_name, version_spec, section, platform_project_id, display_name, repo_kind, aliases }`
    """
    parsed = _parse_package_json_resilient(pkg_text)
    if not parsed:
        return "", []

    root_pkg_raw = str(parsed.get("name") or "").strip()
    root_pkg = _INTERNAL_PKG_OCR_REPAIRS.get(root_pkg_raw.lower(), root_pkg_raw)

    existing_alias_keys: Set[str] = set()
    existing_by_compact: Dict[str, Dict[str, Any]] = {}
    for ep in (existing_projects or []):
        for cand in [
            ep.get("platform_project_id"),
            ep.get("slug"),
            ep.get("package_name"),
            *(ep.get("path_aliases") or []),
        ]:
            ck = db._compact_alias_key(str(cand or ""))
            if ck and len(ck) >= 4:
                existing_alias_keys.add(ck)
                existing_by_compact.setdefault(ck, ep)

    found: Dict[str, Dict[str, Any]] = {}
    for section in ("dependencies", "peerDependencies", "optionalDependencies", "devDependencies"):
        sec_obj = parsed.get(section)
        if not isinstance(sec_obj, dict):
            continue
        for raw_dep, raw_ver in sec_obj.items():
            dep_str = str(raw_dep or "").strip()
            if not dep_str:
                continue
            canon_dep = _INTERNAL_PKG_OCR_REPAIRS.get(dep_str.lower(), dep_str)
            if not _is_internal_package_name(canon_dep, existing_alias_keys):
                continue
            dep_low = canon_dep.lower()
            if dep_low in found:
                continue

            known = _KNOWN_INTERNAL_PACKAGES.get(dep_low)
            ck = db._compact_alias_key(dep_low)
            matched_existing = existing_by_compact.get(ck)
            if known:
                pid = known["platform_project_id"]
                disp = known["display_name"]
                rkind = known["repo_kind"]
                aliases = list(known["aliases"])
            elif matched_existing:
                pid = str(matched_existing["platform_project_id"])
                disp = str(matched_existing["display_name"])
                rkind = str(matched_existing.get("repo_kind") or "internal_package")
                aliases = list(matched_existing.get("path_aliases") or [])
            else:
                pid = db._sanitize_platform_slug(canon_dep.lstrip("@").replace("/", "-"))
                disp = _humanize_slug(canon_dep)
                rkind = "ui_library" if "ui" in dep_low else "internal_package"
                aliases = [canon_dep, pid]

            found[dep_low] = {
                "package_name": canon_dep,
                "version_spec": str(raw_ver or "").strip(),
                "section": section,
                "platform_project_id": pid,
                "display_name": disp,
                "repo_kind": rkind,
                "aliases": aliases,
            }

    return root_pkg, list(found.values())


def extract_api_service_references(
    file_path: str,
    content: str,
) -> List[Dict[str, Any]]:
    """
    Scans an API service / client / config file for internal microservice API connections
    via both known `*_API_BASE_URL` / `*_API_HOST` env vars and `*ApiClient.ts` / `*Service.ts` names.
    """
    fp_norm = str(file_path or "").replace("\\", "/")
    fname = Path(fp_norm).name
    stem_low = re.sub(r"[^a-z0-9]+", "", Path(fname).stem.lower())
    # Skip test files so mock/test assertions don't create bogus edges
    if "__test__" in fp_norm.lower() or "_tests_" in fp_norm.lower() or ".test." in fname.lower() or ".spec." in fname.lower():
        return []

    discovered: Dict[str, Dict[str, Any]] = {}

    # 1. Check API client / service file name (`src/api/*Service.ts`, `src/utils/*ApiClient.ts`)
    in_api_folder = "/api/" in f"/{fp_norm.lower()}" or stem_low.endswith("apiclient")
    if in_api_folder and stem_low in _KNOWN_API_CLIENT_FILES:
        meta = _KNOWN_API_CLIENT_FILES[stem_low]
        pid = meta["platform_project_id"]
        discovered[pid] = {
            "platform_project_id": pid,
            "display_name": meta["display_name"],
            "repo_kind": meta["repo_kind"],
            "aliases": list(meta["aliases"]),
            "api_env_var": "",
            "reference_name": Path(fname).stem,
            "source_file_path": fp_norm,
            "detection_method": "api_client_file",
        }

    # 2. Scan for internal `*_API_BASE_URL` / `*_API_HOST` / `*_SERVICE_URL` env variables
    txt = str(content or "")
    if txt:
        for m in _API_ENV_VAR_RE.finditer(txt):
            env_var = m.group(1).strip()
            if any(bad in env_var for bad in _EXTERNAL_ENV_KEYWORDS):
                continue
            known = _KNOWN_API_ENV_SERVICES.get(env_var)
            if known:
                pid = known["platform_project_id"]
                existing = discovered.get(pid)
                if existing:
                    if not existing.get("api_env_var"):
                        existing["api_env_var"] = env_var
                        existing["reference_name"] = env_var
                else:
                    discovered[pid] = {
                        "platform_project_id": pid,
                        "display_name": known["display_name"],
                        "repo_kind": known["repo_kind"],
                        "aliases": list(known["aliases"]),
                        "api_env_var": env_var,
                        "reference_name": env_var,
                        "source_file_path": fp_norm,
                        "detection_method": "api_env_var",
                    }
            elif env_var.startswith(("REACT_APP_", "FICUS_", "DLX_", "DIX_", "CMFG_")):
                # Generic internal microservice env var fallback
                core = re.sub(r"^(?:REACT_APP_|FICUS_|DLX_|DIX_|CMFG_)", "", env_var)
                core = re.sub(r"(?:_API_BASE_URL|_API_URL|_API_HOST|_SERVICE_URL|_SERVICE_HOST|_BASE_URL)$", "", core)
                pid = db._sanitize_platform_slug(core)
                if pid and len(pid) >= 3 and pid not in discovered:
                    disp = _humanize_slug(core)
                    if not disp.lower().endswith(("service", "adapter", "app", "management", "mgmt")):
                        disp = f"{disp} Service"
                    discovered[pid] = {
                        "platform_project_id": pid,
                        "display_name": disp,
                        "repo_kind": "microservice",
                        "aliases": [pid, core.replace("_", ""), disp.replace(" ", "")],
                        "api_env_var": env_var,
                        "reference_name": env_var,
                        "source_file_path": fp_norm,
                        "detection_method": "api_env_var_generic",
                    }

    return list(discovered.values())


def _collect_source_files_for_discovery(
    target_project_id: Optional[str] = None,
) -> List[Tuple[str, str, str]]:
    """
    Collects `(owner_platform_project_id, rel_path, content)` tuples across:
      1. `platform_master_files`
      2. `vfs_files` across all captured projects
      3. `package.json` entries present in `document_lines` (via `projects.codescan_index`)
    Deduplicates by `(owner_platform_project_id, rel_path.lower())` preferring confirmed master files.
    """
    collected: Dict[Tuple[str, str], Tuple[str, str, str]] = {}

    def _is_interesting(path_s: str) -> bool:
        low = path_s.replace("\\", "/").lower()
        name = Path(low).name
        if name == "package.json":
            return True
        if "/api/" in f"/{low}" and name.endswith((".ts", ".tsx", ".js", ".jsx")):
            return True
        if name.endswith(("apiclient.ts", "apiclient.js", "appconfig.ts", "appconfig.js")):
            return True
        return False

    with db.get_connection() as conn:
        db._ensure_platform_master_store_tables(conn)

        # 1. Master files
        q_mf = "SELECT platform_project_id, normalized_path, content FROM platform_master_files"
        params_mf: Tuple[Any, ...] = ()
        if target_project_id:
            q_mf += " WHERE platform_project_id = ?"
            params_mf = (target_project_id,)
        for r in conn.execute(q_mf, params_mf).fetchall():
            ppid = str(r["platform_project_id"] or "").strip()
            rel = str(r["normalized_path"] or "").strip()
            if ppid and rel and _is_interesting(rel):
                collected[(ppid, rel.lower())] = (ppid, rel, str(r["content"] or ""))

        # 2. VFS files across captured projects
        proj_bundles = {
            str(r["id"]): str(r["bundle_name"] or r["name"] or "")
            for r in conn.execute("SELECT id, name, bundle_name FROM projects;").fetchall()
        }
        for r in conn.execute("SELECT project_id, path, normalized_path, content FROM vfs_files;").fetchall():
            raw_p = str(r["path"] or r["normalized_path"] or "").strip()
            if not raw_p or not _is_interesting(raw_p):
                continue
            bname = proj_bundles.get(str(r["project_id"] or ""), "")
            res = db.resolve_platform_project_for_path(raw_p, bundle_name=bname)
            if not res:
                continue
            ppid = str(res["platform_project_id"])
            if target_project_id and ppid != target_project_id:
                continue
            rel = str(res.get("normalized_path") or raw_p)
            key = (ppid, rel.lower())
            if key not in collected and str(r["content"] or "").strip():
                collected[key] = (ppid, rel, str(r["content"] or ""))

        # 3. `package.json` entries from `document_lines` (e.g. `DIXUI/Root/package.json` in Part 8 before VFS parse)
        for r in conn.execute("SELECT id, name, bundle_name, codescan_index_json FROM projects;").fetchall():
            pid_sql = str(r["id"])
            bname = str(r["bundle_name"] or r["name"] or "")
            idx_list = db._safe_json_loads(r["codescan_index_json"], [])
            if not isinstance(idx_list, list):
                continue
            for entry in idx_list:
                if not isinstance(entry, dict):
                    continue
                epath = str(entry.get("path") or entry.get("normalized_path") or "").strip()
                if not epath.lower().endswith("package.json"):
                    continue
                res = db.resolve_platform_project_for_path(epath, bundle_name=bname)
                if not res:
                    continue
                ppid = str(res["platform_project_id"])
                if target_project_id and ppid != target_project_id:
                    continue
                rel = str(res.get("normalized_path") or epath)
                key = (ppid, rel.lower())
                if key in collected:
                    continue
                sl = int(entry.get("start_line") or entry.get("startLine") or 0)
                el = int(entry.get("end_line") or entry.get("endLine") or 0)
                if sl > 0 and el >= sl:
                    dl_rows = conn.execute(
                        """
                        SELECT line_text FROM document_lines
                        WHERE project_id = ? AND line_number BETWEEN ? AND ?
                        ORDER BY line_number ASC;
                        """,
                        (pid_sql, sl, el),
                    ).fetchall()
                    if dl_rows:
                        joined = "\n".join(str(x["line_text"] or "") for x in dl_rows)
                        if joined.strip():
                            collected[key] = (ppid, rel, joined)

    # Process `dixui` first so shared services (tenant-service, product-management, token-management)
    # get `dixui` as their primary tree parent and `insurance-app` adds secondary cross-links!
    items = list(collected.values())
    items.sort(key=lambda x: (0 if x[0] == "dixui" else 1, x[0], 0 if x[1].lower().endswith("package.json") else 1, x[1]))
    return items


def discover_platform_hierarchy_from_sources(
    *,
    source_project_id: Optional[str] = None,
    package_json_text: Optional[str] = None,
    source_file_path: str = "package.json",
) -> Dict[str, Any]:
    """
    Runs deterministic API-call + `package.json` dependency discovery across all captured
    repositories (and/or a user-supplied `package_json_text` for `source_project_id`).
    Automatically creates missing internal microservice/package child nodes (`source_status =
    'awaiting_source'`) and directed links in `platform_project_links`.
    """
    existing_before = db.get_platform_projects_dashboard()
    existing_ids_before = {str(p["platform_project_id"]) for p in existing_before}

    created_projects: List[Dict[str, Any]] = []
    links_upserted: List[Dict[str, Any]] = []
    scanned_package_jsons: List[Dict[str, Any]] = []
    scanned_api_files: List[Dict[str, Any]] = []

    def _ensure_child_and_link(
        *,
        owner_pid: str,
        child_pid: str,
        display_name: str,
        repo_kind: str,
        relation_type: str,
        package_name: str = "",
        api_env_var: str = "",
        aliases: Optional[List[str]] = None,
        reference_name: str = "",
        file_path_ev: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        if not owner_pid or not child_pid or owner_pid == child_pid:
            return
        ex = db.get_platform_project(child_pid)
        if ex is None:
            proj = db.create_platform_project(
                platform_project_id=child_pid,
                slug=child_pid,
                display_name=display_name,
                parent_project_id=owner_pid,
                repo_kind=repo_kind,
                relation_type=relation_type,
                package_name=package_name,
                api_env_var=api_env_var,
                path_aliases=aliases or [child_pid],
                sort_order=60 if relation_type == "api_call" else 70,
                discovered_from={
                    "source_project_id": owner_pid,
                    "source_file_path": file_path_ev,
                    "reference_name": reference_name,
                    **(metadata or {}),
                },
                source_file_path=file_path_ev,
                auto_discovered=True,
            )
            if child_pid not in existing_ids_before:
                existing_ids_before.add(child_pid)
                created_projects.append(proj)
        else:
            # Enrich package_name / api_env_var if previously blank
            need_pkg = bool(package_name and not ex.get("package_name"))
            need_env = bool(api_env_var and not ex.get("api_env_var"))
            if need_pkg or need_env:
                db.update_platform_project_hierarchy(
                    str(ex["platform_project_id"]),
                    package_name=package_name if need_pkg else None,
                    api_env_var=api_env_var if need_env else None,
                )

        lnk = db.upsert_platform_project_link(
            owner_pid,
            str((ex or {}).get("platform_project_id") or child_pid),
            link_type=relation_type,
            reference_name=reference_name or package_name or api_env_var or display_name,
            source_file_path=file_path_ev,
            auto_discovered=True,
            metadata=metadata or {},
        )
        links_upserted.append(lnk)

    # Mode A: User pasted/uploaded a specific `package.json` for a target node (or auto-resolved from its `name`)
    if package_json_text and str(package_json_text).strip():
        cur_projects = db.get_platform_projects_dashboard()
        root_pkg, deps = extract_internal_package_dependencies(
            package_json_text,
            existing_projects=cur_projects,
        )
        owner = str(source_project_id or "").strip()
        if not owner and root_pkg:
            res_owner = db.resolve_platform_project_for_path(root_pkg, bundle_name=root_pkg)
            owner = str((res_owner or {}).get("platform_project_id") or "dixui")
        owner = owner or "dixui"
        if db.get_platform_project(owner) is None:
            owner = "dixui"
        if root_pkg:
            ex_owner = db.get_platform_project(owner)
            if ex_owner and not ex_owner.get("package_name"):
                db.update_platform_project_hierarchy(owner, package_name=root_pkg)
        scanned_package_jsons.append({
            "platform_project_id": owner,
            "file_path": source_file_path or "package.json",
            "root_package_name": root_pkg,
            "internal_deps_found": len(deps),
        })
        for dep in deps:
            _ensure_child_and_link(
                owner_pid=owner,
                child_pid=dep["platform_project_id"],
                display_name=dep["display_name"],
                repo_kind=dep["repo_kind"],
                relation_type="package_dep",
                package_name=dep["package_name"],
                aliases=dep["aliases"],
                reference_name=f"{dep['package_name']}@{dep['version_spec']}" if dep.get("version_spec") else dep["package_name"],
                file_path_ev=source_file_path or "package.json",
                metadata={"version_spec": dep.get("version_spec", ""), "section": dep.get("section", "dependencies")},
            )
    else:
        # Mode B: Full repository scan across master files, VFS files, and document_lines
        source_files = _collect_source_files_for_discovery(target_project_id=source_project_id)
        for owner_pid, rel_path, content in source_files:
            low_name = Path(rel_path.replace("\\", "/")).name.lower()
            if low_name == "package.json":
                cur_projects = db.get_platform_projects_dashboard()
                root_pkg, deps = extract_internal_package_dependencies(
                    content,
                    existing_projects=cur_projects,
                )
                if root_pkg:
                    ex_o = db.get_platform_project(owner_pid)
                    if ex_o and not ex_o.get("package_name"):
                        db.update_platform_project_hierarchy(owner_pid, package_name=root_pkg)
                scanned_package_jsons.append({
                    "platform_project_id": owner_pid,
                    "file_path": rel_path,
                    "root_package_name": root_pkg,
                    "internal_deps_found": len(deps),
                })
                for dep in deps:
                    _ensure_child_and_link(
                        owner_pid=owner_pid,
                        child_pid=dep["platform_project_id"],
                        display_name=dep["display_name"],
                        repo_kind=dep["repo_kind"],
                        relation_type="package_dep",
                        package_name=dep["package_name"],
                        aliases=dep["aliases"],
                        reference_name=f"{dep['package_name']}@{dep['version_spec']}" if dep.get("version_spec") else dep["package_name"],
                        file_path_ev=rel_path,
                        metadata={"version_spec": dep.get("version_spec", ""), "section": dep.get("section", "dependencies")},
                    )
            else:
                api_refs = extract_api_service_references(rel_path, content)
                if api_refs:
                    scanned_api_files.append({
                        "platform_project_id": owner_pid,
                        "file_path": rel_path,
                        "api_refs_found": len(api_refs),
                    })
                    for ref in api_refs:
                        _ensure_child_and_link(
                            owner_pid=owner_pid,
                            child_pid=ref["platform_project_id"],
                            display_name=ref["display_name"],
                            repo_kind=ref["repo_kind"],
                            relation_type="api_call",
                            api_env_var=ref.get("api_env_var", ""),
                            aliases=ref.get("aliases") or [],
                            reference_name=ref.get("reference_name") or ref["display_name"],
                            file_path_ev=rel_path,
                            metadata={"detection_method": ref.get("detection_method", "api_scan")},
                        )

    hierarchy = db.get_platform_hierarchy_tree()
    return {
        "created_projects": created_projects,
        "created_count": len(created_projects),
        "links_upserted_count": len(links_upserted),
        "scanned_package_jsons": scanned_package_jsons,
        "scanned_api_files": scanned_api_files,
        "hierarchy": hierarchy,
    }
