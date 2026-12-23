"""Prépare l'application pour les tests : ils tournent sans Ollama et sans AWS."""
import os
import sys
from pathlib import Path

import pytest

os.environ["ACCESS_CODE"] = "code-test"
sys.path.insert(0, str(Path(__file__).parent.parent / "app"))
import main
from fastapi.testclient import TestClient


@pytest.fixture
def recus(monkeypatch):
    """Remplace le modèle par un faux, et garde les messages qu'il reçoit."""
    messages_recus = []

    async def faux_modele(messages):
        messages_recus[:] = messages
        for morceau in ("Restez ", "prudent."):
            yield morceau

    async def faux_installes():
        return {main.MODEL, main.EMBED_MODEL}

    monkeypatch.setattr(main, "generer_texte", faux_modele)
    monkeypatch.setattr(main, "modeles_installes", faux_installes)
    return messages_recus


@pytest.fixture
def client(recus):
    return TestClient(main.app)


@pytest.fixture
def code():
    return {"x-access-code": "code-test"}
