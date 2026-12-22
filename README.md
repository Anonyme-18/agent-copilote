# Copilote Opportunités & Agenda

Atelier pratique **Building AI Agents** (60 min) — Cotonou.

L'agent cherche des offres Full Stack / IA, enregistre une short-list, lit la météo, puis **prépare** un email et un créneau Google Calendar. Les deux dernières actions n'aboutissent qu'après validation humaine.

## Architecture

```
backend/     FastAPI + boucle agent + outils + SQLite
frontend/    Next.js (App Router) — interface uniquement
```

Branches pédagogiques :

| Branche | Contenu |
|---|---|
| `step-0-starter` | UI complète + LLM sans outils (hallucinations) |
| `step-1-tools` | Tool-calling + Tavily + WeatherAPI + trace |
| `step-2-memory` | SQLite, historique `tool`, `save_offer` |
| `step-3-guardrails` | HITL email/agenda, plafond, timeouts, Pydantic |
| `step-4-deploy` / `main` | `DEMO_OFFLINE=1`, Docker, Render, Netlify, tests |

## Démarrage local

### Backend

```bash
cd backend
python -m venv .venv
# Windows : .venv\Scripts\activate
# Linux / macOS : source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# laisser DEMO_OFFLINE=1 pour une démo sans clés
uvicorn main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
cp .env.example .env.local
npm ci
npm run dev
```

Ouvrir [http://localhost:3000](http://localhost:3000). L'indicateur **OFFLINE** ou **LIVE** vient de `GET /api/health`.

## Prompt unifié de démo

Bouton **Démo complète** dans l'UI :

> Trouve-moi 3 offres développeur Full Stack ou IA en remote ou en Afrique de l'Ouest, enregistre les meilleures dans ma short-list, donne-moi la météo à Cotonou pour demain, prépare un email récapitulatif à m'envoyer et programme un créneau de 45 minutes demain à 9h dans mon Google Calendar pour postuler.

Les cartes **Approuver** / **Refuser** apparaissent à droite. Rien n'est envoyé ni créé avant `POST /api/approvals/{token}/confirm`. Les jetons à usage unique sont stockés en base SQLite, réservés atomiquement lors de la confirmation et ne sont jamais exposés dans l'historique `tool` envoyé au LLM.

## Mode `DEMO_OFFLINE=1`

Tous les outils externes (Tavily, WeatherAPI, SMTP, Google Calendar) renvoient des mocks réalistes (offres Afrique de l'Ouest, météo Cotonou, simulation d'envoi et d'agenda). Sans `OPENAI_API_KEY`, un planificateur local rejoue la même boucle d'outils pour que la démo tienne sans Wi-Fi.

## API

- `GET /api/health`
- `POST /api/chat` `{ session_id, message }`
- `GET /api/sessions/{session_id}`
- `POST /api/approvals/{token}/confirm`
- `POST /api/approvals/{token}/reject`

## Tests & vérifications

```bash
cd backend && pytest -v
cd frontend && npx tsc --noEmit && npm run lint && npm run build
```

## Déploiement

- Backend : Render via `render.yaml` + `backend/Dockerfile` (variables optionnelles en mode live : `SMTP_*`, `GOOGLE_*`)
- Frontend : Netlify via `netlify.toml` (pas Vercel)
- Variable frontend : `NEXT_PUBLIC_API_URL=https://<votre-backend>.onrender.com`
- Variable backend : `CORS_ORIGINS=https://<votre-site>.netlify.app`

## Live coding

La boucle à projeter est `backend/agent.py` (~115 lignes). Les outils vivent dans `backend/tools/`. L'UI n'a pas besoin d'être modifiée pendant l'atelier.
