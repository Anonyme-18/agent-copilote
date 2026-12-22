# Frontend — Copilote Opportunités & Agenda

Interface Next.js (App Router, TypeScript, Tailwind CSS) pour l'atelier **Building AI Agents**.

## Développement local

```bash
cp .env.example .env.local
npm ci
npm run dev
```

## Vérifications

```bash
npx tsc --noEmit
npm run lint
npm run build
```

## Déploiement

Le déploiement se fait sur **Netlify** via le fichier `netlify.toml` à la racine du dépôt (variable requise : `NEXT_PUBLIC_API_URL`). Voir le `README.md` racine pour l'architecture complète.
