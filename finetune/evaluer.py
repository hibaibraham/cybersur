"""Mesure la qualité des réponses sur test.jsonl, des questions jamais vues à l'entraînement.

  python evaluer.py llama3.2:3b cybersur --url http://ollama:11434 --n 5    compare des modèles
  python evaluer.py --api http://app:8000 --code CODE --n 5                 compare avec et sans RAG

Rappel = part des mots importants de la réponse attendue présents dans la réponse obtenue.
"""
import argparse
import json
import re
import time
import unicodedata
from urllib.request import Request, urlopen


def mots_importants(texte):
    """Mots de 4 lettres ou plus et nombres, sans accents ni majuscules."""
    sans_accent = unicodedata.normalize("NFKD", texte.lower()).encode("ascii", "ignore").decode()
    return {m for m in re.findall(r"[a-z0-9]+", sans_accent) if len(m) >= 4 or m.isdigit()}


def rappel(attendue, obtenue):
    cles = mots_importants(attendue)
    return len(cles & mots_importants(obtenue)) / max(len(cles), 1)


def envoyer(url, donnees, code=""):
    entetes = {"content-type": "application/json", "x-access-code": code}
    with urlopen(Request(url, json.dumps(donnees).encode(), entetes), timeout=900) as r:
        return r.read().decode()


def par_modele(url, modele):
    def demander(messages):
        r = envoyer(f"{url}/api/chat", {"model": modele, "messages": messages, "stream": False,
                                        "options": {"temperature": 0, "num_predict": 200}})
        return json.loads(r)["message"]["content"]
    return demander


def par_application(url, code, rag):
    def demander(messages):
        questions = [m for m in messages if m["role"] == "user"]
        return envoyer(f"{url}/api/chat", {"messages": questions, "rag": rag}, code)
    return demander


def main():
    p = argparse.ArgumentParser()
    p.add_argument("modeles", nargs="*")
    p.add_argument("--url", default="http://localhost:11434")
    p.add_argument("--api")
    p.add_argument("--code", default="")
    p.add_argument("--n", type=int, default=0, help="nombre de questions (0 = toutes)")
    p.add_argument("--sortie", default="evaluation.json")
    a = p.parse_args()

    if a.api:
        with urlopen(f"{a.api}/api/health", timeout=10) as r:
            sante = json.load(r)
        if not sante["rag"]:
            p.error("le RAG est désactivé : ajoutez RAG=1 dans .env et redémarrez l'application")
        candidats = {f"{sante['modele']} avec RAG": par_application(a.api, a.code, True),
                     f"{sante['modele']} sans RAG": par_application(a.api, a.code, False)}
    elif a.modeles:
        candidats = {m: par_modele(a.url, m) for m in a.modeles}
    else:
        p.error("indiquez un modèle, ou --api")

    with open("test.jsonl", encoding="utf-8") as f:
        exemples = [json.loads(ligne)["messages"] for ligne in f if ligne.strip()]
    if a.n:
        exemples = exemples[:a.n]

    details = []
    for nom, demander in candidats.items():
        debut, notes = time.time(), []
        for *contexte, attendu in exemples:
            reponse = demander(contexte).strip()
            notes.append(rappel(attendu["content"], reponse))
            details.append({"candidat": nom, "question": contexte[-1]["content"], "attendu": attendu["content"],
                            "reponse": reponse, "rappel": round(notes[-1], 2)})
        duree = time.time() - debut
        print(f"{nom:26} rappel moyen {sum(notes) / len(notes):6.1%} · au moins 80 % : "
              f"{sum(n >= .8 for n in notes)}/{len(notes)} · {duree / len(notes):.0f} s par réponse", flush=True)

    with open(a.sortie, "w", encoding="utf-8") as f:
        json.dump(details, f, ensure_ascii=False, indent=2)
    print("Détail dans", a.sortie)


if __name__ == "__main__":
    main()
