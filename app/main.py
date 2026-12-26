"""API de CyberSûr : sert la page web, protège l'accès et relaie les questions au modèle (Ollama)."""
import asyncio
import hmac
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from recherche import BaseConnaissances

# ---------- Configuration : tout vient des variables d'environnement ----------
DOSSIER = Path(__file__).parent
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://ollama:11434")
MODEL = os.environ.get("MODEL", "llama3.2:3b")
ACCESS_CODE = os.environ.get("ACCESS_CODE", "")
VERSION = os.environ.get("APP_VERSION", "dev")
SYSTEM_PROMPT = os.environ.get("SYSTEM_PROMPT") or (
    "Tu es CyberSûr, un assistant de prévention des arnaques en ligne. "
    "Réponds en français, de façon concise et exacte. "
    "Si tu ne connais pas une information, dis-le et conseille de contacter la banque "
    "ou l'organisme officiel concerné.")

RAG = os.environ.get("RAG", "0").strip().lower() in ("1", "true", "oui")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "bge-m3")
RAG_K = int(os.environ.get("RAG_K", "3"))
RAG_SEUIL = float(os.environ.get("RAG_SEUIL", "0.45"))

# Limites contre les requêtes abusives
MAX_MESSAGES, MAX_CARACTERES = 20, 400000

logging.basicConfig(level=logging.INFO, format="%(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
base = BaseConnaissances(DOSSIER / "connaissances.md", OLLAMA_URL, EMBED_MODEL)


def journal(evenement, **details):
    logging.info(json.dumps({"evenement": evenement, **details}, ensure_ascii=False))


# ---------- Dialogue avec Ollama ----------
async def generer_texte(messages):
    """Renvoie la réponse du modèle, morceau par morceau."""
    demande = {"model": MODEL, "messages": messages, "stream": True}
    async with httpx.AsyncClient(timeout=None) as client:
        async with client.stream("POST", f"{OLLAMA_URL}/api/chat", json=demande) as reponse:
            reponse.raise_for_status()
            async for ligne in reponse.aiter_lines():
                if ligne:
                    yield json.loads(ligne).get("message", {}).get("content", "")


async def modeles_installes():
    """Noms des modèles présents. Ollama ajoute « :latest » aux noms sans étiquette : on garde les deux."""
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            liste = (await client.get(f"{OLLAMA_URL}/api/tags")).json().get("models", [])
    except (httpx.HTTPError, ValueError):
        return set()
    noms = {m["name"] for m in liste}
    return noms | {n.removesuffix(":latest") for n in noms}


# ---------- Contrôles ----------
def verifier_code(code):
    if ACCESS_CODE and not hmac.compare_digest(code.encode(), ACCESS_CODE.encode()):
        raise HTTPException(401, "code d'accès invalide")


def verifier_messages(messages):
    if not 1 <= len(messages) <= MAX_MESSAGES:
        raise HTTPException(422, f"il faut entre 1 et {MAX_MESSAGES} messages")
    for m in messages:
        # Le rôle « system » est refusé : seul le serveur fixe les consignes du modèle.
        if m.get("role") not in ("user", "assistant") or not isinstance(m.get("content"), str):
            raise HTTPException(422, "message invalide")
        if len(m["content"]) > MAX_CARACTERES:
            raise HTTPException(422, f"message trop long ({MAX_CARACTERES} caractères au plus)")
    if messages[-1]["role"] != "user":
        raise HTTPException(422, "le dernier message doit être une question")
    return [{"role": m["role"], "content": m["content"]} for m in messages]


def consigne(passages):
    """Texte ajouté au prompt système quand la recherche a trouvé des passages utiles."""
    extraits = "\n".join(f"[{p['numero']}] {p['theme']} : {p['texte']}" for p in passages)
    return ("\n\nExtraits de la base de connaissances CyberSûr :\n" + extraits +
            "\n\nAppuie ta réponse sur ces extraits. S'ils ne suffisent pas, dis que tu ne sais pas "
            "et conseille de contacter la banque ou l'organisme officiel concerné.")


async def chercher_ou_503(question, nombre):
    try:
        return await base.chercher(question, nombre)
    except (httpx.HTTPError, OSError) as e:
        raise HTTPException(503, f"recherche impossible ({type(e).__name__}) : "
                                 f"vérifiez que {EMBED_MODEL} est installé")


# ---------- Application ----------
async def preparer_index():
    try:
        await base.preparer()
    except Exception as e:                      # modèle d'embedding pas encore installé
        journal("index_reporte", raison=type(e).__name__)


@asynccontextmanager
async def demarrage(app):
    # En arrière-plan : le site répond tout de suite, sans attendre le calcul de l'index.
    app.state.tache = asyncio.create_task(preparer_index()) if RAG else None
    yield


app = FastAPI(title="CyberSûr", lifespan=demarrage)


class Conversation(BaseModel):
    messages: list[dict]
    rag: bool | None = None                     # False : répondre sans recherche, pour comparer


@app.get("/")
def accueil():
    return FileResponse(DOSSIER / "static" / "index.html")


@app.get("/api/health")
async def health():
    installes = await modeles_installes()
    etat = {"ok": True, "version": VERSION, "modele": MODEL, "modele_pret": MODEL in installes, "rag": RAG}
    if RAG:
        etat |= {"embedding": EMBED_MODEL, "embedding_pret": EMBED_MODEL in installes,
                 "passages": len(base.passages)}
    return etat


@app.get("/api/recherche")
async def recherche(q: str, k: int = 3, x_access_code: str = Header(default="")):
    verifier_code(x_access_code)
    passages = await chercher_ou_503(q[:MAX_CARACTERES], max(1, min(k, 20)))
    return {"question": q, "seuil": RAG_SEUIL, "passages": passages}


@app.post("/api/chat")
async def chat(conversation: Conversation, x_access_code: str = Header(default="")):
    verifier_code(x_access_code)
    messages = verifier_messages(conversation.messages)

    sources = []
    if RAG and conversation.rag is not False:
        trouves = await chercher_ou_503(messages[-1]["content"], RAG_K)
        sources = [p for p in trouves if p["score"] >= RAG_SEUIL]
    systeme = SYSTEM_PROMPT + (consigne(sources) if sources else "")
    messages.insert(0, {"role": "system", "content": systeme})

    async def flux():
        debut, taille = time.time(), 0
        try:
            async for morceau in generer_texte(messages):
                taille += len(morceau)
                yield morceau
        except httpx.HTTPError as e:
            yield f"\n[erreur du serveur de modèle : {type(e).__name__}]"
        # On note des mesures, jamais le texte des questions : il peut être confidentiel.
        journal("chat", version=VERSION, modele=MODEL, sources=[p["numero"] for p in sources],
                caracteres=taille, duree_s=round(time.time() - debut, 1))

    return StreamingResponse(flux(), media_type="text/plain; charset=utf-8",
                             headers={"X-Sources": json.dumps(sources), "X-Modele": MODEL})
