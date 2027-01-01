# CyberSûr : un assistant contre les arnaques en ligne

CyberSûr répond en français aux questions sur le hameçonnage, la fraude à la carte bancaire, les mots de passe et les achats en ligne. Il peut aussi analyser un message suspect.

- **Modèle** : Llama 3.2 3B, spécialisé par fine-tuning (LoRA) et servi par Ollama
- **Recherche documentaire (RAG)** : réponses appuyées sur `app/connaissances.md`, avec les sources
- **Déploiement** : CloudFormation, Amazon ECR et GitHub Actions, sur AWS Academy

| Dossier | Rôle |
| --- | --- |
| `app/` | L'API (`main.py`), la recherche (`recherche.py`) et la page web |
| `finetune/` | Les données, la création du modèle et sa mesure |
| `infra/` | La description du serveur AWS |
| `tests/` | Les tests lancés par le pipeline |
| `.github/workflows/` | Le pipeline CI/CD |

Projet pédagogique. En cas de fraude réelle, contactez votre banque et les autorités.
Réalisé par Hiba Ibraham
