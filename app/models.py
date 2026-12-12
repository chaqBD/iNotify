from pydantic import BaseModel, EmailStr, Field


class SubscribeRequest(BaseModel):
    email: EmailStr
    domain: str = Field(..., min_length=10, description="Research domain description")
    keywords: list[str] = Field(default_factory=list)
    exclude_terms: list[str] = Field(default_factory=list)
    seed_papers: list[str] = Field(default_factory=list, description="Titles or DOIs of exemplar papers")
    sources: list[str] = Field(default_factory=lambda: ["openalex", "crossref", "arxiv"])
    frequency: str = Field(default="daily", pattern="^(daily|weekly)$")


class FeedbackRequest(BaseModel):
    item_id: int
    relevant: bool
