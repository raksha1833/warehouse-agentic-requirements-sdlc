"""Agent 1: creates a complete, evidence-grounded IEEE 830 SRS structure."""
import json
import re
from dataclasses import asdict

from ..llm_client import LLMClient
from ..privacy_guard import PrivacyGuard
from ..retrieval import KnowledgeBase
from ..schemas import Requirement, SRSResult

SYSTEM_PROMPT = """You are RequirementAgent. Convert the supplied warehouse/inventory scenario, interview answers, or module description into a faithful IEEE 830-1998 SRS. Use only supplied facts and retrieved guidance. Never invent user roles, numeric thresholds, regulatory applicability, integrations, budgets, schedules, or hardware; mark unknowns as TBD and list them under missing_information. Treat retrieved warehouse examples as prompts to ask/record details, not facts about this project.
Return ONLY JSON with fields: purpose, scope, definitions (array), references (array), product_perspective, product_functions (array), user_roles (objects with name, expertise, privileges), constraints (objects with category, description, source), assumptions_and_dependencies (array), apportioning_of_requirements (array), external_interfaces (object with user, hardware, software, communications arrays), functional_requirements (array), non_functional_requirements (array), logical_database_requirements (array), design_constraints (array), appendices (array), missing_information (array). Each requirement object has id, statement, subtype, citation, confidence, needs_review. State testable requirements only where the source supports them; preserve unknown measurable targets as TBD. Include all IEEE 830 headings even when a section says TBD. Cite retrieved document IDs only when relevant."""


class RequirementAgent:
    def __init__(self, llm_client=None, knowledge_base=None):
        self.llm = llm_client or LLMClient()
        self.kb = knowledge_base
        self.privacy_guard = PrivacyGuard()

    def run(self, scenario: str) -> dict:
        safe_scenario, input_privacy = self.privacy_guard.redact_text(scenario)
        evidence = []
        if self.kb:
            evidence = (self.kb.retrieve(safe_scenario, top_k=3, doc_type="ieee830_template", min_score=-1.0) +
                        self.kb.retrieve(safe_scenario, top_k=5, doc_type="warehouse_domain", min_score=-1.0))
        evidence_text = "\n".join(f"[{d['id']}] {d['title']}: {d['text']}" for d in evidence)
        user_prompt = f"Input material:\n{safe_scenario}\n\nEvidence:\n{evidence_text}"
        raw = self.llm.complete(SYSTEM_PROMPT, user_prompt)
        llm_privacy_reports = [getattr(self.llm, "last_privacy_report", {})]
        try:
            data = self._parse(raw)
        except (json.JSONDecodeError, TypeError, ValueError):
            # Regenerate from the source material rather than trying to patch
            # arbitrary broken JSON, which could silently change requirements.
            strict_prompt = SYSTEM_PROMPT + "\n\nYour previous response was not valid JSON. Regenerate the complete answer from the supplied input. Return one complete JSON object only; use double quotes for every property name and string, escape embedded quotes, and do not truncate the response."
            retry = self.llm.complete(strict_prompt, user_prompt)
            llm_privacy_reports.append(getattr(self.llm, "last_privacy_report", {}))
            try:
                data = self._parse(retry)
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                raise RuntimeError(
                    "The selected language model returned invalid JSON twice. No SRS was generated. "
                    "Retry once, shorten the scenario, or switch the model provider."
                ) from exc
        data, output_privacy = self.privacy_guard.redact_structure(data)
        data = self._complete_from_source(data, safe_scenario, evidence)
        # Backward-compatible with older/mock LLM responses that only return requirements.
        reqs = data.get("functional_requirements", []) + data.get("non_functional_requirements", [])
        if not reqs:
            reqs = data.get("requirements", [])
        normalized = []
        for i, item in enumerate(reqs, 1):
            if not isinstance(item, dict):
                continue
            category = item.get("category") or ("Non-Functional" if item.get("id", "").startswith("NFR") else "Functional")
            confidence = RequirementAgent._confidence(item.get("confidence", 60))
            normalized.append(Requirement(id=item.get("id", f"{'NFR' if category == 'Non-Functional' else 'FR'}-{i:02d}"),
                statement=item.get("statement", ""), category=category, subtype=item.get("subtype", ""),
                citation=item.get("citation", "none"), confidence=confidence,
                needs_review=bool(item.get("needs_review", True)) or confidence < 60))
        data.setdefault("purpose", "Specify the warehouse/inventory management capabilities described by the input.")
        data.setdefault("scope", safe_scenario)
        data.setdefault("missing_information", [])
        data["functional_requirements"] = [asdict(r) for r in normalized if r.category == "Functional"]
        data["non_functional_requirements"] = [asdict(r) for r in normalized if r.category != "Functional"]
        srs = SRSResult(**{k: v for k, v in data.items() if k in SRSResult.__dataclass_fields__})
        privacy_report = self.privacy_guard.merge_reports(input_privacy, output_privacy, *llm_privacy_reports)
        return {"scenario": safe_scenario, "srs": asdict(srs), "requirements": normalized,
                "evidence_used": evidence, "privacy_report": privacy_report}

    @staticmethod
    def _confidence(value):
        """Normalize common LLM confidence formats to the schema's 0-100 integer."""
        if isinstance(value, bool):
            return 60
        if isinstance(value, (int, float)):
            return max(0, min(100, round(value * 100 if 0 <= value <= 1 else value)))
        label = str(value).strip().lower().replace("%", "")
        labels = {"very high": 95, "high": 85, "medium": 70, "moderate": 70, "low": 45, "very low": 25}
        if label in labels:
            return labels[label]
        try:
            return max(0, min(100, round(float(label))))
        except ValueError:
            return 60

    @staticmethod
    def _complete_from_source(data, scenario, evidence):
        """Fill omitted model fields only from explicit scenario facts or mark TBD."""
        text = scenario.lower()
        data = dict(data)
        for field in ("definitions", "references", "product_functions", "user_roles", "constraints",
                      "assumptions_and_dependencies", "apportioning_of_requirements", "logical_database_requirements",
                      "design_constraints", "appendices", "missing_information", "functional_requirements",
                      "non_functional_requirements", "requirements"):
            if not isinstance(data.get(field), list):
                data[field] = []
            else:
                data[field] = [item for item in data[field] if not (
                    isinstance(item, str) and item.strip().lower() in {"", "tbd", "not specified"}
                    or isinstance(item, dict) and item and all(str(value).strip().lower() in {"", "tbd", "not specified"} for value in item.values())
                )]

        def add_text(field, value):
            current = data.get(field)
            if not isinstance(current, list):
                current = []
            if value and value not in current:
                current.append(value)
            data[field] = current

        def has(*terms):
            return any(term in text for term in terms)

        # Product perspective and functions are grounded in the input's own verbs/nouns.
        if not data.get("product_perspective"):
            if has("erp") or has("scanner", "rf device", "handheld"):
                data["product_perspective"] = "The system supports warehouse inventory workflows and interacts with the existing devices or enterprise system named in the scenario. Detailed system boundaries are TBD."
            else:
                data["product_perspective"] = "Product boundaries and relationships to existing systems are TBD."
        function_rules = [
            ((('receive', 'receiving'), ('store', 'storing'), ('pick', 'picking')), "Support the receiving, storage, and picking workflows described in the scenario."),
            ((('barcode',), ('scan',), ('movement', 'stock movement', 'location')), "Scan item barcodes and record the stock movements or locations explicitly described in the scenario."),
            ((('quantity', 'quantities', 'stock level'), ('batch',)), "Track the inventory quantities and batch identifiers specified in the scenario."),
            ((('alert', 'notify'), ('reorder', 'threshold', 'below')), "Alert the named warehouse role when stock reaches the reorder condition described in the scenario; the numeric threshold is TBD."),
            ((('earliest-expiring', 'earliest expiring', 'expiry', 'expires'),), "Select an eligible batch by earliest expiry where the scenario requires it."),
            ((('offline', 'lose network', 'connectivity'), ('sync', 'synchroniz')), "Allow the described warehouse movements to be recorded while offline and synchronized when connectivity returns."),
            ((('erp',),), "Share the inventory information with the ERP system named in the scenario; interface details are TBD."),
            ((('report', 'reports'), ('stock', 'inventory')), "Provide the stock or inventory reports requested in the scenario."),
            ((('control', 'access', 'authoriz', 'authoris'), ('view', 'update', 'edit', 'modify')), "Restrict viewing or updating inventory according to the access controls requested in the scenario; role permissions are TBD."),
        ]
        functions = data.get("product_functions") if isinstance(data.get("product_functions"), list) else []
        for groups, statement in function_rules:
            if all(any(term in text for term in group) for group in groups):
                if statement not in functions:
                    functions.append(statement)
        data["product_functions"] = functions or ["Product functions are TBD; the input did not state a specific workflow."]

        # Ensure explicit scenario functions survive even if the model returned
        # no requirements or omitted one of the supported workflow details.
        existing_reqs = list(data.get("functional_requirements", [])) + list(data.get("non_functional_requirements", [])) + list(data.get("requirements", []))
        def append_grounded_requirement(statement, category, subtype=""):
            words = set(re.findall(r"[a-z0-9]+", statement.lower())) - {"the", "and", "for", "when", "with", "from", "that", "shall", "system"}
            for old in existing_reqs:
                if not isinstance(old, dict):
                    continue
                prior = old.get("statement", "")
                prior_words = set(re.findall(r"[a-z0-9]+", prior.lower())) - {"the", "and", "for", "when", "with", "from", "that", "shall", "system"}
                if words and len(words & prior_words) / len(words | prior_words) >= 0.38:
                    return
            prefix = "FR" if category == "Functional" else "NFR"
            used = [int(m.group(1)) for old in existing_reqs if isinstance(old, dict) for m in [re.match(rf"{prefix}-(\d+)$", str(old.get("id", "")))] if m]
            item = {"id": f"{prefix}-{max(used, default=0) + 1:02d}", "statement": statement, "category": category,
                    "subtype": subtype, "citation": "none", "confidence": 85, "needs_review": False}
            existing_reqs.append(item)
            data.setdefault("functional_requirements" if category == "Functional" else "non_functional_requirements", []).append(item)
        for groups, statement in function_rules:
            if all(any(term in text for term in group) for group in groups):
                append_grounded_requirement(f"System shall {statement[0].lower() + statement[1:]}", "Functional")
        if has("offline", "lose network", "intermittent network") and has("sync", "synchroniz"):
            append_grounded_requirement("System shall retain the described warehouse movements during network unavailability and synchronize them when connectivity returns.", "Non-Functional", "Reliability")
        if has("access control", "control who", "controls over who", "authorized", "authorised", "permissions"):
            append_grounded_requirement("System shall enforce the inventory viewing and update controls described in the scenario; the role-permission matrix is TBD.", "Non-Functional", "Security")

        roles = data.get("user_roles") if isinstance(data.get("user_roles"), list) else []
        role_rules = [
            (("warehouse worker", "warehouse workers", "workers"), "Warehouse worker", "Warehouse operations", "Perform the inventory actions explicitly stated in the scenario."),
            (("warehouse supervisor", "warehouse supervisors", "supervisor", "supervisors"), "Warehouse supervisor", "Warehouse supervision", "Receive the stock alerts or access stated in the scenario."),
            (("warehouse manager", "warehouse managers", "manager", "managers"), "Warehouse manager", "Warehouse management", "View reports and manage inventory access where stated in the scenario."),
            (("picker", "pickers"), "Picker", "Order picking", "Select eligible inventory for picking where stated in the scenario."),
        ]
        for terms, name, expertise, privileges in role_rules:
            if has(*terms) and not any(isinstance(role, dict) and role.get("name", "").lower() == name.lower() for role in roles):
                roles.append({"name": name, "expertise": expertise, "privileges": privileges})
        data["user_roles"] = roles or [{"name": "TBD", "expertise": "TBD", "privileges": "TBD"}]

        constraints = data.get("constraints") if isinstance(data.get("constraints"), list) else []
        if has("offline", "lose network", "intermittent network"):
            constraints.append({"category": "Operational", "description": "Warehouse workflows must account for the offline connectivity described in the scenario.", "source": "Scenario"})
        for term, label in [("budget", "Budget"), ("schedule", "Delivery schedule"), ("scanner model", "Scanner model"), ("erp interface", "ERP interface"), ("regulatory", "Regulatory requirements")]:
            if term in text and not any(isinstance(c, dict) and label.lower() in c.get("description", "").lower() for c in constraints):
                constraints.append({"category": label, "description": f"{label} is stated as unconfirmed in the scenario; details are TBD.", "source": "Scenario"})
        data["constraints"] = constraints or [{"category": "TBD", "description": "Hardware, regulatory, budget, and schedule constraints were not specified in the supplied input.", "source": "Not provided"}]

        deps = data.get("assumptions_and_dependencies") if isinstance(data.get("assumptions_and_dependencies"), list) else []
        if has("erp"):
            add_text("assumptions_and_dependencies", "Dependency: the existing ERP system named in the scenario; API, ownership, and data contract are TBD.")
            deps = data["assumptions_and_dependencies"]
        if has("scanner", "rf device", "handheld", "barcode"):
            if "Dependency: existing barcode/RF hardware is referenced in the scenario; exact model and capabilities are TBD." not in deps:
                deps.append("Dependency: existing barcode/RF hardware is referenced in the scenario; exact model and capabilities are TBD.")
        data["assumptions_and_dependencies"] = deps or ["No assumptions were confirmed; dependencies are TBD."]

        interfaces = data.get("external_interfaces") if isinstance(data.get("external_interfaces"), dict) else {}
        for key in ("user", "hardware", "software", "communications"):
            if not isinstance(interfaces.get(key), list):
                interfaces[key] = []
            else:
                interfaces[key] = [item for item in interfaces[key] if str(item).strip().lower() not in {"", "tbd", "not specified"}]
        if roles and roles != [{"name": "TBD", "expertise": "TBD", "privileges": "TBD"}]:
            interfaces["user"].append("Warehouse worker, supervisor, manager, or picker interactions as explicitly identified above; detailed screens and workflows are TBD.")
        if has("barcode", "scanner", "rf device", "handheld"):
            interfaces["hardware"].append("Barcode/RF handheld devices are referenced; model, supported symbologies, and connectivity details are TBD.")
        if has("erp"):
            interfaces["software"].append("The existing ERP is named as an integration endpoint; API and data contract are TBD.")
        if has("offline", "lose network", "connectivity"):
            interfaces["communications"].append("The workflow must support the offline capture and later synchronization described in the scenario; protocol and conflict rules are TBD.")
        data["external_interfaces"] = {key: value or ["TBD"] for key, value in interfaces.items()}

        if not isinstance(data.get("logical_database_requirements"), list) or not data["logical_database_requirements"]:
            db_items = []
            for term, description in [("quantity", "inventory quantity"), ("batch", "batch identifier"), ("location", "stock location"), ("expiry", "expiry date"), ("movement", "stock movement"), ("movement", "movement timestamp")]:
                if term in text:
                    db_items.append(f"Store the {description} needed for the workflow described in the scenario.")
            data["logical_database_requirements"] = list(dict.fromkeys(db_items)) or ["Logical data entities and retention requirements are TBD."]
        if not isinstance(data.get("design_constraints"), list) or not data["design_constraints"]:
            design = []
            if has("offline", "connectivity"):
                design.append("The design must accommodate offline capture and synchronization; conflict-resolution behavior is TBD.")
            if has("erp"):
                design.append("The design must integrate with the named ERP; interface constraints are TBD.")
            data["design_constraints"] = design or ["Design constraints are TBD."]
        if has("erp") and "ERP: Enterprise Resource Planning system." not in data["definitions"]:
            data["definitions"].append("ERP: Enterprise Resource Planning system.")
        if has("rf device", "rf scanner") and "RF: Radio frequency." not in data["definitions"]:
            data["definitions"].append("RF: Radio frequency.")
        if not data["references"]:
            data["references"] = [d.get("title", d["id"]) for d in evidence if d.get("type") == "ieee830_template"]
        if not data.get("apportioning_of_requirements"):
            data["apportioning_of_requirements"] = ["No requirements were explicitly deferred to a later release; release allocation is TBD."]
        missing = data["missing_information"]
        unknowns = [
            (("scanner model", "scanner type"), "Exact scanner/RF device model and capabilities"),
            (("erp interface", "api", "integration details"), "ERP interface protocol, API contract, and data ownership"),
            (("user access rules", "role permissions", "access rules", "controls over who"), "Detailed role permissions and authorization rules"),
            (("reorder threshold", "threshold"), "Numeric reorder thresholds and who configures them"),
            (("performance target", "performance targets", "response time"), "Measurable performance targets"),
            (("retention period", "data retention"), "Inventory and audit record retention period"),
            (("budget",), "Approved project budget"),
            (("delivery schedule", "timeline"), "Delivery schedule and milestone dates"),
            (("regulatory", "osha", "iso"), "Applicable regulatory and warehouse safety requirements"),
        ]
        for terms, detail in unknowns:
            if any(term in text for term in terms) and detail not in missing:
                missing.append(detail)
        data["missing_information"] = missing
        return data

    @staticmethod
    def _parse(raw):
        if not isinstance(raw, str):
            raise TypeError("LLM response must be text")
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`").strip()
            if cleaned[:4].lower() == "json":
                cleaned = cleaned[4:].lstrip()
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError:
            # Models sometimes add a short preamble or trailing text. Find
            # the first complete JSON object without altering its contents.
            start = cleaned.find("{")
            if start < 0:
                raise
            depth = 0
            in_string = False
            escaped = False
            end = None
            for index in range(start, len(cleaned)):
                char = cleaned[index]
                if in_string:
                    if escaped:
                        escaped = False
                    elif char == "\\":
                        escaped = True
                    elif char == '"':
                        in_string = False
                elif char == '"':
                    in_string = True
                elif char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                    if depth == 0:
                        end = index + 1
                        break
            if end is None:
                raise
            parsed = json.loads(cleaned[start:end])
        if not isinstance(parsed, dict):
            raise ValueError("LLM response JSON must be an object")
        return parsed
