"""Pydantic models shared across all setup agent components."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Knowledge base types
# ---------------------------------------------------------------------------


class ParamDef(BaseModel):
    """A parameter definition for a REST API call."""
    name: str
    type: str  # string, integer, number, boolean, date
    description: str
    max_length: int | None = None
    default: str | int | float | bool | None = None


class SetupTask(BaseModel):
    """A single Oracle Fusion setup task with REST API details."""
    task_id: str
    task_name: str
    fsm_path: str
    description: str
    rest_endpoint: str
    http_method: str
    required_params: list[ParamDef]
    optional_params: list[ParamDef] = []
    valid_values: dict[str, list] = {}
    dependencies: list[str] = []
    sequence_order: int


class SetupModuleIndex(BaseModel):
    file: str
    display_name: str
    keywords: list[str]


class SetupKBIndex(BaseModel):
    version: str
    modules: dict[str, SetupModuleIndex]


class SetupModuleData(BaseModel):
    module: str
    display_name: str
    tasks: list[SetupTask]


# ---------------------------------------------------------------------------
# Task resolver output
# ---------------------------------------------------------------------------


class ResolvedTask(BaseModel):
    """A single resolved setup task with extracted parameter values."""
    task_id: str
    task_name: str
    module: str
    extracted_params: dict[str, str | int | float | bool]
    reasoning: str


class ResolverResult(BaseModel):
    """Output from the task resolver: one or more tasks to execute."""
    tasks: list[ResolvedTask]
    dependency_chain: list[str]  # task_ids in execution order
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str


# ---------------------------------------------------------------------------
# REST API payload
# ---------------------------------------------------------------------------


class RestPayload(BaseModel):
    """A single REST API call ready for execution."""
    task_id: str
    task_name: str
    http_method: str
    endpoint: str
    payload: dict
    description: str


# ---------------------------------------------------------------------------
# Implementation plan
# ---------------------------------------------------------------------------


class PlanStep(BaseModel):
    """A single step in an implementation plan."""
    step_number: int
    task_id: str
    task_name: str
    description: str
    rest_payload: RestPayload
    expected_result: str
    rollback_approach: str
    dependencies_met: bool = True


class ImplementationPlan(BaseModel):
    """A complete implementation plan for a setup request."""
    plan_name: str
    description: str
    steps: list[PlanStep]
    total_api_calls: int
    estimated_modules: list[str]
    warnings: list[str] = []
    dry_run: bool = False


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


class ValidationResult(BaseModel):
    valid: bool
    errors: list[str]
    warnings: list[str]
    missing_dependencies: list[str] = []
    invalid_params: list[str] = []
    constraint_violations: list[str] = []
