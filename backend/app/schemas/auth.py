from typing import List, Literal, Optional
from pydantic import BaseModel, EmailStr, Field

RoleType = Literal["admin", "engineer", "developer", "viewer"]


class WorkspaceSummary(BaseModel):
    organization_id: str
    organization_name: str
    workspace_slug: str
    industry: str
    plan: Optional[str] = None
    subscription_status: str = "active"
    is_demo_org: bool = False
    role: RoleType
    assigned_service_ids: List[str] = Field(default_factory=list)
    status: str = "active"


class SessionResponse(BaseModel):
    uid: str
    email: str
    full_name: str
    email_verified: bool
    mode: Literal["demo", "live"]
    preferred_organization_id: Optional[str] = None
    workspaces: List[WorkspaceSummary] = Field(default_factory=list)


class OrganizationRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    organization_name: str = Field(..., min_length=2, max_length=120)
    industry: str = Field(..., min_length=2, max_length=80)
    company_size: str = Field(..., min_length=1, max_length=40)
    country: str = Field(..., min_length=2, max_length=80)
    job_title: str = Field(..., min_length=2, max_length=80)
    estimated_microservices: int = Field(default=5, ge=1, le=10000)
    workspace_name: str = Field(..., min_length=2, max_length=100)
    workspace_slug: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$")
    accepted_terms: bool = Field(...)


class OrganizationOut(BaseModel):
    organization_id: str
    organization_name: str
    workspace_slug: str
    industry: str
    company_size: str
    country: str
    owner_uid: str
    plan: str
    status: str
    onboarding_completed: bool = False
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
