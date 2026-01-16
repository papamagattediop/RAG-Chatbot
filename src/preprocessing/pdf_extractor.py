from google import genai
import os
from dotenv import load_dotenv
from pathlib import Path
import time
import json

load_dotenv()

# Configuration du client
client = genai.Client(api_key=os.getenv('GEMINI_API_KEY'))

def extract_metadata(uploaded_file):
    """Extrait les métadonnées du document"""
    
    print("Extraction des métadonnées...")
    
    prompt = """
    Analyse ce document PDF et extrait uniquement les métadonnées.
    
    Retourne un JSON avec cette structure exacte:
    {
        "titre": "titre du document",
        "auteur": "auteur(s)",
        "annee": "année",
        "type_document": "rapport/mémoire/thèse/article",
        "institution": "nom de l'institution",
        "nombre_pages_estime": "estimation du nombre de pages",
        "resume": "résumé du document en 3-5 phrases",
        "mots_cles": ["mot1", "mot2", "mot3"],
        "langue": "français/anglais/autre"
    }
    
    Retourne UNIQUEMENT le JSON valide, sans texte avant ou après.
    """
    
    from google.genai import types
    generation_config = types.GenerateContentConfig(
        temperature=0.1,
        response_mime_type="application/json"
    )
    
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=[prompt, uploaded_file],
        config=generation_config
    )
    
    return json.loads(response.text)

def extract_section(uploaded_file, section_start, section_end):
    """Extrait une section spécifique du document"""
    
    print(f"Extraction pages {section_start} à {section_end}...")
    
    prompt = f"""
    Analyse les pages {section_start} à {section_end} de ce document PDF.
    
    Pour CHAQUE page de cette section, extrait:
    
    Retourne un JSON avec cette structure:
    {{
        "pages": [
            {{
                "numero": numéro_de_page,
                "contenu_textuel": "texte complet de la page",
                "images": [
                    {{
                        "description": "description détaillée",
                        "type": "graphique/photo/diagramme/schéma/tableau",
                        "legende": "légende si présente"
                    }}
                ],
                "formules": [
                    {{
                        "latex": "formule en LaTeX",
                        "explication": "ce que représente la formule"
                    }}
                ],
                "tableaux": [
                    {{
                        "titre": "titre du tableau",
                        "donnees": "données du tableau",
                        "analyse": "ce que montre le tableau"
                    }}
                ],
                "titres_sections": ["titres et sous-titres présents"]
            }}
        ]
    }}
    
    IMPORTANT:
    - Décris TOUTES les images en détail (graphiques, photos, diagrammes, schémas)
    - Convertis les formules mathématiques en LaTeX
    - Extrait les données des tableaux
    - Ne saute aucune page entre {section_start} et {section_end}
    
    Retourne UNIQUEMENT le JSON valide.
    """
    
    from google.genai import types
    generation_config = types.GenerateContentConfig(
        temperature=0.1,
        response_mime_type="application/json"
    )
    
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=[prompt, uploaded_file],
        config=generation_config
    )
    
    return json.loads(response.text)

def extract_pdf_with_gemini(pdf_path, chunk_size=10):
    """Extrait le contenu structuré d'un PDF par sections"""
    
    print(f"Upload de {pdf_path}...")
    
    # Upload du fichier
    from google.genai import types
    
    with open(pdf_path, 'rb') as f:
        uploaded_file = client.files.upload(
            file=f,
            config=types.UploadFileConfig(mime_type='application/pdf')
        )
    print(f"Fichier uploadé: {uploaded_file.name}")
    
    # Attendre que le fichier soit traité
    while uploaded_file.state == "PROCESSING":
        print("Traitement en cours...", end="\r")
        time.sleep(2)
        uploaded_file = client.files.get(name=uploaded_file.name)
    
    if uploaded_file.state == "FAILED":
        raise ValueError("Le fichier n'a pas pu être traité")
    
    print(f"Fichier prêt: {uploaded_file.state}")
    
    # Extraction des métadonnées
    try:
        metadata = extract_metadata(uploaded_file)
    except Exception as e:
        print(f"Erreur extraction métadonnées: {e}")
        metadata = {}
    
    # Estimer le nombre de pages
    nb_pages_text = metadata.get('nombre_pages_estime', '50')
    try:
        nb_pages = int(''.join(filter(str.isdigit, nb_pages_text)))
    except:
        nb_pages = 50
    
    print(f"Nombre de pages estimé: {nb_pages}")
    
    # Extraire par sections
    all_pages = []
    
    for start in range(1, nb_pages + 1, chunk_size):
        end = min(start + chunk_size - 1, nb_pages)
        
        try:
            section_data = extract_section(uploaded_file, start, end)
            all_pages.extend(section_data.get('pages', []))
            time.sleep(1)  # Pause entre les requêtes
        except Exception as e:
            print(f"Erreur pages {start}-{end}: {e}")
            continue
    
    # Supprimer le fichier après traitement
    client.files.delete(name=uploaded_file.name)
    
    # Construire le résultat final
    result = {
        "metadata": metadata,
        "pages": all_pages,
        "statistiques": {
            "nombre_pages_extraites": len(all_pages),
            "nombre_images": sum(len(p.get('images', [])) for p in all_pages),
            "nombre_formules": sum(len(p.get('formules', [])) for p in all_pages),
            "nombre_tableaux": sum(len(p.get('tableaux', [])) for p in all_pages)
        }
    }
    
    return result

def save_structured_output(data, output_dir, pdf_name):
    """Sauvegarde les données extraites dans plusieurs formats"""
    
    # Sauvegarder le JSON complet
    json_file = output_dir / f"{pdf_name}.json"
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"  JSON sauvegardé: {json_file}")
    
    # Créer un fichier Markdown lisible
    md_file = output_dir / f"{pdf_name}.md"
    with open(md_file, 'w', encoding='utf-8') as f:
        # Métadonnées
        meta = data.get('metadata', {})
        f.write(f"# {meta.get('titre', 'Document')}\n\n")
        f.write(f"**Auteur**: {meta.get('auteur', 'N/A')}\n\n")
        f.write(f"**Année**: {meta.get('annee', 'N/A')}\n\n")
        f.write(f"**Type**: {meta.get('type_document', 'N/A')}\n\n")
        f.write(f"**Institution**: {meta.get('institution', 'N/A')}\n\n")
        
        f.write(f"## Résumé\n\n{meta.get('resume', 'N/A')}\n\n")
        
        # Mots-clés
        if meta.get('mots_cles'):
            f.write(f"**Mots-clés**: {', '.join(meta['mots_cles'])}\n\n")
        
        # Statistiques
        stats = data.get('statistiques', {})
        f.write(f"## Statistiques\n\n")
        f.write(f"- Pages extraites: {stats.get('nombre_pages_extraites', 0)}\n")
        f.write(f"- Images: {stats.get('nombre_images', 0)}\n")
        f.write(f"- Formules: {stats.get('nombre_formules', 0)}\n")
        f.write(f"- Tableaux: {stats.get('nombre_tableaux', 0)}\n\n")
        
        f.write("---\n\n")
        
        # Contenu par page
        for page in data.get('pages', []):
            f.write(f"## Page {page.get('numero', '?')}\n\n")
            
            # Titres de sections
            if page.get('titres_sections'):
                f.write(f"**Sections**: {', '.join(page['titres_sections'])}\n\n")
            
            # Texte
            contenu = page.get('contenu_textuel', '')
            if contenu:
                f.write(f"### Contenu\n\n{contenu}\n\n")
            
            # Images
            if page.get('images'):
                f.write(f"### Images et illustrations\n\n")
                for idx, img in enumerate(page['images'], 1):
                    f.write(f"**Image {idx}** - Type: {img.get('type', 'N/A')}\n")
                    f.write(f"- {img.get('description', 'N/A')}\n")
                    if img.get('legende'):
                        f.write(f"- Légende: {img['legende']}\n")
                    f.write(f"\n")
            
            # Formules
            if page.get('formules'):
                f.write(f"### Formules mathématiques\n\n")
                for idx, formule in enumerate(page['formules'], 1):
                    f.write(f"**Formule {idx}**\n")
                    f.write(f"```latex\n{formule.get('latex', 'N/A')}\n```\n")
                    if formule.get('explication'):
                        f.write(f"{formule['explication']}\n")
                    f.write(f"\n")
            
            # Tableaux
            if page.get('tableaux'):
                f.write(f"### Tableaux\n\n")
                for idx, tableau in enumerate(page['tableaux'], 1):
                    f.write(f"**{tableau.get('titre', f'Tableau {idx}')}**\n\n")
                    f.write(f"{tableau.get('donnees', 'N/A')}\n\n")
                    if tableau.get('analyse'):
                        f.write(f"*Analyse*: {tableau['analyse']}\n")
                    f.write(f"\n")
            
            f.write("---\n\n")
    
    print(f"  Markdown sauvegardé: {md_file}")
    
    # Créer aussi un fichier texte simple
    txt_file = output_dir / f"{pdf_name}_simple.txt"
    with open(txt_file, 'w', encoding='utf-8') as f:
        for page in data.get('pages', []):
            f.write(f"\n{'='*60}\n")
            f.write(f"PAGE {page.get('numero', '?')}\n")
            f.write(f"{'='*60}\n\n")
            f.write(page.get('contenu_textuel', '') + "\n")
    
    print(f"  Texte simple sauvegardé: {txt_file}")

def process_all_pdfs(chunk_size=10):
    """Traite tous les PDFs du dossier raw"""
    
    raw_dir = Path("data/raw")
    processed_dir = Path("data/processed")
    processed_dir.mkdir(exist_ok=True, parents=True)
    
    pdf_files = list(raw_dir.glob("*.pdf"))
    
    if not pdf_files:
        print("Aucun fichier PDF trouvé dans data/raw/")
        return
    
    print(f"\n{len(pdf_files)} fichier(s) PDF trouvé(s)")
    print(f"Taille des chunks: {chunk_size} pages\n")
    
    for pdf_file in pdf_files:
        print(f"\n{'='*50}")
        print(f"Traitement de {pdf_file.name}...")
        print('='*50)
        
        try:
            result = extract_pdf_with_gemini(str(pdf_file), chunk_size)
            
            # Sauvegarder le résultat structuré
            save_structured_output(result, processed_dir, pdf_file.stem)
            
            print(f"\n{pdf_file.name} traité avec succès")
            print(f"  Pages extraites: {result['statistiques']['nombre_pages_extraites']}")
            print(f"  Images: {result['statistiques']['nombre_images']}")
            print(f"  Formules: {result['statistiques']['nombre_formules']}")
            print(f"  Tableaux: {result['statistiques']['nombre_tableaux']}")
            
        except Exception as e:
            print(f"\nErreur avec {pdf_file.name}: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    # Vérifier la clé API
    if not os.getenv('GEMINI_API_KEY'):
        print("ERREUR: GEMINI_API_KEY non trouvée dans .env")
        exit(1)
    
    print("Démarrage de l'extraction structurée des PDFs avec Gemini")
    print("Traitement par sections pour éviter les problèmes de taille")
    
    # Vous pouvez ajuster chunk_size (nombre de pages par requête)
    # Plus petit = plus de requêtes mais plus fiable
    # Plus grand = moins de requêtes mais risque d'erreur
    process_all_pdfs(chunk_size=10)
    
    print("\n" + "="*50)
    print("Traitement terminé")
    print("="*50)