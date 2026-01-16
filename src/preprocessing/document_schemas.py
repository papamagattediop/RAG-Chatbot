"""
Schémas de données pour l'extraction de documents
"""
from dataclasses import dataclass, asdict, field
from typing import List, Optional, Literal, Dict
from datetime import datetime
import uuid


@dataclass
class ContentBlock:
    """Bloc de contenu extrait"""
    block_id: str
    type: Literal[
        "text", 
        "title", 
        "image_description", 
        "table_description", 
        "graph_description",
        "formula_description"
    ]
    content: str
    page_number: int
    
    # Pour titres uniquement
    level: Optional[int] = None
    
    # Métadonnées
    extraction_method: str = "pymupdf"


@dataclass
class PageContent:
    """Contenu d'une page"""
    page_number: int
    extraction_method: str
    content_blocks: List[ContentBlock]


@dataclass
class TOCEntry:
    """Entrée de table des matières"""
    title: str
    level: int
    page: int


@dataclass
class DocumentMetadata:
    """Métadonnées du document"""
    title: Optional[str] = None
    author: Optional[str] = None
    institution: Optional[str] = None
    year: Optional[str] = None
    type_document: Optional[str] = None
    subject: Optional[str] = None
    keywords: List[str] = field(default_factory=list)
    language: Optional[str] = None
    num_pages: int = 0


@dataclass
class ExtractionStats:
    """Statistiques d'extraction"""
    total_pages: int = 0
    total_blocks: int = 0
    blocks_by_type: Dict[str, int] = field(default_factory=dict)
    processing_time_seconds: float = 0.0
    extraction_methods: Dict[str, int] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)


@dataclass
class ExtractedDocument:
    """Document complet extrait"""
    document_id: str
    source_file: str
    filename: str
    extraction_date: str
    metadata: DocumentMetadata
    pages: List[PageContent]
    table_of_contents: List[TOCEntry]
    statistics: ExtractionStats
    
    def to_dict(self):
        """Convertit en dictionnaire pour JSON"""
        return asdict(self)
    
    @staticmethod
    def create_new(source_file: str):
        """Crée un nouveau document vide"""
        from pathlib import Path
        return ExtractedDocument(
            document_id=str(uuid.uuid4()),
            source_file=source_file,
            filename=Path(source_file).name,
            extraction_date=datetime.now().isoformat(),
            metadata=DocumentMetadata(),
            pages=[],
            table_of_contents=[],
            statistics=ExtractionStats()
        )