# TurboChat

[English](README.md)

Un assistant de recherche en local sur vos propres documents. On ajoute des PDF, des fichiers Markdown, du texte ou des pages web, on pose une question, et chaque phrase de la réponse renvoie à un passage (fichier, page, extrait cité). Une étape de vérification compare chaque phrase aux passages retrouvés et signale celles qu'ils ne soutiennent pas.

![La page de recherche : documents, question, réponse vérifiée et sources](docs/img/research.png)

## Pourquoi

Je voulais des réponses que l'on peut vérifier. La plupart des outils « discuter avec son PDF » rendent un paragraphe fluide et laissent le lecteur faire confiance. Ici la réponse arrive avec les passages sur lesquels elle s'appuie, et une phrase que les passages ne soutiennent pas est surlignée au lieu d'être présentée comme un fait.

Le dépôt est parti d'une application de chat d'aide scolaire avec des quiz. Ce périmètre est parti dans un autre projet, et le code des quiz est rangé dans `legacy/quiz/`.

## Ce que ça fait

- Ingère les PDF (numéros de page conservés), le Markdown et le HTML (hiérarchie des titres conservée), le texte brut et les URL.
- Découpe en passages qui suivent la structure : un passage ne traverse pas un titre.
- Récupère avec BM25 et la similarité vectorielle, fusionne les classements (reciprocal rank fusion) et reclasse les 20 premiers avec un score heuristique.
- Répond avec un générateur configurable : aucun (extractif, hors ligne), un modèle local via Ollama, ou n'importe quelle API compatible OpenAI.
- Cite le fichier, la page, la section et la phrase exacte de la source.
- Vérifie chaque phrase : citation inexistante, nombre inventé, termes absents des passages cités, négation inversée.
- Dit qu'il ne sait pas quand rien de pertinent n'est trouvé.

L'ancienne page de chat, les adaptateurs de fournisseurs et une page RAG basée sur Chroma sont toujours là, voir « Limites ».

## Pile technique

Python 3.10+, FastAPI, SQLite, NumPy, pypdf, BeautifulSoup. React 18, Vite 7, Mantine. En option : Ollama ou une API compatible OpenAI.

## Lancer

```bash
make setup      # venv dans backend/.venv, npm ci dans frontend/
make backend    # http://127.0.0.1:8000
make frontend   # http://localhost:3000
```

Ouvrir http://localhost:3000, ajouter un document, poser une question. Sans configuration, les réponses sont extractives : des phrases copiées de vos documents. Pour obtenir des réponses rédigées, configurer un générateur dans `backend/.env` (copier `backend/.env.example`) :

```bash
# En local, avec Ollama (ollama pull llama3.1:8b ; ollama pull nomic-embed-text)
LLM_PROVIDER=ollama
LLM_MODEL=llama3.1:8b
EMBEDDINGS=ollama

# ou une API compatible OpenAI
LLM_PROVIDER=openai
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=llama-3.3-70b-versatile
LLM_API_KEY=...
```

Si vous changez `EMBEDDINGS`, ré-ajoutez vos documents : les vecteurs de deux modèles différents ne sont pas comparables.

Avec Docker : `docker compose up --build`, puis http://localhost:3000. (J'ai écrit ces fichiers sans pouvoir les construire sur la machine utilisée, voir `docs/SECURITY_AUDIT.md`.)

Si le port 8000 est pris, lancer le backend avec `--port` et ajuster `VITE_API_URL` et `CORS_ORIGINS`.

## Tests et évaluation

```bash
make test    # 52 tests : API, ingestion, récupération, vérificateur, sécurité
make eval    # harnais d'évaluation
```

La CI (`.github/workflows/ci.yml`) lance les tests en Python 3.10 et 3.12, compile le front et exécute `npm audit`.

### Résultats de l'évaluation

Obtenus avec `make eval` en configuration par défaut (générateur extractif, embeddings par hachage, sans réseau). Chiffres bruts : `docs/eval-results.json`.

Corpus : 8 courts documents (SQLite, Git, cache HTTP, TLS 1.3, ownership en Rust, MVCC de PostgreSQL, couches Docker, OAuth 2.0), écrits pour ce dépôt, en français et en anglais. Questions : 24 avec réponse, chacune avec une phrase de preuve connue, et 6 sans réponse.

| Récupération | hit@1 | hit@3 | hit@5 | MRR |
|---|---|---|---|---|
| BM25 seul | 1,00 | 1,00 | 1,00 | 1,00 |
| BM25 + vecteurs (RRF) | 0,96 | 0,96 | 1,00 | 0,97 |
| BM25 + vecteurs + rerank | 1,00 | 1,00 | 1,00 | 1,00 |

| Réponses (générateur extractif) | Résultat |
|---|---|
| Réponses contenant l'information attendue | 0,75 |
| Phrases jugées soutenues par le vérificateur | 1,00 |
| Citations dont l'extrait est textuel | 1,00 |
| Abstention sur les 6 questions sans réponse | 1,00 |

| Vérificateur, 24 phrases étiquetées à la main (10 soutenues, 14 non soutenues) | Résultat |
|---|---|
| Précision sur « non soutenue » | 1,00 |
| Rappel sur « non soutenue » | 0,93 (13 sur 14) |

Comment lire ces chiffres :

- Le corpus est petit et les questions partagent beaucoup de mots avec leur preuve : toutes les variantes de récupération sont au plafond ou presque. Cela montre que la chaîne fonctionne sur des cas faciles. Cela ne montre pas que le reranking ou les vecteurs aident, ni ce qui se passe sur des collections grandes ou désordonnées.
- Avec l'embedder par hachage, la partie vectorielle est lexicale, donc « hybride » veut dire deux signaux lexicaux. Je n'ai pas mesuré d'embeddings sémantiques (Ollama, OpenAI) : le chemin de code existe et n'est couvert que par un test simulé.
- Le générateur extractif recopie des phrases de la source, donc une fidélité de 1,00 est attendue et ne prouve pas grand-chose. Le vrai test de fidélité est celui du vérificateur sur des phrases étiquetées ; j'ai écrit ces phrases et les règles du vérificateur moi-même, le rappel est donc optimiste. L'unique oubli est un antonyme (« empêche » contre « permet ») qu'un contrôle lexical ne voit pas.
- Je n'ai pas lancé le harnais avec un vrai LLM. Pour le faire : définir `LLM_PROVIDER` puis `make eval`.

## Architecture

```mermaid
flowchart LR
    UI[Interface React] --> API[FastAPI /research]
    API --> ING[Ingestion : PDF, MD, HTML, URL]
    API --> RET[Récupération : BM25 + vecteurs + rerank]
    API --> GEN[Générateur : extractif / Ollama / compatible OpenAI]
    API --> VER[Vérificateur]
    ING --> DB[(SQLite)]
    RET --> DB
```

Le détail, avec les règles de récupération et de vérification : `docs/ARCHITECTURE.md` (en anglais).

## Sécurité

L'audit et ce qui reste ouvert sont dans `docs/SECURITY_AUDIT.md` (en anglais). En bref : l'API n'a pas d'authentification et n'écoute que sur la boucle locale par défaut ; l'ajout d'URL refuse les adresses non publiques ; les envois de fichiers sont filtrés par extension et par taille ; les secrets ne sont jamais écrits sur disque ni journalisés.

## Limites

- Le vérificateur est lexical. Il attrape les ajouts, les chiffres faux, les mauvaises citations et les négations inversées, pas les contradictions subtiles.
- Un passage retient la page où il commence ; un passage à cheval sur un saut de page cite la première page.
- Les PDF scannés n'ont pas de texte et sont refusés (pas d'OCR).
- L'index est reconstruit en mémoire quand les documents changent : correct pour des milliers de passages, pas des millions.
- Les anciennes pages de chat, de consommation de tokens et de RAG Chroma sont toujours dans l'application. Elles partagent `app.py` et utilisent l'ancienne chaîne. Le nouveau travail est dans `backend/research/` et la page « Recherche documentaire ». L'interface est en français.

## Notes

Les premiers commits de ce dépôt portent l'adresse factice `nazir.yaye@example.com`. Ce n'est pas une vraie boîte mail ; le compte est [WKingston17](https://github.com/WKingston17). J'ai laissé l'historique tel quel.

## Licence

MIT, voir `LICENSE`.
