from __future__ import annotations

import re
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator
from croniter import croniter
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


SAFE_RESOURCE_GROUP = re.compile(r"^[A-Za-z0-9_.()-]{1,90}$")
AKS_CLUSTER_NAME = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
VERSION = re.compile(r"^\d+\.\d+(?:\.\d+)?$")
MAX_SURGE = re.compile(r"^(\d+)(%)?$")


class StartWorkflowRequest(BaseModel):
    resource_group: str = Field(min_length=1, max_length=90)
    cluster_name: str = Field(min_length=1, max_length=63)
    target_version: str = Field(min_length=3, max_length=20)
    subscription_id: str | None = Field(default=None, max_length=36)
    dry_run: bool = True
    max_surge: str = Field(default="33%", max_length=8)

    @field_validator("resource_group")
    @classmethod
    def validate_resource_group(cls, value: str) -> str:
        if not SAFE_RESOURCE_GROUP.fullmatch(value):
            raise ValueError("Resource group contains unsupported characters.")
        return value

    @field_validator("cluster_name")
    @classmethod
    def validate_cluster_name(cls, value: str) -> str:
        if not AKS_CLUSTER_NAME.fullmatch(value):
            raise ValueError("AKS cluster name must be a DNS-compatible name using letters, numbers and hyphens.")
        return value

    @field_validator("subscription_id")
    @classmethod
    def validate_subscription_id(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        try:
            return str(UUID(value))
        except ValueError as exc:
            raise ValueError("subscription_id must be a valid UUID.") from exc

    @field_validator("target_version")
    @classmethod
    def validate_version(cls, value: str) -> str:
        if not VERSION.fullmatch(value):
            raise ValueError("Expected Kubernetes version such as 1.32.7.")
        return value

    @field_validator("max_surge")
    @classmethod
    def validate_max_surge(cls, value: str) -> str:
        match = MAX_SURGE.fullmatch(value)
        if not match:
            raise ValueError("max_surge must be an integer or percentage between 1 and 100.")
        amount = int(match.group(1))
        if not 1 <= amount <= 100:
            raise ValueError("max_surge must be between 1 and 100.")
        return f"{amount}{'%' if match.group(2) else ''}"



class RecurringScheduleRequest(BaseModel):
    resource_group: str = Field(min_length=1, max_length=90)
    cluster_name: str = Field(min_length=1, max_length=63)
    subscription_id: str | None = Field(default=None, max_length=36)
    target_version_policy: Literal["latest", "specific"] = "latest"
    target_version: str | None = Field(default=None, min_length=3, max_length=20)
    dry_run: bool = True
    max_surge: str = Field(default="33%", max_length=8)
    cron_expression: str = Field(min_length=9, max_length=100)
    timezone_name: str = Field(default="UTC", min_length=1, max_length=100)

    @field_validator("resource_group")
    @classmethod
    def validate_resource_group(cls, value: str) -> str:
        if not SAFE_RESOURCE_GROUP.fullmatch(value):
            raise ValueError("Resource group contains unsupported characters.")
        return value

    @field_validator("cluster_name")
    @classmethod
    def validate_cluster_name(cls, value: str) -> str:
        if not AKS_CLUSTER_NAME.fullmatch(value):
            raise ValueError("AKS cluster name must be DNS-compatible.")
        return value

    @field_validator("subscription_id")
    @classmethod
    def validate_subscription_id(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        try:
            return str(UUID(value))
        except ValueError as exc:
            raise ValueError("subscription_id must be a valid UUID.") from exc

    @field_validator("cron_expression")
    @classmethod
    def validate_cron_expression(cls, value: str) -> str:
        expression = " ".join(value.split())
        if len(expression.split()) != 5 or not croniter.is_valid(expression):
            raise ValueError("cron_expression must be a valid five-field cron expression.")
        return expression

    @field_validator("timezone_name")
    @classmethod
    def validate_timezone_name(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("timezone_name must be a valid IANA timezone, such as Asia/Kolkata.") from exc
        return value

    @field_validator("target_version")
    @classmethod
    def validate_optional_target_version(cls, value: str | None) -> str | None:
        if value is not None and not VERSION.fullmatch(value):
            raise ValueError("Expected Kubernetes version such as 1.32.7.")
        return value

    @field_validator("max_surge")
    @classmethod
    def validate_max_surge(cls, value: str) -> str:
        match = MAX_SURGE.fullmatch(value)
        if not match:
            raise ValueError("max_surge must be an integer or percentage between 1 and 100.")
        amount = int(match.group(1))
        if not 1 <= amount <= 100:
            raise ValueError("max_surge must be between 1 and 100.")
        return f"{amount}{'%' if match.group(2) else ''}"

    @model_validator(mode="after")
    def validate_target_policy(self):
        if self.target_version_policy == "specific" and not self.target_version:
            raise ValueError("target_version is required when target_version_policy is 'specific'.")
        if self.target_version_policy == "latest" and self.target_version:
            raise ValueError("Do not set target_version when target_version_policy is 'latest'.")
        return self


class DecisionRequest(BaseModel):
    comment: str | None = Field(default=None, max_length=1000)


class WorkflowResponse(BaseModel):
    thread_id: str
    status: str
    paused: bool = False
    next_nodes: list[str] = Field(default_factory=list)
    interrupt: list[Any] = Field(default_factory=list)
    state: dict[str, Any] = Field(default_factory=dict)
