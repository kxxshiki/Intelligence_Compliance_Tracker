from __future__ import annotations

from app.models.control import Control
from app.models.evidence import Evidence
from app.models.mapping import EvidenceControlMapping
from app.services.embedding_service import EmbeddingService


class MappingService:
    def __init__(self, db, embedding_service: EmbeddingService | None = None):
        self.db = db
        self.embedding_service = embedding_service or EmbeddingService()

    def rank_controls_for_evidence(self, evidence: Evidence, controls: list[Control]) -> list[dict]:
        if not evidence.embedding or not controls:
            return []
        ranked = []
        for control in controls:
            control_embedding = control.embedding or []
            score = self.embedding_service.cosine_similarity(evidence.embedding, control_embedding)
            ranked.append({
                "control": control,
                "score": score,
                "status": "REVIEW_REQUIRED" if score >= 0.65 else "UNMAPPED",
            })
        ranked.sort(key=lambda item: item["score"], reverse=True)
        return ranked

    def persist_mappings(self, evidence: Evidence, controls: list[Control]) -> list[EvidenceControlMapping]:
        """Map structured evidence to same-category controls with matching fact names.

        Semantic suggestions are kept separately and require review unless they
        have already been approved; absent embeddings are never fabricated.
        """
        mappings: list[EvidenceControlMapping] = []
        normalized = evidence.normalized_data or {}
        facts = normalized.get("attributes", {}) if isinstance(normalized, dict) else {}
        subject_type = normalized.get("subject_type") if isinstance(normalized, dict) else None
        for control in controls:
            if subject_type != control.category or not isinstance(facts, dict):
                continue
            fields = self._rule_fields(control.rule_definition)
            if not fields.intersection(facts):
                continue
            existing = self.db.query(EvidenceControlMapping).filter_by(evidence_id=evidence.id, control_id=control.id).first()
            if existing:
                mappings.append(existing)
                continue
            mapping = EvidenceControlMapping(
                evidence_id=evidence.id,
                control_id=control.id,
                similarity_score=0.0,
                mapping_status="RULE_MATCHED",
            )
            self.db.add(mapping)
            self.db.commit()
            self.db.refresh(mapping)
            mappings.append(mapping)
        return mappings

    @staticmethod
    def _rule_fields(rule: object) -> set[str]:
        if not isinstance(rule, dict):
            return set()
        fields = {rule["field"]} if isinstance(rule.get("field"), str) else set()
        for key in ("if", "then"):
            fields.update(MappingService._rule_fields(rule.get(key)))
        for child in rule.get("all_of", []) if isinstance(rule.get("all_of"), list) else []:
            fields.update(MappingService._rule_fields(child))
        return fields

    def get_mapped_controls(self, evidence_id: str) -> list[Control]:
        rows = (
            self.db.query(EvidenceControlMapping)
            .filter(EvidenceControlMapping.evidence_id == evidence_id,
                    EvidenceControlMapping.mapping_status.in_(["RULE_MATCHED", "APPROVED"]))
            .order_by(EvidenceControlMapping.similarity_score.desc())
            .all()
        )
        controls = []
        for row in rows:
            control = self.db.query(Control).filter(Control.id == row.control_id).first()
            if control:
                controls.append(control)
        return controls
