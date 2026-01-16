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

def process_all_pdfs(chunk_size=10):
    """Traite tous les PDFs du dossier raw - SAUVEGARDE UNIQUEMENT JSON"""
    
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
            
            # Sauvegarder UNIQUEMENT le JSON
            json_file = processed_dir / f"{pdf_file.stem}.json"
            with open(json_file, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            
            print(f"\n✓ {pdf_file.name} traité avec succès")
            print(f"  JSON sauvegardé: {json_file}")
            print(f"  Pages extraites: {result['statistiques']['nombre_pages_extraites']}")
            print(f"  Images: {result['statistiques']['nombre_images']}")
            print(f"  Formules: {result['statistiques']['nombre_formules']}")
            print(f"  Tableaux: {result['statistiques']['nombre_tableaux']}")
            
        except Exception as e:
            print(f"\n✗ Erreur avec {pdf_file.name}: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    # Vérifier la clé API
    if not os.getenv('GEMINI_API_KEY'):
        print("ERREUR: GEMINI_API_KEY non trouvée dans .env")
        exit(1)
    
    print("Démarrage de l'extraction structurée des PDFs avec Gemini")
    print("Sauvegarde uniquement en JSON")
    
    process_all_pdfs(chunk_size=10)
    
    print("\n" + "="*50)
    print("Traitement terminé")
    print("="*50)