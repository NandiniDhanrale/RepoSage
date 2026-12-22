from pydantic import BaseModel


class SearchRequest(BaseModel):
    query: str
    top_k: int = 8
    method: str = "hybrid"  # semantic | keyword | hybrid


class SearchResult(BaseModel):
    file_path: str
    symbol_name: str
    symbol_type: str
    start_line: int
    end_line: int
    content: str
    score: float
    source_url: str = ""


class SearchResponse(BaseModel):
    repository_id: int
    query: str
    method: str
    results: list[SearchResult]


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    answer: str
    citations: list[SearchResult]
    uncertainty: bool = False  # true when evidence is insufficient
    note: str = ""
