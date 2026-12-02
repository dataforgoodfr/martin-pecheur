"""L'application : un hello world, une écriture en base et dans le bucket, des métriques."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from pydantic import BaseModel

from app import stockage

REQUETES = Counter(
    "martin_pecheur_requetes_total", "Requêtes HTTP traitées.", ["chemin", "statut"]
)
ECRITURES = Counter(
    "martin_pecheur_ecritures_total", "Écritures réussies, par cible.", ["cible"]
)


@asynccontextmanager
async def demarrage(_app):
    stockage.preparer()
    yield


app = FastAPI(title="Martin-pêcheur", lifespan=demarrage)


@app.middleware("http")
async def compter_les_requetes(request: Request, call_next):
    response = await call_next(request)
    # Le modèle de la route (/visites), pas l'URL reçue : une série par route,
    # pas une par URL qu'un robot invente.
    route = request.scope.get("route")
    REQUETES.labels(route.path if route else "inconnu", str(response.status_code)).inc()
    return response


MESSAGE_PAR_DEFAUT = "Bonjour depuis Martin-pêcheur !"


@app.get("/")
def bonjour():
    # Une valeur en clair : la ConfigMap de l'app dans le cluster, le compose en local.
    return {"message": os.environ.get("MESSAGE_ACCUEIL") or MESSAGE_PAR_DEFAUT}


@app.get("/config")
def configuration():
    # Un secret : le Secret de l'app, synchronisé depuis Vaultwarden. Sa valeur
    # ne sort jamais, seulement sa présence et sa longueur.
    jeton = os.environ.get("JETON_DEMO", "")
    return {"jeton_present": bool(jeton), "jeton_longueur": len(jeton)}


@app.get("/health")
def sante():
    return {"ok": True}


class Visite(BaseModel):
    nom: str = "anonyme"


@app.post("/visites", status_code=201)
def ajouter_une_visite(visite: Visite):
    ecrite = stockage.ecrire_visite(visite.nom)
    ECRITURES.labels("postgres").inc()
    ECRITURES.labels("s3").inc()
    return ecrite


@app.get("/visites")
def lister_les_visites():
    return stockage.lire_visites()


@app.get("/metrics")
def metriques():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
