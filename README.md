# Copilote Opportunités & Agenda

Atelier **Building AI Agents** — étape 0.

Le frontend Next.js est déjà complet. Le backend appelle le LLM **sans outil** : la réponse peut halluciner.

```bash
cd backend
python -m venv .venv
pip install -r requirements.txt
copy .env.example .env
uvicorn main:app --reload --port 8000
```

```bash
cd frontend
copy .env.example .env.local
npm install
npm run dev
```

Prompt de démo (bouton dans l'UI) :

> Trouve-moi 3 offres développeur Full Stack ou IA en remote ou en Afrique de l'Ouest, enregistre les meilleures dans ma short-list, donne-moi la météo à Cotonou pour demain, prépare un email récapitulatif à m'envoyer et programme un créneau de 45 minutes demain à 9h dans mon Google Calendar pour postuler.
