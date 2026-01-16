"""
Handler pour l'extraction avec Gemini API
Remplace les images, tableaux et formules par du texte
"""
from google import genai
from google.genai import types
import os
from dotenv import load_dotenv
from PIL import Image
import io
import time
from typing import Optional

load_dotenv()


class GeminiHandler:
    """Gère les appels à Gemini pour extraction visuelle"""
    
    def __init__(self):
        """Initialise le client Gemini"""
        self.client = genai.Client(api_key=os.getenv('GEMINI_API_KEY'))
        self.model = 'gemini-2.5-flash'
        self.generation_config = types.GenerateContentConfig(
            temperature=0.1
        )
    
    def analyze_image(self, image: Image.Image, context: str = "") -> str:
        """
        Analyse une image et retourne une description textuelle
        
        Args:
            image: Image PIL
            context: Contexte textuel autour de l'image
            
        Returns:
            Description de l'image/graphique
        """
        prompt = f"""
Tu es un expert en analyse de documents académiques.

Contexte du document : {context if context else "Document académique"}

Analyse cette image et fournis une description DÉTAILLÉE et PRÉCISE.

Si c'est un GRAPHIQUE/DIAGRAMME :
- Décris le type (barres, courbes, camembert, etc.)
- Explique ce qui est représenté sur chaque axe
- Donne les valeurs importantes
- Décris les tendances observées

Si c'est une PHOTO/ILLUSTRATION :
- Décris ce qui est visible
- Explique le lien avec le contexte

Si c'est un SCHÉMA/DIAGRAMME :
- Décris la structure
- Explique les relations entre éléments

Retourne UNIQUEMENT la description en texte, sans préambule.
"""
        
        try:
            # Convertit l'image en bytes
            img_byte_arr = io.BytesIO()
            image.save(img_byte_arr, format='PNG')
            img_byte_arr.seek(0)
            
            # Upload de l'image
            uploaded_file = self.client.files.upload(
                file=img_byte_arr,
                config=types.UploadFileConfig(mime_type='image/png')
            )
            
            # Attend le traitement
            while uploaded_file.state == "PROCESSING":
                time.sleep(1)
                uploaded_file = self.client.files.get(name=uploaded_file.name)
            
            if uploaded_file.state == "FAILED":
                return "[Image non analysable]"
            
            # Génère la description
            response = self.client.models.generate_content(
                model=self.model,
                contents=[prompt, uploaded_file],
                config=self.generation_config
            )
            
            # Supprime le fichier
            self.client.files.delete(name=uploaded_file.name)
            
            return response.text.strip()
            
        except Exception as e:
            print(f"    Erreur analyse image: {e}")
            return f"[Erreur analyse image: {str(e)}]"
    
    def extract_table(self, image: Image.Image) -> str:
        """
        Extrait les données d'un tableau
        
        Args:
            image: Image du tableau
            
        Returns:
            Tableau au format texte (lignes séparées par \n, colonnes par |)
        """
        prompt = """
Extrait le contenu de ce tableau.

Retourne les données au format :
Colonne1 | Colonne2 | Colonne3
Valeur1 | Valeur2 | Valeur3
Valeur4 | Valeur5 | Valeur6

IMPORTANT:
- Utilise " | " pour séparer les colonnes
- Une ligne par rangée
- Première ligne = en-têtes si présents
- Retourne UNIQUEMENT le tableau, pas de texte avant/après
"""
        
        try:
            # Convertit l'image en bytes
            img_byte_arr = io.BytesIO()
            image.save(img_byte_arr, format='PNG')
            img_byte_arr.seek(0)
            
            # Upload de l'image
            uploaded_file = self.client.files.upload(
                file=img_byte_arr,
                config=types.UploadFileConfig(mime_type='image/png')
            )
            
            # Attend le traitement
            while uploaded_file.state == "PROCESSING":
                time.sleep(1)
                uploaded_file = self.client.files.get(name=uploaded_file.name)
            
            if uploaded_file.state == "FAILED":
                return "[Tableau non extractible]"
            
            # Génère l'extraction
            response = self.client.models.generate_content(
                model=self.model,
                contents=[prompt, uploaded_file],
                config=self.generation_config
            )
            
            # Supprime le fichier
            self.client.files.delete(name=uploaded_file.name)
            
            return response.text.strip()
            
        except Exception as e:
            print(f"    Erreur extraction tableau: {e}")
            return f"[Erreur extraction tableau: {str(e)}]"
    
    def extract_formula(self, image: Image.Image) -> str:
        """
        Extrait une formule mathématique en LaTeX
        
        Args:
            image: Image de la formule
            
        Returns:
            Formule en LaTeX
        """
        prompt = """
Convertis cette formule mathématique en code LaTeX.

Retourne UNIQUEMENT le code LaTeX, sans $$, sans explication.

Exemple :
Si tu vois : F1 = 2 × (P × R) / (P + R)
Retourne : F_1 = 2 \\times \\frac{P \\times R}{P + R}
"""
        
        try:
            # Convertit l'image en bytes
            img_byte_arr = io.BytesIO()
            image.save(img_byte_arr, format='PNG')
            img_byte_arr.seek(0)
            
            # Upload de l'image
            uploaded_file = self.client.files.upload(
                file=img_byte_arr,
                config=types.UploadFileConfig(mime_type='image/png')
            )
            
            # Attend le traitement
            while uploaded_file.state == "PROCESSING":
                time.sleep(1)
                uploaded_file = self.client.files.get(name=uploaded_file.name)
            
            if uploaded_file.state == "FAILED":
                return "[Formule non extractible]"
            
            # Génère l'extraction
            response = self.client.models.generate_content(
                model=self.model,
                contents=[prompt, uploaded_file],
                config=self.generation_config
            )
            
            # Supprime le fichier
            self.client.files.delete(name=uploaded_file.name)
            
            return response.text.strip()
            
        except Exception as e:
            print(f"    Erreur extraction formule: {e}")
            return f"[Erreur extraction formule: {str(e)}]"