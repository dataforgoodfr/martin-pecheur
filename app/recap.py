"""Le job du CronJob : compte les visites et dépose un récapitulatif dans le bucket.

Il tourne puis s'arrête, trop vite pour être scrapé : il laisse une ligne de
log (`kubectl logs job/...`), et son succès se voit dans Grafana par la métrique
`kube_cronjob_status_last_successful_time` de Kubernetes.
"""

import json
from datetime import datetime, timezone

from app import stockage


def main():
    with stockage.base() as connexion:
        (total,) = connexion.execute("SELECT count(*) FROM visites").fetchone()
    maintenant = datetime.now(timezone.utc)
    cle = f"recaps/{maintenant:%Y-%m-%dT%H%M%SZ}.json"
    stockage.s3().put_object(
        Bucket=stockage.bucket(),
        Key=cle,
        Body=json.dumps({"visites": total, "le": maintenant.isoformat()}).encode(),
        ContentType="application/json",
    )
    print(json.dumps({"evenement": "recap_ecrit", "visites": total, "objet": cle}), flush=True)


if __name__ == "__main__":
    main()
