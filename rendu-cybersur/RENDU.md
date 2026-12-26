# Rendu : CyberSûr, un assistant contre les arnaques en ligne

**Nom :** Hiba Ibraham · **Classe :** À COMPLÉTER · **Date :** 26 décembre 2026

**Dépôt :** https://github.com/hibaibraham/cybersur

J'ai refait les labs 0 à 8 avec un autre sujet que l'école : la prévention des arnaques en ligne (hameçonnage, fraude à la carte bancaire, mots de passe). Ce sujet concerne tout le monde, et une bonne information peut éviter une perte d'argent.

Le numéro de compte AWS et l'adresse e-mail sont masqués sur les captures, car le dépôt est public.

## Résumé

| Demandé par les labs | Mon résultat | Où |
| --- | --- | --- |
| Interface avec une version issue du pipeline | Version `f924deb`, puis `9e74116` | [Lab 5](#lab-5--pipeline-cicd) |
| Un déploiement vert et un test rouge non déployé | 5 exécutions vertes, 1 rouge | [Lab 5](#lab-5--pipeline-cicd) |
| Assistant affiné et rappels avant/après | 24,3 % avant, 82,5 % après | [Lab 6](#lab-6--modèle-affiné) |
| RAG : sources, quatre rappels, mise à jour | Jusqu'à 96,2 % ; mot « quishing » ajouté | [Lab 7](#lab-7--recherche-documentaire-rag) |
| Trois mesures du lab 8 | 10,9 s seul ; 32,2 s à trois ; 0,25 $ pour 1 000 réponses | [Lab 8](#lab-8--mesurer-superviser-nettoyer) |
| Questions des labs 1 à 8 | Répondues à la fin de chaque lab | Chaque lab |

---

## Lab 0 — Préparation

- Console AWS ouverte dans la région `us-east-1`.
- Dépôt public `hibaibraham/cybersur` créé vide, puis rempli avec mes fichiers.

---

## Lab 1 — Servir un LLM à la main sur EC2

J'ai créé l'instance `llm-manuel` (`t3.large`), installé Docker et Ollama, puis téléchargé `llama3.2:3b`.

![Instance llm-manuel en cours d'exécution](captures/lab1-instance.png)

Première réponse du modèle, avec la vitesse :

![Réponse du modèle : 58 tokens à 2,8 tokens par seconde](captures/lab1-reponse-vitesse.png)

Mémoire utilisée :

![Le modèle occupe 2,6 Go et utilise 100 % du processeur](captures/lab1-memoire.png)

La même question posée deux fois de suite :

![Deux appels successifs](captures/lab1-deux-appels.png)

| Mesure | 1er appel | 2e appel |
| --- | --- | --- |
| Chargement du modèle | 5,9 s | 0,0009 s |
| Vitesse d'écriture | 2,72 tokens/s | 2,88 tokens/s |
| Durée totale | 28,2 s | 23,7 s |

Le premier appel charge le modèle en mémoire. Au deuxième, il est déjà chargé. La vitesse d'écriture reste presque la même, car elle dépend du processeur.

**Limite observée :** le modèle de base définit mal le hameçonnage. Il parle de « rumeurs » ou de « se venger », et pas de faux message.

### Questions

**1. Pourquoi le port 11434 est-il lié à `127.0.0.1` et non ouvert sur Internet ?**

Ollama ne demande aucun mot de passe. Si le port était public, n'importe qui pourrait utiliser le modèle, le supprimer ou saturer le serveur. Avec `127.0.0.1`, seul le serveur lui-même peut lui parler.

**2. Qu'est-ce qui a permis la connexion sans mot de passe ni clé ?**

Session Manager. Un agent installé sur l'instance se connecte à AWS, et le profil `LabInstanceProfile` lui en donne le droit. Mon identité est vérifiée par ma session AWS. Le port 22 reste fermé.

**3. Que se passerait-il avec une instance `t3.medium` (4 Gio de mémoire) ?**

Pendant mon test, le conteneur Ollama utilisait 4,1 Gio à lui seul. Une `t3.medium` n'a que 4 Gio au total : il n'y aurait plus de place pour Linux et l'application. Le serveur serait très lent, ou le modèle serait arrêté par manque de mémoire.

---

## Lab 2 — API et interface web

Sans code d'accès, la question est refusée :

![Échec : code d'accès invalide](captures/lab2-refus-sans-code.png)

Avec le bon code, le modèle répond :

![Réponse dans l'interface, version dev](captures/lab2-reponse.png)

**Mesure :** 57,3 s et 8 caractères par seconde, soit environ 1,8 token par seconde (8 ÷ 4,4). C'est moins qu'au lab 1, car cette durée compte aussi l'attente avant le premier mot.

### Questions

**1. Quelles sont les routes de l'API ?**

- `GET /` : la page web
- `GET /api/health` : l'état du service
- `POST /api/chat` : la discussion
- `GET /api/recherche` : les passages trouvés par le RAG (utilisée au lab 7)

**2. À quelle ligne le prompt système est-il ajouté ? Pourquoi le navigateur n'a-t-il pas le droit d'envoyer un message de rôle `system` ?**

Dans `app/main.py`, ligne 161 : `messages.insert(0, {"role": "system", "content": systeme})`. Le rôle `system` fixe les consignes du modèle. Si le navigateur pouvait l'envoyer, un utilisateur pourrait remplacer ces consignes. La fonction `verifier_messages` refuse donc ce rôle avec une erreur 422.

**3. Quelles limites protègent le service contre une requête abusive ?**

Le code d'accès (erreur 401), 20 messages au maximum et 4 000 caractères au maximum par message (erreur 422). Il n'y a pas de limite du nombre de requêtes par minute : c'est une amélioration possible.

---

## Lab 3 — Image conteneur dans Amazon ECR

L'image `v1` est dans le dépôt privé `llm-app`. Elle fait 61,02 Mo et date du 26 décembre 2026 à 18:12.

![Image v1 dans Amazon ECR](captures/lab3-image-v1.png)

La première ligne montre que l'application tourne avec la version `v1`. Les dernières lignes montrent le rôle utilisé par le serveur :

![Version v1 en service et rôle LabRole](captures/lab3-version-v1-role.png)

### Questions

**1. Aucune clé AWS n'a été saisie : d'où viennent les droits de pousser dans ECR ?**

Du rôle `LabRole`, attaché au serveur par `LabInstanceProfile`. AWS donne au serveur des identifiants temporaires, renouvelés automatiquement. La commande `aws sts get-caller-identity` affiche bien `assumed-role/LabRole`.

**2. Pourquoi une étiquette `v1` plutôt que `latest` ?**

`v1` désigne une version précise : on sait ce qui tourne et on peut y revenir. `latest` change de contenu à chaque envoi, donc on ne sait plus quelle version est en service.

**3. Le modèle de 2 Go n'est pas dans l'image. Où est-il, et quel est l'avantage ?**

Il est dans le volume Docker `ollama`, sur le disque du serveur. L'image reste petite (61 Mo), donc rapide à construire et à envoyer. On peut aussi mettre l'application à jour sans retélécharger le modèle.

---

## Lab 4 — Tout recréer avec CloudFormation

J'ai supprimé l'instance faite à la main :

![Instance llm-manuel résiliée](captures/lab4-manuel-supprime.png)

Puis CloudFormation a tout recréé à partir de `infra/stack.yaml` :

![Pile cybersur en CREATE_COMPLETE](captures/lab4-pile.png)

![Sorties de la pile : InstanceId et Url](captures/lab4-sorties.png)

Le site répond à l'adresse donnée par `Url`, sans installation à la main :

![Interface du serveur créé par CloudFormation](captures/lab4-interface.png)

### Questions

**À quoi sert la ligne `until docker compose exec -T ollama ollama list; do sleep 2; done` ?**

Juste après son démarrage, Ollama n'est pas encore prêt. Cette ligne réessaie toutes les 2 secondes jusqu'à ce qu'il réponde. Sans elle, le téléchargement du modèle pourrait échouer.

**1. Le modèle ne crée aucun rôle IAM. Pourquoi, dans le Learner Lab ?**

Le Learner Lab interdit de créer des rôles ou des utilisateurs IAM. On utilise donc le profil déjà fourni, `LabInstanceProfile`.

**2. Le code d'accès est déclaré `NoEcho`. Que cache cette option, et que ne cache-t-elle pas ?**

Elle masque le code dans la console et les commandes CloudFormation. Elle ne le chiffre pas : il reste lisible sur le serveur dans `/opt/llm/.env`, et dans les données de démarrage de l'instance.

**3. Citez deux avantages d'une pile par rapport aux gestes du lab 1.**

- Elle est **reproductible** : une commande recrée le même serveur, sans oubli.
- Elle est **versionnée et facile à supprimer** : le fichier est dans Git, et toutes les ressources partent en une seule fois.

---

## Lab 5 — Pipeline CI/CD

À chaque `git push`, le job `test` vérifie le code sur une machine de GitHub, puis `deploy` met à jour mon serveur.

Première version livrée par le pipeline (`f924deb` au lieu de `dev`) :

![Interface avec la version f924deb](captures/lab5-version-pipeline.png)

Après ma modification du titre, le site affiche « CyberSûr de hiba » et la version `9e74116` :

![Nouveau titre et version 9e74116](captures/lab5-modification.png)

Historique : trois exécutions vertes, puis une rouge. J'avais remplacé la limite de 4 000 caractères par 400 000, et le test `test_message_trop_long` a bloqué l'erreur. J'ai ensuite remis 4 000 (commit `05fda0a`).

![Historique Actions avec une exécution rouge](captures/lab5-historique-actions.png)

Détail de l'exécution rouge : `test` a échoué et `deploy` a été ignoré, donc le site n'a pas changé.

![test en échec et deploy ignoré](captures/lab5-test-rouge.png)

Historique complet à la fin du travail : cinq exécutions vertes et une rouge. Chaque `deploy` vert a été exécuté par le runner installé sur mon serveur.

![Historique complet des six exécutions](captures/lab5-historique-complet.png)

Une image par version déployée. La version rouge `c8f7e6a` n'est pas dans la liste : elle n'a jamais été déployée.

![Cinq images dans ECR](captures/lab5-images-ecr.png)

### Questions

**1. Quelle étape du pipeline est de l'intégration continue, laquelle du déploiement continu ?**

`test` est l'intégration continue : elle vérifie chaque changement. `deploy` est le déploiement continu : elle construit l'image, l'envoie dans ECR et la met en service.

**2. Pourquoi ne pas avoir collé les identifiants AWS du Learner Lab dans les secrets GitHub ?**

Ils expirent à chaque session, donc il faudrait les remplacer tout le temps. Ce serait aussi un risque de fuite. Le runner est installé sur le serveur et utilise son rôle : aucune clé n'est stockée.

**3. La dernière étape interroge `/api/health`. Que se passerait-il sans elle si le conteneur ne démarrait pas ?**

Le pipeline pourrait être vert alors que le site est en panne, car `docker compose up -d` ne vérifie pas que l'application répond. Cette étape contrôle aussi que c'est la bonne version.

---

## Lab 6 — Modèle affiné

J'ai entraîné `cybersur` dans Google Colab avec le notebook du cours : 45 faits et 4 refus, soit 196 exemples d'entraînement et 49 questions de test.

Le modèle obtenu a été installé dans Ollama sur le serveur. Les captures suivantes le montrent en service.

**Avant**, avec `llama3.2:3b` :

![Réponses du modèle de base](captures/lab6-avant.png)

**Après**, avec `cybersur` :

![Réponses du modèle affiné](captures/lab6-apres.png)

Les réponses sont plus courtes et plus exactes. Par exemple, le modèle de base parlait de « préparé contacté par SMS », alors que `cybersur` donne une définition claire du smishing.

![Rappels des deux modèles](captures/lab6-rappels.png)

| Modèle | Rappel moyen | Réponses à 80 % ou plus | Durée par réponse |
| --- | --- | --- | --- |
| `llama3.2:3b` | 24,3 % | 0 sur 5 | 68 s |
| `cybersur` | **82,5 %** | 4 sur 5 | 19 s |

**Une erreur du modèle affiné :** à la question « C'est quoi le quishing ? » (capture du lab 7), il ajoute « Il annonce souvent un colis bloqué, une amende ou un compte suspendu ». Cette phrase vient de sa réponse sur le **smishing** : il a mélangé deux informations voisines.

### Questions

**1. Pourquoi évaluer sur des formulations différentes de celles de l'entraînement ?**

Pour vérifier que le modèle a compris, et pas seulement appris les questions par cœur. Les vrais utilisateurs posent les questions autrement.

**2. Le modèle affiné pèse 2 Go, comme le modèle de base, et répond à la même vitesse. Pourquoi ?**

LoRA ajoute de petites matrices pendant l'entraînement, puis elles sont fusionnées dans les poids existants. Le nombre de paramètres et la compression en 4 bits ne changent pas, donc il y a autant de calculs par token. Dans mes mesures, `cybersur` finit plus vite parce qu'il écrit des réponses plus courtes.

**3. Où sont rangés le modèle et le choix du modèle ? Que se passe-t-il si la pile CloudFormation est recréée ?**

Le modèle est dans le volume Docker, sur le disque du serveur. Le choix est dans `/opt/llm/.env`, sur le même disque. Rien de cela n'est dans l'image ECR ou dans GitHub. Si la pile est recréée, tout est perdu : le site revient à `llama3.2:3b`, et il faut réinstaller `cybersur`.

**4. Les informations changeront. Que faudra-t-il refaire ? Quelle approche éviterait de réentraîner ?**

Il faudrait corriger les données, réentraîner, recréer le fichier GGUF et le réinstaller. La recherche documentaire (RAG) l'évite : il suffit de modifier un fichier texte.

---

## Lab 7 — Recherche documentaire (RAG)

Le RAG cherche dans `app/connaissances.md` les passages proches de la question, puis les donne au modèle.

![RAG prêt dans l'en-tête](captures/lab7-rag-pret.png)

Une réponse avec ses sources :

![Réponse avec trois sources](captures/lab7-sources.png)

### Les quatre rappels

Sorties de `evaluer.py` sur 5 questions :

```
llama3.2:3b avec RAG       rappel moyen  70.9% · au moins 80 % : 4/5 · 102 s par réponse
llama3.2:3b sans RAG       rappel moyen  32.6% · au moins 80 % : 0/5 · 105 s par réponse
cybersur avec RAG          rappel moyen  96.2% · au moins 80 % : 5/5 · 34 s par réponse
cybersur sans RAG          rappel moyen  82.5% · au moins 80 % : 4/5 · 15 s par réponse
```

| Rappel moyen | Sans RAG | Avec RAG |
| --- | --- | --- |
| `llama3.2:3b` | 32,6 % | 70,9 % |
| `cybersur` | 82,5 % | **96,2 %** |

- Le RAG seul améliore beaucoup le modèle de base, sans entraînement.
- Le fine-tuning seul fait encore mieux.
- Les deux ensemble donnent le meilleur résultat.
- Le modèle de base obtient 32,6 % ici et 24,3 % au lab 6 : ses réponses changent d'une fois à l'autre, et le lab 6 l'interroge avec d'autres réglages.

**Limite :** le test porte sur 5 questions, et le rappel compte les mots attendus. Une bonne réponse reformulée peut avoir une note plus basse.

### Mise à jour sans réentraîner

J'ai ajouté une information sur le **quishing** à la fin de `connaissances.md` (commit `b4127ee`). Le pipeline a redéployé l'application. L'assistant répond maintenant avec la source [46] « Nouveautés », similarité 0,69 :

![Réponse sur le quishing avec la source 46](captures/lab7-quishing.png)

### Questions sur le code

**Quelle opération mathématique mesure la proximité entre la question et un passage ?**

Le produit scalaire de deux vecteurs normalisés, c'est-à-dire la similarité cosinus (fonction `similarite` dans `app/recherche.py`).

**À quel endroit les passages sont-ils ajoutés aux messages envoyés au modèle ?**

Dans la fonction `chat` de `app/main.py`. La fonction `consigne` les ajoute à la fin du prompt système.

**Que se passe-t-il si aucun passage ne dépasse le seuil ?**

Rien n'est ajouté. Le modèle répond avec ses propres connaissances, et la ligne « Sources » n'apparaît pas.

### Questions de synthèse

**1. Comparez le fine-tuning et le RAG : que faut-il refaire quand une information change ? Lequel permet de citer ses sources ?**

| | Fine-tuning | RAG |
| --- | --- | --- |
| Si une information change | Réentraîner et réinstaller | Modifier un fichier texte |
| Cite ses sources | Non | Oui |
| Point fort | Style et réponses courtes | Informations à jour et vérifiables |

**2. À quoi sert le seuil de 0,45 ? Et avec un seuil de 0 ? De 0,9 ?**

Il écarte les passages sans rapport avec la question. Avec 0, trois passages seraient presque toujours ajoutés, même hors sujet : réponses plus lentes et parfois fausses. Avec 0,9, presque aucun passage ne serait gardé. Mes meilleures sources ont une similarité de 0,69 : elles seraient toutes écartées.

**3. L'application ne cherche qu'à partir de la dernière question. Que se passe-t-il avec une question de suite ? Comment l'améliorer ?**

Si je demande « Comment faire opposition ? », puis « Et si elle est à mon père ? », la recherche ne sait pas que je parle d'une carte. Elle risque de trouver de mauvais passages. On peut joindre la question précédente à la recherche, ou demander au modèle de reformuler une question complète.

**4. Aucun passage n'en parle, et pourtant le modèle peut inventer. Pourquoi la consigne ne suffit-elle pas ?**

Le modèle produit le texte le plus probable, sans vérifier s'il sait. La consigne l'influence, mais ne l'oblige pas, surtout pour un petit modèle. Et si aucun passage n'est trouvé, cette consigne n'est même pas ajoutée. On réduit le risque avec des exemples de refus, un message fixe quand rien n'est trouvé, ou un modèle plus grand.

---

## Lab 8 — Mesurer, superviser, nettoyer

### Latence

![Premier appel, puis trois appels en même temps](captures/lab8-premier-appel.png)

![Trois appels en même temps, puis un appel seul](captures/lab8-durees.png)

| Mesure | Durée |
| --- | --- |
| Premier appel (modèles sans doute pas encore chargés) | 43,5 s |
| **Une requête seule** | **10,9 s** |
| Trois en même temps, 1re réponse | 11,1 s |
| Trois en même temps, 2e réponse | 21,6 s |
| Trois en même temps, 3e réponse | **32,2 s** |

**Comment voit-on que les trois requêtes ne sont pas traitées en même temps ?** Les durées sont en escalier : environ 1, 2 et 3 fois celle d'une requête seule. Chaque requête attend la fin de la précédente.

### Coût

- 1 000 réponses : 1 000 × 10,9 s = 3,03 heures, donc 3,03 × 0,083 $ = **environ 0,25 $**, si le serveur répond sans arrêt.
- Budget consommé sur la page du Learner Lab : **À COMPLÉTER** $ sur 50 $.
- Heures d'instance restantes = crédit restant ÷ 0,083 = **À COMPLÉTER** heures.

### Fin de session et redémarrage

Le serveur a été arrêté :

![Instance llm-lab arrêtée](captures/lab8-serveur-arrete.png)

Après chaque redémarrage, le site a répondu à une nouvelle adresse, sans réinstallation :

- `ec2-34-207-206-191` : captures des labs 4 et 5
- `ec2-18-234-194-182` : capture « avant » du lab 6
- `ec2-32-202-58-76` : capture « après » du lab 6 et captures du lab 7

### Nettoyage

Le premier serveur, `llm-manuel`, est déjà supprimé (capture du lab 4). Je garde `llm-lab` jusqu'à la correction, pour que le site puisse être vérifié. Je supprimerai ensuite tout avec ces commandes :

```bash
aws cloudformation delete-stack --stack-name cybersur
aws cloudformation wait stack-delete-complete --stack-name cybersur
aws ecr delete-repository --repository-name llm-app --force
```

### Questions

**1. Pourquoi la latence augmente-t-elle avec trois requêtes simultanées ? Citez deux façons d'y remédier hors Learner Lab.**

Le serveur n'a que 2 processeurs virtuels, et une seule réponse les occupe déjà. Les autres requêtes attendent. Solutions : un serveur avec une carte graphique, ou plusieurs serveurs derrière un répartiteur de charge.

**2. Qu'est-ce qui manque à ce service pour être mis en production ?**

Le HTTPS, un compte par utilisateur au lieu d'un code partagé, des journaux centralisés avec des alertes, plusieurs serveurs pour éviter une panne totale, et une carte graphique pour la vitesse.

---

## Difficultés rencontrées

| Problème | Cause | Solution |
| --- | --- | --- |
| `ollama: command not found` | Ollama est dans un conteneur | Utiliser `docker compose exec ollama ollama ...` |
| CloudFormation refuse `AccessCode` | Mon code avait moins de 6 caractères | Choisir un code plus long |
| `Parameters: [RepoUrl] must have values` | Il manquait un paramètre | Mettre les deux paramètres dans la même commande |
| Bouton « Se connecter » gris | Serveur arrêté | Relancer le lab, puis démarrer l'instance |
| Durées de 0,08 s au lab 8 | Adresse du site mal écrite | Récupérer l'adresse avec la commande AWS |

## Aide utilisée

Les fiches et le notebook Colab du cours, et un assistant IA (Claude) pour le code de départ, les explications et la mise en forme de ce rendu.
