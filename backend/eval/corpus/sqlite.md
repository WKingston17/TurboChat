# SQLite

SQLite est une base de données relationnelle embarquée : elle n'a pas de processus serveur et stocke toute la base dans un seul fichier. Le code est dans le domaine public.

## Journalisation

Par défaut SQLite utilise un journal de rollback : avant de modifier une page, il en copie l'original dans un fichier journal. En cas de crash, le journal permet de restaurer l'état précédent.

Le mode WAL (write-ahead log) inverse le principe : les modifications sont ajoutées à un fichier séparé, et les lecteurs continuent de lire l'ancienne version de la base pendant qu'un écrivain travaille. Un point de contrôle (checkpoint) reporte ensuite le contenu du WAL dans le fichier principal.

## Limites

Une seule transaction d'écriture peut être active à la fois. SQLite convient donc mal à une application qui reçoit de nombreuses écritures concurrentes venues de plusieurs machines. Pour un site à trafic modéré ou une application locale, il est souvent suffisant.

## Types

SQLite utilise un typage dynamique : le type est attaché à la valeur et non à la colonne. Une colonne déclarée INTEGER accepte en pratique du texte, sauf si la table est déclarée STRICT.
