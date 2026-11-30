# PostgreSQL et MVCC

PostgreSQL utilise le contrôle de concurrence multiversion (MVCC) : une mise à jour ne modifie pas la ligne en place, elle crée une nouvelle version de la ligne. Chaque transaction voit les versions visibles selon son instantané (snapshot), si bien que les lecteurs ne bloquent pas les écrivains.

## Conséquences

Les anciennes versions de lignes s'accumulent dans les tables. Le processus VACUUM les récupère une fois qu'aucune transaction ne peut plus les voir. L'autovacuum lance ce nettoyage automatiquement, mais une transaction très longue empêche de nettoyer les versions plus récentes que son instantané et fait gonfler la table.

## Niveaux d'isolation

Le niveau par défaut est READ COMMITTED : chaque instruction voit les données validées au moment où elle démarre. REPEATABLE READ fige l'instantané pour toute la transaction. SERIALIZABLE ajoute la détection des anomalies de sérialisation, et une transaction peut alors être annulée avec une erreur qu'il faut rejouer.
