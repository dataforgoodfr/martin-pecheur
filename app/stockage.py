"""Postgres et le bucket S3 : tout ce que l'application lit ou écrit passe ici.

La configuration vient de l'environnement, que deploy/ remplit depuis deux
Secrets du namespace : `base-app` (posé par CloudNativePG pour la base `base`)
et `s3` (posé par la plateforme pour les buckets du projet).
"""

import json
import os

import boto3
import psycopg
from botocore.exceptions import ClientError


def base():
    return psycopg.connect(os.environ["DATABASE_URL"])


def s3():
    return boto3.client(
        "s3",
        endpoint_url=os.environ["ENDPOINT"],
        region_name=os.environ["REGION"],
        aws_access_key_id=os.environ["ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["ACCESS_SECRET_KEY"],
    )


def bucket():
    return os.environ["BUCKET"]


def preparer():
    """Crée la table et le bucket s'ils manquent : un premier déploiement n'a rien à faire à la main."""
    with base() as connexion:
        connexion.execute(
            "CREATE TABLE IF NOT EXISTS visites ("
            " id serial PRIMARY KEY,"
            " nom text NOT NULL,"
            " creee_le timestamptz NOT NULL DEFAULT now())"
        )
    client = s3()
    try:
        client.head_bucket(Bucket=bucket())
    except ClientError:
        client.create_bucket(Bucket=bucket())


def ecrire_visite(nom):
    with base() as connexion:
        id_, creee_le = connexion.execute(
            "INSERT INTO visites (nom) VALUES (%s) RETURNING id, creee_le", (nom,)
        ).fetchone()
    visite = {"id": id_, "nom": nom, "creee_le": creee_le.isoformat()}
    s3().put_object(
        Bucket=bucket(),
        Key=f"visites/{id_}.json",
        Body=json.dumps(visite).encode(),
        ContentType="application/json",
    )
    return visite


def lire_visites():
    with base() as connexion:
        lignes = connexion.execute(
            "SELECT id, nom, creee_le FROM visites ORDER BY id DESC LIMIT 10"
        ).fetchall()
    objets = s3().list_objects_v2(Bucket=bucket(), MaxKeys=1000).get("Contents", [])
    return {
        "en_base": [{"id": i, "nom": n, "creee_le": c.isoformat()} for i, n, c in lignes],
        "dans_le_bucket": sorted(o["Key"] for o in objets),
    }
