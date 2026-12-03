# Martin-pêcheur

Le projet démo du cluster `projects` de Data For Good. Il tourne dans le
namespace `projet-martin-pecheur` et montre, en peu de fichiers, ce qu'un projet
y trouve : une base Postgres sauvegardée, un bucket S3, une tâche planifiée, des
métriques et un dashboard Grafana. Copiez-le pour démarrer le vôtre.

Avant tout, il faut l'accès au namespace de votre projet : suivez le guide
« Accéder au cluster `projects` » (installer `d4gctl` et `kubectl`), jusqu'à ce
que `kubectl auth can-i create deployments` réponde `yes`.

## Ce que fait l'application

Une petite API FastAPI :

| Route | Ce qu'elle fait |
|---|---|
| `GET /` | répond le message d'accueil, lu dans `MESSAGE_ACCUEIL` (sa valeur par défaut sinon) |
| `GET /config` | dit si le secret `JETON_DEMO` est présent, et sa longueur, jamais sa valeur |
| `POST /visites` | écrit une ligne dans la table `visites` et un objet `visites/<id>.json` dans le bucket |
| `GET /visites` | liste les dix dernières visites en base et les objets du bucket |
| `GET /metrics` | les métriques Prometheus : requêtes par route et statut, écritures par cible |
| `GET /health` | répond `{"ok": true}`, pour les sondes de Kubernetes |

Au démarrage, l'application crée la table et le bucket s'ils manquent.

Toutes les 15 minutes, le CronJob lance `python -m app.recap` avec la même
image : il compte les visites, dépose `recaps/<date>.json` dans le bucket et
écrit une ligne de log.

## Ce que montre chaque fichier

| Fichier | Ce qu'il montre |
|---|---|
| `app/main.py` | l'API et ses deux compteurs Prometheus |
| `app/stockage.py` | la connexion à Postgres et au bucket, depuis les variables d'environnement |
| `app/recap.py` | le script du CronJob |
| `tests/test_app.py` | deux tests sans base ni bucket, lancés par la CI |
| `Dockerfile` | l'image, qui tourne sous un utilisateur sans droits |
| `.github/workflows/ci.yml` | les tests sur chaque push ; sur `main`, l'image part sur `ghcr.io/dataforgoodfr/martin-pecheur`, taguée du SHA du commit et de `latest` |
| `compose.yaml` | l'app en local, et ce que lit `d4gctl app init` pour écrire le déploiement |

Le déploiement ne vit pas ici : `d4gctl app init` l'écrit dans le dépôt
`d4g-projects-gitops`, sous `apps-projets/projet-martin-pecheur/martin-pecheur/`,
par une pull request.

## Ce que la plateforme fournit déjà

Le namespace arrive avec deux Secrets, posés par la plateforme. Vous ne les
créez pas et vous n'en écrivez jamais la valeur dans le dépôt.

- `s3` porte la clé S3 du projet : `ACCESS_KEY_ID`, `ACCESS_SECRET_KEY`,
  `REGION`, `ENDPOINT`. Elle crée et lit autant de buckets que le projet en
  veut, et seulement les siens. Chaque bucket est versionné dans les
  10 minutes qui suivent sa création, et garde 30 jours d'historique.
- `sauvegardes-cnpg` sert aux sauvegardes de la base. L'application n'y touche
  pas.

CloudNativePG crée le troisième Secret, `base-app`, avec la base : sa clé `uri`
est l'adresse de connexion que lisent l'API et le job.

La base est sauvegardée d'office. La plateforme branche chaque `Cluster`
CloudNativePG du namespace sur l'archivage continu de ses WAL et lui ajoute une
sauvegarde complète chaque nuit (la `ScheduledBackup` `base-quotidienne`). On
peut restaurer la base à la seconde près sur 30 jours. Un `Cluster` sans ce
branchement est refusé.

Les métriques que vous exposez arrivent dans le Grafana de votre projet
(https://grafana.projets.dataforgood.fr, organisation `projet-<slug>`), qui ne
voit que votre namespace. Toutes les 5 minutes, la plateforme y importe chaque
ConfigMap du namespace labellisée `grafana_dashboard: "1"`.

## Adapter ce projet au vôtre

Remplacez `martin-pecheur` par le nom de votre app :

1. `compose.yaml` : l'image se construit depuis votre dépôt ; gardez en clair
   ce qui n'est pas secret, et passez les secrets en `${NOM}`.
2. `BUCKET` : un nom de bucket est unique chez Scaleway, tous clients
   confondus. Préfixez-le, par exemple `d4g-<slug>-donnees`.
3. Les noms des métriques dans `app/main.py` (`martin_pecheur_…`).

Gardez ces règles, que la plateforme vérifie à chaque `apply` :

- le scrape garde `follow_redirects: false`, et n'a ni `relabelConfigs`, ni
  proxy, ni `oauth2` ;
- l'Ingress n'a pas d'annotation cert-manager : le certificat
  `*.projets.dataforgood.fr` sert déjà tous les projets ;
- le `Cluster` garde le plugin `barman-cloud.cloudnative-pg.io` vers
  `sauvegardes`.

Le quota du namespace plafonne le projet à 4 CPU et 8 Gi de mémoire en
`limits`, 5 volumes et 20 Gi de stockage. Les `resources` de chaque conteneur
comptent dedans, le sidecar de sauvegarde de la base aussi (500m CPU,
512 Mi).

## Construire l'image

Chaque push sur `main` passe les tests puis pousse l'image sur ghcr. Poussé
depuis un dépôt public, le package naît public, et le cluster tire l'image sans
identifiant. Depuis un dépôt privé, il naît privé : un admin de l'organisation
GitHub le rend public dans les réglages du package (Package settings, Change
visibility), sans quoi le cluster ne peut pas tirer l'image.

En local :

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

## Déployer

Il faut d'abord l'environnement de dev du projet (un admin le coche dans le
Community Manager) et `d4gctl`. Depuis la racine du dépôt :

```bash
d4gctl app init --no-push --out /tmp/apercu   # pour relire ce qui sera écrit
d4gctl app init                               # ouvre la pull request
```

La pull request ajoute l'app dans `d4g-projects-gitops`. Une fois mergée par un
admin, Argo CD la déploie en quelques minutes. La base existante `base` est
reprise telle quelle, sans être recréée.

Ensuite, chaque push sur `main` publie une image taguée du SHA du commit, et
Argo CD Image Updater la déploie seul, dans les minutes qui suivent. Plus
besoin de `kubectl rollout restart`.

## Configurer

- Une valeur en clair (`MESSAGE_ACCUEIL`) va dans la ConfigMap de l'app, par une
  pull request sur `configmap.yaml` dans `d4g-projects-gitops`.
- Un secret (`JETON_DEMO`) va dans Vaultwarden
  (https://vaultwarden.services.dataforgood.fr) : une note sécurisée nommée
  `martin-pecheur` dans la collection « Projet Martin-pêcheur Dev », une ligne
  `JETON_DEMO=…`. Toutes les 15 minutes, la synchro la copie dans le Secret
  `martin-pecheur` du namespace. Pour vérifier sans afficher la valeur :
  `kubectl get secret martin-pecheur -o jsonpath='{.data}' | jq 'keys'`.

L'app lit ses variables au démarrage. Après un changement, redémarrez avec
`kubectl delete pod -l app.kubernetes.io/name=martin-pecheur` ; une commande
`d4gctl app restart` est prévue.

## Vérifier

```bash
kubectl port-forward service/martin-pecheur 8000:80
curl localhost:8000/
curl localhost:8000/config
curl -X POST localhost:8000/visites -H 'content-type: application/json' -d '{"nom": "Ada"}'
curl localhost:8000/visites
```

Ensuite :

- la base : `kubectl exec -it base-1 -- psql app -c 'select * from visites'` ;
- le job : `kubectl get jobs`, puis `kubectl logs job/<nom du job>` ;
- la sauvegarde : `kubectl get backups`, et `kubectl get cluster base -o
  jsonpath='{.status.conditions}'`, où `ContinuousArchiving` doit être `True` ;
- les métriques : le dashboard « Martin-pêcheur » dans votre organisation
  Grafana.
