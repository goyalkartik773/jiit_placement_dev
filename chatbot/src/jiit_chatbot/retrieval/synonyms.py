"""Controlled Synonym Manager for JIIT Placement Chatbot.

Ensures that crucial placement concepts are never conflated:
1. Placement percentage (placed students / registered cohort)
2. Eligibility percentage (high school / intermediate / UG cutoffs)
3. CGPA cutoff (10-point scale academic criteria)
4. Package / Compensation (LPA vs Rupees vs stipend)
5. Selection counts (headcounts vs offer counts)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional


class SynonymManager:
    def __init__(self, synonyms_json_path: Optional[Path] = None):
        self.groups: Dict[str, List[str]] = {}
        if synonyms_json_path and synonyms_json_path.exists():
            self._load_from_json(synonyms_json_path)
        else:
            self._load_default_groups()

    def _load_default_groups(self) -> None:
        """Default, sanitized concept groups without cross-concept poisoning."""
        self.groups = {
            # Placement percentage distinct from academic marks
            "placement_percentage": [
                "placement percentage",
                "placement rate",
                "percent placed",
                "batch placement rate",
                "branch placement percentage",
            ],
            # Academic eligibility percentages
            "eligibility_percentage": [
                "10th percentage",
                "12th percentage",
                "class x percentage",
                "class xii percentage",
                "marks percentage",
                "board percentage",
            ],
            # CGPA cutoffs
            "cgpa_cutoff": [
                "cgpa",
                "gpa",
                "pointer",
                "cgpa cutoff",
                "minimum cgpa",
                "grade point",
                "academic cutoff",
            ],
            # Compensation / Packages
            "package_compensation": [
                "package",
                "ctc",
                "salary",
                "compensation",
                "lpa",
                "stipend",
                "pay",
                "per annum",
            ],
            # Placements and selections
            "selection_counts": [
                "selected",
                "placed",
                "selections",
                "selection count",
                "placement count",
                "number of students placed",
                "hires",
                "recruited",
            ],
            # Job openings
            "job_openings": [
                "openings",
                "open jobs",
                "active jobs",
                "hiring",
                "job postings",
                "recruiting",
                "vacancies",
            ],
            # Shortlist events
            "shortlists": [
                "shortlist",
                "shortlisted",
                "interview round",
                "assessment",
                "test round",
            ],
            # Company / Recruiter
            "company_recruiter": [
                "company",
                "companies",
                "recruiter",
                "recruiters",
                "firm",
                "organization",
                "employer",
            ],
            # Historical archives
            "historical_archive": [
                "previous session",
                "previous year",
                "last year",
                "historical",
                "archive",
                "2025-26",
                "past season",
            ],
        }

    def _load_from_json(self, path: Path) -> None:
        """Load from synonyms.json, cleaning up and separating ambiguous conflations."""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            raw_groups = data.get("synonym_groups", {})
            for key, group in raw_groups.items():
                canonical = group.get("canonical", key)
                aliases = group.get("aliases", [])
                full_list = [canonical] + aliases

                # SANITIZATION FIX: Remove 'percentage' from the generic 'eligible' group!
                # If group is 'eligible', strip out 'percentage' and create distinct group
                if key in ("eligible", "eligibility", "cutoff"):
                    full_list = [
                        a for a in full_list
                        if a.lower() not in ("percentage", "percent", "marks")
                    ]

                self.groups[key] = full_list

            # Explicitly ensure clean separation for placement percentage
            if "placement_percentage" not in self.groups:
                self.groups["placement_percentage"] = [
                    "placement percentage",
                    "placement rate",
                    "placed percentage",
                    "how is the placement percentage calculated",
                ]
            if "cgpa_cutoff" not in self.groups:
                self.groups["cgpa_cutoff"] = [
                    "cgpa", "gpa", "cgpa cutoff", "minimum cgpa", "pointer"
                ]
        except Exception:
            self._load_default_groups()

    def expand_query(self, query: str) -> Dict[str, float]:
        """Expand terms safely. Returns dictionary of token -> weight."""
        q_lower = f" {query.lower()} "
        expanded: Dict[str, float] = {}

        # Context-aware disambiguation for 'percentage'
        has_placement = any(w in q_lower for w in ("placement", "placed", "batch", "branch", "calculated"))
        has_academic = any(w in q_lower for w in ("10th", "12th", "class", "marks", "board", "criteria"))

        for group_name, terms in self.groups.items():
            # Disambiguation guard:
            if "percentage" in group_name or any("percent" in t for t in terms):
                if has_placement and not has_academic and group_name != "placement_percentage":
                    continue
                if has_academic and not has_placement and group_name == "placement_percentage":
                    continue

            matched = False
            for term in terms:
                # Check for whole-phrase presence
                pattern = f" {term.lower()} "
                if pattern in q_lower:
                    matched = True
                    break

            if matched:
                # Add group synonyms with controlled expansion weight (0.4 - 0.6)
                for term in terms:
                    for tok in term.lower().split():
                        if len(tok) > 2 and tok not in q_lower:
                            expanded[tok] = max(expanded.get(tok, 0.0), 0.5)

        return expanded
