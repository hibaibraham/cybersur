"""Recherche documentaire (RAG) de CyberSûr.

Le fichier connaissances.md est découpé en passages. Chaque passage devient un vecteur
(embedding) calculé par Ollama. Pour une question, on garde les passages les plus proches.
"""
import asyncio
import json
import logging
import math
import time

import httpx


def decouper(contenu):
    """Un paragraphe = un passage. « ## » donne le thème, une ligne « > » est une note ignorée."""
    passages, theme = [], ""
    for bloc in contenu.replace("\r\n", "\n").split("\n\n"):
        texte = []
        for ligne in bloc.strip().splitlines():
            if ligne.startswith("#"):
                theme = ligne.lstrip("#").strip()
            elif ligne.strip() and not ligne.startswith(">"):
                texte.append(ligne.strip())
        if texte:
            passages.append({"numero": len(passages) + 1, "theme": theme, "texte": " ".join(texte)})
    return passages


def normaliser(vecteur):
    """Ramène le vecteur à une longueur de 1 : le produit scalaire devient une similarité."""
    longueur = math.sqrt(sum(x * x for x in vecteur)) or 1.0
    return [x / longueur for x in vecteur]


def similarite(a, b):
    return sum(x * y for x, y in zip(a, b))


class BaseConnaissances:
    def __init__(self, fichier, url_ollama, modele):
        self.fichier, self.url, self.modele = fichier, url_ollama, modele
        self.passages, self.vecteurs = [], []
        self._verrou = asyncio.Lock()

    async def vectoriser(self, textes):
        async with httpx.AsyncClient(timeout=600) as client:
            r = await client.post(f"{self.url}/api/embed", json={"model": self.modele, "input": textes})
            r.raise_for_status()
            return [normaliser(v) for v in r.json()["embeddings"]]

    async def preparer(self):
        """Calcule les vecteurs une seule fois, même si plusieurs questions arrivent ensemble."""
        async with self._verrou:
            if self.vecteurs:
                return
            debut = time.time()
            with open(self.fichier, encoding="utf-8") as f:
                passages = decouper(f.read())
            vecteurs = await self.vectoriser([f"{p['theme']} : {p['texte']}" for p in passages])
            self.passages, self.vecteurs = passages, vecteurs
            logging.info(json.dumps({"evenement": "index", "passages": len(passages),
                                     "duree_s": round(time.time() - debut, 1)}))

    async def chercher(self, question, nombre):
        """Les passages les plus proches de la question, du meilleur au moins bon."""
        await self.preparer()
        cible = (await self.vectoriser([question]))[0]
        notes = [dict(p, score=round(similarite(cible, v), 3)) for p, v in zip(self.passages, self.vecteurs)]
        return sorted(notes, key=lambda p: p["score"], reverse=True)[:nombre]
