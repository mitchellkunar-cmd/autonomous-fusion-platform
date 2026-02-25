"""Validate proposed setup configurations against knowledge base constraints."""

from __future__ import annotations

import re

from setup_agent.schemas import (
    ImplementationPlan,
    RestPayload,
    ValidationResult,
)
from setup_agent.setup_knowledge_base import SetupKnowledgeBase


class SetupValidator:
    """Validates setup configurations against KB constraints."""

    def __init__(self, kb: SetupKnowledgeBase) -> None:
        self._kb = kb

    def validate_plan(self, plan: ImplementationPlan) -> ValidationResult:
        """Validate an entire implementation plan."""
        errors: list[str] = []
        warnings: list[str] = []
        missing_deps: list[str] = []
        invalid_params: list[str] = []
        constraint_violations: list[str] = []

        completed_task_ids: set[str] = set()

        for step in plan.steps:
            # Validate payload
            step_result = self.validate_payload(step.rest_payload)
            errors.extend(step_result.errors)
            warnings.extend(step_result.warnings)
            invalid_params.extend(step_result.invalid_params)
            constraint_violations.extend(step_result.constraint_violations)

            # Check dependencies
            kb_task = self._kb.find_task(step.task_id)
            if kb_task is not None:
                for dep_id in kb_task.dependencies:
                    if dep_id not in completed_task_ids:
                        # Check if it's a later step — that's an ordering error
                        later_ids = {s.task_id for s in plan.steps if s.step_number > step.step_number}
                        if dep_id in later_ids:
                            errors.append(
                                f"Step {step.step_number} ({step.task_id}) depends on "
                                f"{dep_id} which appears later in the plan"
                            )
                        elif dep_id not in {s.task_id for s in plan.steps}:
                            missing_deps.append(dep_id)
                            warnings.append(
                                f"Step {step.step_number} ({step.task_id}) depends on "
                                f"{dep_id} which is not in the plan — assumed already configured"
                            )

            completed_task_ids.add(step.task_id)

        valid = len(errors) == 0
        return ValidationResult(
            valid=valid,
            errors=errors,
            warnings=warnings,
            missing_dependencies=sorted(set(missing_deps)),
            invalid_params=invalid_params,
            constraint_violations=constraint_violations,
        )

    def validate_payload(self, payload: RestPayload) -> ValidationResult:
        """Validate a single REST API payload against KB constraints."""
        errors: list[str] = []
        warnings: list[str] = []
        invalid_params: list[str] = []
        constraint_violations: list[str] = []

        kb_task = self._kb.find_task(payload.task_id)
        if kb_task is None:
            errors.append(f"Task '{payload.task_id}' not found in knowledge base")
            return ValidationResult(
                valid=False, errors=errors, warnings=warnings,
                invalid_params=invalid_params, constraint_violations=constraint_violations,
            )

        # Check required parameters
        for p in kb_task.required_params:
            # Path params may not be in body
            if "{" + p.name + "}" in kb_task.rest_endpoint:
                continue
            if p.name not in payload.payload:
                # Check if it has a placeholder from a prior step
                if not any(
                    isinstance(v, str) and "{{" in v
                    for v in payload.payload.values()
                ):
                    errors.append(f"Missing required parameter '{p.name}' for task {payload.task_id}")

        # Check valid values
        for field, valid_vals in kb_task.valid_values.items():
            if field in payload.payload:
                val = payload.payload[field]
                if val not in valid_vals:
                    constraint_violations.append(
                        f"Parameter '{field}' value '{val}' not in valid values {valid_vals} "
                        f"for task {payload.task_id}"
                    )

        # Check max_length
        all_params = kb_task.required_params + kb_task.optional_params
        param_defs = {p.name: p for p in all_params}
        for field, val in payload.payload.items():
            p_def = param_defs.get(field)
            if p_def and p_def.max_length and isinstance(val, str):
                if len(val) > p_def.max_length:
                    invalid_params.append(
                        f"Parameter '{field}' value length {len(val)} exceeds "
                        f"max {p_def.max_length} for task {payload.task_id}"
                    )

        # Check unknown parameters
        known_params = {p.name for p in all_params}
        for field in payload.payload:
            if field not in known_params:
                warnings.append(
                    f"Unknown parameter '{field}' for task {payload.task_id}"
                )

        valid = len(errors) == 0 and len(constraint_violations) == 0
        return ValidationResult(
            valid=valid, errors=errors, warnings=warnings,
            invalid_params=invalid_params, constraint_violations=constraint_violations,
        )
