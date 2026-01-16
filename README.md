# RAG Chatbot - Assistant Académique

## Objectif
Développer un chatbot intelligent basé sur une architecture RAG (Retrieval-Augmented Generation) pour aider les étudiants dans leurs recherches académiques. Le système exploite les mémoires et rapports existants de l'école pour fournir des réponses précises, des références pertinentes et des liens vers des travaux similaires.

## Structure du Projet
```
rag-chatbot/
│
├── data/
│   ├── raw/                    # PDFs des mémoires bruts
│   ├── processed/              # Textes extraits et nettoyés
│   └── metadata.json           # Métadonnées des documents
│
├── embeddings/
│   └── vector_store/           # Base de données vectorielle (ChromaDB)
│
├── src/
│   ├── preprocessing/          # Extraction et nettoyage des PDFs
│   ├── vectorization/          # Création des embeddings
│   ├── retrieval/              # Recherche de similarité
│   └── generation/             # Génération des réponses (LLM)
│
├── app/
│   └── chatbot.py              # Interface utilisateur (Streamlit)
│
└── config/
    └── config.yaml             # Configuration et paramètres
```

## Pipeline RAG

### 1. Prétraitement
- **Extraction** : Conversion des PDFs en texte via Google Gemini API
- **Nettoyage** : Suppression des éléments non pertinents
- **Chunking** : Découpage en segments de ~500 mots
- **Métadonnées** : Extraction (titre, auteur, année, thème)

### 2. Vectorisation
- Transformation des chunks en embeddings vectoriels
- Stockage dans ChromaDB pour recherche rapide

### 3. Retrieval (Recherche)
- Vectorisation de la question utilisateur
- Recherche des top-k chunks les plus similaires
- Récupération des sources pertinentes

### 4. Generation (Réponse)
- Envoi de la question + contexte récupéré au LLM (Gemini)
- Génération d'une réponse avec citations des sources
- Affichage des liens vers les documents originaux

### 5. Interface Utilisateur
- Chat interactif via Streamlit
- Affichage des réponses + références
- Accès aux documents sources

## Technologies Utilisées
- **LLM** : Google Gemini 1.5 Flash
- **Embeddings** : Sentence-BERT / Google Embeddings
- **Vector DB** : ChromaDB
- **Framework** : LangChain
- **Interface** : Streamlit
- **Langage** : Python 3.10+

## Installation
```bash
pip install -r requirements.txt
```

## Configuration
Créer un fichier `.env` avec :
```
GEMINI_API_KEY=votre_clé_api
```

## Utilisation
```bash
# Prétraitement des PDFs
python src/preprocessing/pdf_extractor.py

# Lancer le chatbot
streamlit run app/chatbot.py
```

## Auteurs
Etudiants ENSAE 