from pydantic import BaseModel


class SchemeMatchOut(BaseModel):
    scheme_id: str
    name: str
    name_local: str | None = None
    category: str
    summary: str
    benefit_text: str
    source_url: str | None = None
    source_name: str
    match: str


class SubsidyGuidanceOut(BaseModel):
    matches: list[SchemeMatchOut]
    disclaimer: str
    farmer_state: str | None = None
    checked_at: str
