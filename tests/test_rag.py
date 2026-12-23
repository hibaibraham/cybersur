"""Tests de la recherche, avec de faux vecteurs qui comptent quelques mots-clés."""
import json
from pathlib import Path

import main
import pytest
from recherche import BaseConnaissances, decouper, normaliser

TEXTE = """# Titre

> note à ignorer

## Colis

Le faux colis est une arnaque.

## Codes

Un code SMS ne se donne jamais.
"""


@pytest.fixture
def rag(tmp_path, monkeypatch):
    fichier = tmp_path / "connaissances.md"
    fichier.write_text(TEXTE, encoding="utf-8")
    base = BaseConnaissances(fichier, "http://inutile", "faux")

    async def faux_vecteurs(textes):
        return [normaliser([t.lower().count("colis"), t.lower().count("sms"), 0.01]) for t in textes]

    monkeypatch.setattr(base, "vectoriser", faux_vecteurs)
    monkeypatch.setattr(main, "base", base)
    monkeypatch.setattr(main, "RAG", True)


def poser(client, code, texte, **options):
    return client.post("/api/chat", json={"messages": [{"role": "user", "content": texte}], **options}, headers=code)


def test_decoupage():
    assert [(p["numero"], p["theme"]) for p in decouper(TEXTE)] == [(1, "Colis"), (2, "Codes")]


def test_les_vraies_connaissances_sont_lisibles():
    fichier = Path(main.__file__).parent / "connaissances.md"
    passages = decouper(fichier.read_text(encoding="utf-8"))
    assert len(passages) >= 20 and all(p["theme"] for p in passages)


def test_le_bon_passage_arrive_au_modele(client, code, recus, rag):
    r = poser(client, code, "On me demande un code SMS")
    assert "ne se donne jamais" in recus[0]["content"]
    assert [s["theme"] for s in json.loads(r.headers["x-sources"])] == ["Codes"]


def test_rien_sous_le_seuil(client, code, recus, rag):
    r = poser(client, code, "Quel temps fait-il ?")
    assert r.headers["x-sources"] == "[]" and recus[0]["content"] == main.SYSTEM_PROMPT


def test_rag_desactivable(client, code, recus, rag):
    poser(client, code, "Un colis ?", rag=False)
    assert recus[0]["content"] == main.SYSTEM_PROMPT


def test_recherche_protegee(client, code, rag):
    assert client.get("/api/recherche", params={"q": "colis"}).status_code == 401
    r = client.get("/api/recherche", params={"q": "colis"}, headers=code)
    assert r.json()["passages"][0]["theme"] == "Colis"
