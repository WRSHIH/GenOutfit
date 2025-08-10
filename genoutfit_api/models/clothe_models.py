from typing import Dict, Optional
from pydantic import BaseModel

class ClotheMetadata(BaseModel):
    user_uuid: str
    original_filename: str
    document_id: str
    processed_filename: Optional[str] = None

class ClotheDocument(BaseModel):
    metadata: ClotheMetadata
    analysis: Dict

