from typing import TypedDict, List, Optional
from pydantic import BaseModel, Field


class LeadershipMember(BaseModel):
    name: str = Field(description="Full name of the person")
    role: str = Field(description="Job title or leadership role")
    linkedin_url: Optional[str] = Field(
        default=None,
        description="Verified LinkedIn profile URL, if available"
    )
    source_url: Optional[str] = Field(
        default=None,
        description="URL supporting this person's role"
    )


class CompanyExtraction(BaseModel):
    company_overview: str = Field(
        description="A concise company overview in exactly two sentences"
    )

    target_audience: List[str] = Field(
        default_factory=list,
        description="Main target audience or ideal customer profile"
    )

    contact_points: List[str] = Field(
        default_factory=list,
        description="Public generic company contact email addresses"
    )

    leadership: List[LeadershipMember] = Field(
        default_factory=list,
        description="Founders and other publicly identified leaders"
    )

    source_urls: List[str] = Field(
        default_factory=list,
        description="URLs supporting the extracted company information"
    )


class AgentState(TypedDict, total=False):
    domain: str
    website_data: dict
    search_data: list
    search_count: int
    extracted_data: dict
    token_usage: dict
    estimated_cost_usd: float
    confidence_score: float
    status: str
    error: Optional[str]
    final_result: dict