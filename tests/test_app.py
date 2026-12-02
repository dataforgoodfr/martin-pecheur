"""Sans base ni bucket : TestClient hors `with` ne lance pas le démarrage, et le stockage est remplacé."""

from fastapi.testclient import TestClient

from app import main, stockage

client = TestClient(main.app)


def test_bonjour_est_compte_dans_les_metriques():
    assert client.get("/").json() == {"message": "Bonjour depuis Martin-pêcheur !"}

    metriques = client.get("/metrics").text
    assert 'martin_pecheur_requetes_total{chemin="/",statut="200"} 1.0' in metriques


def test_une_visite_ecrit_en_base_et_dans_le_bucket(monkeypatch):
    monkeypatch.setattr(
        stockage, "ecrire_visite", lambda nom: {"id": 7, "nom": nom, "creee_le": "2026-12-02T00:00:00+00:00"}
    )

    reponse = client.post("/visites", json={"nom": "Ada"})

    assert reponse.status_code == 201
    assert reponse.json()["nom"] == "Ada"
    metriques = client.get("/metrics").text
    assert 'martin_pecheur_ecritures_total{cible="postgres"} 1.0' in metriques
    assert 'martin_pecheur_ecritures_total{cible="s3"} 1.0' in metriques


def test_le_message_d_accueil_vient_de_l_environnement(monkeypatch):
    monkeypatch.setenv("MESSAGE_ACCUEIL", "Salut")

    assert client.get("/").json() == {"message": "Salut"}


def test_config_dit_si_le_jeton_est_la_sans_le_montrer(monkeypatch):
    monkeypatch.setenv("JETON_DEMO", "s3cr3t-de-test")

    reponse = client.get("/config")

    assert reponse.json() == {"jeton_present": True, "jeton_longueur": 14}
    assert "s3cr3t" not in reponse.text
