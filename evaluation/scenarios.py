"""
Hand-authored evaluation scenarios for Phase 7 (step 19).

Each scenario pairs a plain-language module description with a small
gold-standard set of requirement THEMES (not exact wording — a produced
requirement statement counts as covering a theme if it's semantically close
enough, judged by TF-IDF cosine similarity in evaluate.py) and a short list
of SDLC models that would be a reasonable recommendation for that module.

These themes and "acceptable" SDLC lists are a judgment call, written by
hand for this evaluation — treat them as a starting gold standard to
critique and refine, not ground truth handed down from elsewhere.
"""

SCENARIOS = [
    {
        "name": "Smart warehouse / inventory tracking",
        "scenario": (
            "A manufacturing unit wants a system to track raw material and finished "
            "goods inventory in its warehouse, using barcode scanning, with alerts "
            "when stock runs low."
        ),
        "gold_themes": [
            "scan barcode to update stock quantity",
            "record stock movement with timestamp and worker",
            "alert when stock falls below threshold",
            "manager sets minimum stock threshold",
            "generate daily stock summary report",
            "scan updates stock within a short time performance",
            "system usable during network connectivity issues reliability",
            "only authorised staff can modify stock records security",
        ],
        "acceptable_sdlc": ["Agile", "Agile-DevSecOps hybrid"],
    },
    {
        "name": "Production scheduling",
        "scenario": (
            "A manufacturing unit wants a system to schedule production runs across "
            "multiple machines based on incoming orders, machine availability, and "
            "material readiness."
        ),
        "gold_themes": [
            "generate production schedule from orders and machine availability",
            "check material stock availability before scheduling a run",
            "prevent double booking a machine for overlapping runs",
            "reschedule when a machine becomes unavailable",
            "notify shop floor of schedule changes",
            "schedule regenerates within a short time performance",
            "retain last confirmed schedule if engine fails reliability",
            "only production planners can modify the schedule security",
        ],
        "acceptable_sdlc": ["Agile", "Spiral", "Agile-DevSecOps hybrid"],
    },
    {
        "name": "Supplier and vendor management",
        "scenario": (
            "A manufacturing unit wants a system to onboard and evaluate suppliers, "
            "track purchase orders, and flag suppliers that fail to meet delivery or "
            "quality commitments."
        ),
        "gold_themes": [
            "onboard new supplier with required documentation",
            "record purchase orders and delivery details",
            "record delivery date and quality outcome per order",
            "flag supplier for missed delivery or failed quality",
            "generate periodic supplier performance report",
            "only procurement staff can edit supplier records security",
            "system available during business hours availability",
            "retain supplier records for a defined period compliance",
        ],
        "acceptable_sdlc": ["Agile", "Waterfall"],
    },
    {
        "name": "Quality control and inspection tracking",
        "scenario": (
            "A manufacturing unit wants a system to record quality inspection results "
            "for finished goods, flag defective batches, and support corrective action "
            "tracking."
        ),
        "gold_themes": [
            "record inspection results per batch",
            "flag batch as defective against acceptance criteria",
            "log corrective action for a defective batch",
            "trace defective batch back to its production run",
            "notify quality manager of defect trends",
            "inspection result reflected quickly in batch status performance",
            "only QA staff can edit inspection records security",
            "retain inspection records for a defined audit period compliance",
        ],
        "acceptable_sdlc": ["V-Model", "Agile-DevSecOps hybrid"],
    },
]
