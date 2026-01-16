"""
Extracteur principal de PDF
Combine PyMuPDF (rapide) et Gemini (précis pour visuels)
"""
import fitz  # PyMuPDF
from PIL import Image
import io
import time
import re
from pathlib import Path
from typing import List, Optional
import json

from document_schemas import (
    ExtractedDocument, 
    PageContent, 
    ContentBlock,
    DocumentMetadata,
    TOCEntry,
    ExtractionStats
)
from gemini_handler import GeminiHandler


class PDFExtractor:
    """Extracteur hybride PyMuPDF + Gemini"""
    
    def __init__(self, config: dict = None):
        """
        Initialise l'extracteur
        
        Args:
            config: Configuration d'extraction
        """
        self.config = config or {}
        
        # Initialise Gemini handler
        self.gemini = GeminiHandler()
        
        # Configuration
        self.extract_images = self.config.get('extract_images', True)
        self.extract_tables = self.config.get('extract_tables', True)
        self.extract_formulas = self.config.get('extract_formulas', True)
        self.use_gemini = self.config.get('use_gemini', True)
        
        # Répertoires
        self.output_dir = Path(self.config.get('output_dir', 'data/processed'))
        self.temp_dir = Path(self.config.get('temp_dir', 'data/temp'))
        
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        # Cache pour TOC
        self._toc_cache = {}
        self.current_doc_toc = []
    
    def extract_pdf(self, pdf_path: str) -> ExtractedDocument:
        """
        Extrait le contenu complet d'un PDF
        
        Args:
            pdf_path: Chemin vers le fichier PDF
            
        Returns:
            ExtractedDocument avec tout le contenu structuré
        """
        start_time = time.time()
        
        print(f"\n{'='*60}")
        print(f"Extraction de: {pdf_path}")
        print('='*60)
        
        # Crée le document
        doc = ExtractedDocument.create_new(pdf_path)
        
        # Ouvre le PDF
        try:
            pdf_doc = fitz.open(pdf_path)
        except Exception as e:
            print(f"Erreur ouverture PDF: {e}")
            doc.statistics.errors.append(f"Erreur ouverture: {str(e)}")
            return doc
        
        # Extrait les métadonnées
        doc.metadata = self._extract_metadata(pdf_doc)
        print(f"\nMetadonnees extraites:")
        print(f"   Titre: {doc.metadata.title or 'N/A'}")
        print(f"   Auteur: {doc.metadata.author or 'N/A'}")
        print(f"   Pages: {doc.metadata.num_pages}")
        
        # Extrait la table des matières
        doc.table_of_contents = self._extract_toc(pdf_doc)
        self.current_doc_toc = doc.table_of_contents
        self._build_toc_cache()
        
        if doc.table_of_contents:
            print(f"   Table des matieres: {len(doc.table_of_contents)} entrees")
        
        # Traite chaque page
        print(f"\nTraitement de {len(pdf_doc)} pages...\n")
        
        for page_num in range(len(pdf_doc)):
            try:
                page_content = self._extract_page(pdf_doc, page_num)
                doc.pages.append(page_content)
                
                # Compte les éléments
                for block in page_content.content_blocks:
                    block_type = block.type
                    doc.statistics.blocks_by_type[block_type] = \
                        doc.statistics.blocks_by_type.get(block_type, 0) + 1
                    
                    method = block.extraction_method
                    doc.statistics.extraction_methods[method] = \
                        doc.statistics.extraction_methods.get(method, 0) + 1
                
                print(f"  Page {page_num + 1}/{len(pdf_doc)} - {len(page_content.content_blocks)} blocs extraits")
                
            except Exception as e:
                print(f"  Erreur page {page_num + 1}: {e}")
                doc.statistics.errors.append(f"Page {page_num + 1}: {str(e)}")
        
        pdf_doc.close()
        
        # Statistiques finales
        doc.statistics.total_pages = len(doc.pages)
        doc.statistics.total_blocks = sum(doc.statistics.blocks_by_type.values())
        doc.statistics.processing_time_seconds = time.time() - start_time
        
        print(f"\n{'='*60}")
        print(f"Extraction terminee en {doc.statistics.processing_time_seconds:.2f}s")
        print(f"\nStatistiques:")
        print(f"   Pages: {doc.statistics.total_pages}")
        print(f"   Blocs totaux: {doc.statistics.total_blocks}")
        print(f"\n   Blocs par type:")
        for block_type, count in doc.statistics.blocks_by_type.items():
            print(f"      {block_type}: {count}")
        print(f"\n   Methodes d'extraction:")
        for method, count in doc.statistics.extraction_methods.items():
            print(f"      {method}: {count}")
        if doc.statistics.errors:
            print(f"\n   Erreurs: {len(doc.statistics.errors)}")
        print('='*60)
        
        return doc
    
    def _extract_metadata(self, pdf_doc) -> DocumentMetadata:
        """Extrait les métadonnées du PDF"""
        metadata = pdf_doc.metadata
        
        return DocumentMetadata(
            title=metadata.get('title'),
            author=metadata.get('author'),
            subject=metadata.get('subject'),
            keywords=metadata.get('keywords', '').split(',') if metadata.get('keywords') else [],
            num_pages=len(pdf_doc),
            language=None
        )
    
    def _extract_toc(self, pdf_doc) -> List[TOCEntry]:
        """Extrait la table des matières"""
        toc = []
        try:
            toc_data = pdf_doc.get_toc()
            for entry in toc_data:
                level, title, page = entry
                toc.append(TOCEntry(
                    title=title,
                    level=level,
                    page=page
                ))
        except:
            pass
        
        return toc
    
    def _build_toc_cache(self):
        """Construit un cache des titres par page"""
        self._toc_cache = {}
        for entry in self.current_doc_toc:
            if entry.page not in self._toc_cache:
                self._toc_cache[entry.page] = []
            self._toc_cache[entry.page].append((entry.title, entry.level))
    
    def _get_toc_titles_for_page(self, page_num: int) -> List[tuple]:
        """Récupère les titres de la TOC pour une page donnée"""
        return self._toc_cache.get(page_num, [])
    
    def _match_toc_title(self, text: str, toc_titles: List[tuple]) -> tuple[bool, Optional[int]]:
        """Vérifie si le texte correspond à un titre de la TOC"""
        text_clean = text.strip().lower()
        
        for toc_title, toc_level in toc_titles:
            toc_clean = toc_title.strip().lower()
            # Match exact ou début de titre
            if text_clean == toc_clean or text_clean.startswith(toc_clean[:min(20, len(toc_clean))]):
                return True, toc_level
        
        return False, None
    
    def _extract_page(self, pdf_doc, page_num: int) -> PageContent:
        """
        Extrait le contenu d'une page
        
        Args:
            pdf_doc: Document PyMuPDF
            page_num: Numéro de page
            
        Returns:
            PageContent avec tous les blocs
        """
        page = pdf_doc[page_num]
        blocks = []
        block_counter = 0
        
        # Récupère les titres de la TOC pour cette page
        toc_titles = self._get_toc_titles_for_page(page_num + 1)
        
        # Extrait les blocs avec PyMuPDF
        text_blocks = page.get_text("dict")["blocks"]
        
        for block in text_blocks:
            block_id = f"p{page_num + 1}_b{block_counter}"
            block_counter += 1
            
            # BLOC TEXTE
            if block["type"] == 0:
                text_content = self._extract_text_from_block(block)
                
                if text_content:
                    # Vérifie si le texte correspond à un titre de la TOC
                    is_toc_title, toc_level = self._match_toc_title(text_content, toc_titles)
                    
                    if is_toc_title:
                        is_title = True
                        level = toc_level
                    else:
                        # Sinon détecte avec heuristiques
                        is_title, level = self._is_likely_title(block)
                    
                    content_block = ContentBlock(
                        block_id=block_id,
                        type="title" if is_title else "text",
                        content=text_content,
                        page_number=page_num + 1,
                        level=level if is_title else None,
                        extraction_method="pymupdf"
                    )
                    blocks.append(content_block)
            
            # BLOC IMAGE
            elif block["type"] == 1 and self.extract_images:
                image_block = self._process_image(
                    page, 
                    block, 
                    page_num, 
                    block_id
                )
                if image_block:
                    blocks.append(image_block)
        
        # Extrait les tableaux
        if self.extract_tables:
            try:
                tables = page.find_tables()
                for table_idx, table in enumerate(tables.tables):
                    block_id = f"p{page_num + 1}_b{block_counter}"
                    block_counter += 1
                    
                    table_block = self._process_table(
                        page,
                        table,
                        page_num,
                        block_id
                    )
                    if table_block:
                        blocks.append(table_block)
            except Exception as e:
                print(f"    Erreur extraction tableaux: {e}")
        
        # Détecte la méthode d'extraction dominante
        gemini_blocks = sum(1 for b in blocks if b.extraction_method == "gemini")
        extraction_method = "hybrid" if gemini_blocks > 0 else "pymupdf"
        
        return PageContent(
            page_number=page_num + 1,
            extraction_method=extraction_method,
            content_blocks=blocks
        )
    
    def _extract_text_from_block(self, block: dict) -> str:
        """Extrait le texte d'un bloc"""
        text_content = ""
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text_content += span.get("text", "") + " "
        return text_content.strip()
    
    def _is_likely_title(self, block: dict) -> tuple[bool, Optional[int]]:
        """
        Détecte si un bloc est un titre avec heuristiques améliorées
        
        Returns:
            (is_title, level)
        """
        if not block.get("lines"):
            return False, None
        
        # Récupère le texte du bloc
        text = self._extract_text_from_block(block)
        if not text:
            return False, None
        
        # Critères pour détecter un titre
        text_stripped = text.strip()
        
        # 1. Texte très court (< 100 caractères)
        is_short = len(text_stripped) < 100
        
        # 2. Commence par un numéro de section (1., 1.1, I., A., etc.)
        has_section_number = bool(re.match(r'^(\d+\.?|\d+\.\d+\.?|[IVX]+\.?|[A-Z]\.)\s+', text_stripped))
        
        # 3. Tout en majuscules
        is_uppercase = text_stripped.isupper() and len(text_stripped) > 3
        
        # 4. Vérification taille de police si disponible
        first_line = block["lines"][0]
        font_size = 0
        if first_line.get("spans"):
            font_size = first_line["spans"][0].get("size", 0)
        
        # Détection titre
        is_title = False
        level = None
        
        # Niveau 1 : Titres principaux
        if is_uppercase or font_size > 18:
            is_title = True
            level = 1
        
        # Niveau 2 : Sections numérotées courtes
        elif has_section_number and is_short:
            is_title = True
            # Détermine le niveau selon le numéro
            if re.match(r'^\d+\.\s+', text_stripped):  # 1. 
                level = 1
            elif re.match(r'^\d+\.\d+\.\s+', text_stripped):  # 1.1. 
                level = 2
            elif re.match(r'^\d+\.\d+\.\d+\.\s+', text_stripped):  # 1.1.1.
                level = 3
            else:
                level = 2
        
        # Niveau 3 : Texte court avec grande police
        elif is_short and font_size > 12:
            is_title = True
            if font_size > 14:
                level = 2
            else:
                level = 3
        
        return is_title, level
    
    def _process_image(
    self, 
    page, 
    image_block: dict, 
    page_num: int,
    block_id: str
    ) -> Optional[ContentBlock]:
        """
        Traite une image (avec Gemini si activé)
        
        Returns:
            ContentBlock avec description de l'image
        """
        try:
            # Extrait l'image - deux cas possibles
            xref = image_block.get("image")
            
            # CAS 1 : xref est un entier (référence)
            if isinstance(xref, int):
                base_image = page.parent.extract_image(xref)
                image_data = base_image["image"]
            
            # CAS 2 : xref est bytes (image inline)
            elif isinstance(xref, bytes):
                image_data = xref
            
            # Aucune des deux
            else:
                print(f"    Avertissement: format image inconnu (type {type(xref)})")
                return None
            
            # Convertit en PIL Image
            try:
                image = Image.open(io.BytesIO(image_data))
            except Exception as e:
                print(f"    Erreur conversion image PIL: {e}")
                return None
            
            # Analyse avec Gemini si activé
            description = ""
            extraction_method = "pymupdf"
            
            if self.use_gemini and self.gemini:
                print(f"    Analyse image avec Gemini...")
                
                # Récupère le contexte (texte avant l'image)
                context = self._get_context_before_block(page, image_block)
                
                description = self.gemini.analyze_image(image, context)
                extraction_method = "gemini"
                
                time.sleep(2)  # Délai augmenté pour éviter rate limit
            else:
                description = "[Image non analysee]"
            
            return ContentBlock(
                block_id=block_id,
                type="image_description",
                content=description,
                page_number=page_num + 1,
                extraction_method=extraction_method
            )
            
        except Exception as e:
            print(f"    Erreur traitement image: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _process_table(
        self,
        page,
        table,
        page_num: int,
        block_id: str
    ) -> Optional[ContentBlock]:
        """
        Traite un tableau (avec Gemini si nécessaire)
        
        Returns:
            ContentBlock avec données du tableau
        """
        try:
            # Essaie d'abord extraction PyMuPDF
            table_text = self._extract_table_with_pymupdf(table)
            
            # Si échec ou tableau complexe, utilise Gemini
            if (not table_text or len(table_text) < 10) and self.use_gemini:
                print(f"    Extraction tableau avec Gemini...")
                
                # Rend le tableau en image
                table_image = self._render_table_as_image(page, table)
                if table_image:
                    table_text = self.gemini.extract_table(table_image)
                    extraction_method = "gemini"
                    time.sleep(1)
                else:
                    extraction_method = "pymupdf"
            else:
                extraction_method = "pymupdf"
            
            if not table_text:
                return None
            
            return ContentBlock(
                block_id=block_id,
                type="table_description",
                content=table_text,
                page_number=page_num + 1,
                extraction_method=extraction_method
            )
            
        except Exception as e:
            print(f"    Erreur traitement tableau: {e}")
            return None
    
    def _extract_table_with_pymupdf(self, table) -> str:
        """Extrait un tableau avec PyMuPDF"""
        try:
            rows = table.extract()
            table_lines = []
            
            for row in rows:
                row_text = " | ".join([str(cell).strip() if cell else "" for cell in row])
                table_lines.append(row_text)
            
            return "\n".join(table_lines)
        except:
            return ""
    
    def _render_table_as_image(self, page, table) -> Optional[Image.Image]:
        """Rend un tableau en image"""
        try:
            # Récupère le bbox du tableau
            bbox = table.bbox
            
            # Crée un clip de la zone du tableau
            clip = fitz.Rect(bbox)
            
            # Rend en image
            pix = page.get_pixmap(clip=clip, dpi=200)
            img_data = pix.tobytes("png")
            
            return Image.open(io.BytesIO(img_data))
        except:
            return None
    
    def _get_context_before_block(self, page, block: dict, max_chars: int = 200) -> str:
        """Récupère le texte avant un bloc pour contexte"""
        try:
            all_blocks = page.get_text("dict")["blocks"]
            block_y = block["bbox"][1]  # Position Y du bloc
            
            # Trouve les blocs texte avant
            previous_text = []
            for b in all_blocks:
                if b["type"] == 0 and b["bbox"][1] < block_y:
                    text = self._extract_text_from_block(b)
                    if text:
                        previous_text.append(text)
            
            # Retourne les derniers caractères
            context = " ".join(previous_text)
            return context[-max_chars:] if len(context) > max_chars else context
        except:
            return ""
    
    def save_document(self, doc: ExtractedDocument) -> str:
        """
        Sauvegarde le document extrait en JSON
        
        Args:
            doc: Document à sauvegarder
            
        Returns:
            Chemin du fichier sauvegardé
        """
        output_file = self.output_dir / f"{doc.filename.replace('.pdf', '')}.json"
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(doc.to_dict(), f, ensure_ascii=False, indent=2)
        
        print(f"\nDocument sauvegarde: {output_file}")
        return str(output_file)


def process_all_pdfs(input_dir: str = "data/raw", config: dict = None):
    """
    Traite tous les PDFs d'un répertoire
    
    Args:
        input_dir: Répertoire contenant les PDFs
        config: Configuration de l'extracteur
    """
    input_path = Path(input_dir)
    pdf_files = list(input_path.glob("*.pdf"))
    
    if not pdf_files:
        print(f"Aucun fichier PDF trouve dans {input_dir}")
        return
    
    print(f"\n{'='*60}")
    print(f"Traitement de {len(pdf_files)} fichier(s) PDF")
    print(f"{'='*60}\n")
    
    extractor = PDFExtractor(config=config)
    
    for idx, pdf_file in enumerate(pdf_files, 1):
        print(f"\n[{idx}/{len(pdf_files)}]")
        
        try:
            document = extractor.extract_pdf(str(pdf_file))
            extractor.save_document(document)
        except Exception as e:
            print(f"\nErreur fatale avec {pdf_file.name}: {e}")
            import traceback
            traceback.print_exc()


# Exemple d'utilisation
if __name__ == "__main__":
    # Configuration
    config = {
        "extract_images": True,
        "extract_tables": True,
        "extract_formulas": True,
        "use_gemini": True,
        "output_dir": "data/processed",
        "temp_dir": "data/temp"
    }
    
    # Traite tous les PDFs
    process_all_pdfs(input_dir="data/raw", config=config)