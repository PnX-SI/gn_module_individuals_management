# Installation du module gn_module_individuals_management

## Prérequis
GeoNature >= 2.18
UsersHub

## Installation

1. Récupérer les sources sur Github

```
git clone https://github.com/PnX-SI/gn_module_individuals_management.git
```

2. Installation du module :

```
source ~/geonature/backend/venv/bin/activate
geonature install-gn-module ~/gn_module_individuals_management INDIVIDUALS_MANAGEMENT
```

3. Copie du fichier de configuration

Copier le fichier d'exemple sous `~/geonature/config/`, en le nommant `individuals_management_config.toml` (GeoNature cherche un fichier `<code_du_module>_config.toml`) :

```
cp ~/gn_module_individuals_management/individuals_management_config.toml.example ~/geonature/config/individuals_management_config.toml
```

Les options disponibles sont décrites dans la section [Configuration](#configuration) ci-dessous.

4. Permissions

Soit, donner tous les droits au groupe admin (Grp_admin) :

```
geonature permissions supergrant --nom Grp_admin --yes
```

Soit, via l'interface d'administration attribuer des droits d'accès à ce module souhaités pour le groupe administrateur et autres utilisateurs.

## Configuration

Toutes les options se règlent dans `~/geonature/config/individuals_management_config.toml` et sont facultatives : sans valeur, le module utilise les valeurs par défaut. Les options sont regroupées par section :

| Section | Rôle |
|---|---|
| `[GLOBAL]` | Options communes : liste de taxons utilisée par le module (`ID_TAXON_LIST`), couleurs des couches de la carte |
| `[INDIVIDUALS]` | Liste des individus et fiche individu |
| `[EQUIPMENTS]` | Liste des équipements de suivi |
| `[DEPLOYMENTS]` | Colonnes des déploiements affichées sur la fiche individu |
| `[OBSERVATIONS]` | Liste des observations |

Chaque liste (`INDIVIDUALS`, `EQUIPMENTS`, `OBSERVATIONS`) accepte notamment `DEFAULT_PAGE_SIZE` (nombre de lignes par page) et `LIST_COLUMNS` (colonnes affichées).

Le fichier `individuals_management_config.toml.example` décrit toutes les options et leurs valeurs par défaut. Après toute modification, redémarrer le backend de GeoNature.

### Exports

Les listes des individus, des équipements et des observations peuvent être exportées. L'export reprend les filtres et le tri appliqués à la liste, sans la pagination. Trois options, dans les sections `[INDIVIDUALS]`, `[EQUIPMENTS]` et `[OBSERVATIONS]` :

| Option | Rôle | Valeur par défaut |
|---|---|---|
| `EXPORT_FORMAT` | Formats proposés dans le panneau d'export. Une liste vide (`[]`) masque le bouton d'export de la liste. | `["csv", "geojson", "gpkg"]` pour les individus et les observations, `["csv"]` pour les équipements (seul format disponible) |
| `EXPORT_COLUMNS` | Colonnes exportées, dans l'ordre souhaité | voir le fichier `.toml.example` |
| `NB_MAX_EXPORT` | Nombre maximal de lignes exportées | `50000` |

Exemple, pour ne proposer que le CSV sur la liste des individus et désactiver l'export des observations :

```toml
[INDIVIDUALS]
    EXPORT_FORMAT = ["csv"]

[OBSERVATIONS]
    EXPORT_FORMAT = []
```

Droits nécessaires : l'export des individus et des équipements demande le droit de lecture (R) sur le module `INDIVIDUALS_MANAGEMENT`, avec la même portée que la liste. L'export des observations demande le droit de lecture (R) sur le module `SYNTHESE`.

## Configuration des champs additionnels

### Pour le module **Gestion des individus**

Rien à faire : l'installation du module active automatiquement les champs additionnels pour le module `INDIVIDUALS_MANAGEMENT` (colonne `support_additional_fields` de `gn_commons.t_modules`) et pour l'objet `INDIVIDUALS` (colonne `support_additional_fields` de `gn_permissions.t_objects`).

### Pour occtax

> [!NOTE]
> Exemple de cas d'utilisation : Si vous souhaitez pouvoir renseigner vos informations de captures
dans occtax, vous devrez configurer des champs additionnels relatif à un jeu de donnée spécifique (ex: JDD capture tétras lyre)
> - au niveau du relevé, pour renseigner par exemple le type de capture
> - au niveau du dénombrement, pour renseigner par exemple les informations de biométrie, d'anesthésie

Pour activer les champs additionels pour le module `OCCTAX`, se connecter à la base de données, passer à `true` la colonne `support_additional_fields` de la table `gn_commons.t_modules` :

```sql
UPDATE gn_commons.t_modules 
SET support_additional_fields = true
WHERE module_code = 'OCCTAX';
```

Pour activer les champs additionels pour les objets `OCCTAX_DENOMBREMENT / OCCTAX_RELEVE /OCCTAX_OCCURRENCE`, passer à `true` la colonne `support_additional_fields` de la table `gn_permissions.t_objects` :

```sql
UPDATE gn_permissions.t_objects 
SET support_additional_fields = true
WHERE code_object IN ('OCCTAX_DENOMBREMENT','OCCTAX_RELEVE','OCCTAX_OCCURRENCE');
```

## Données de test

Les données de démonstration (individus, équipements, relevés Occtax de test)
vivent dans une branche Alembic dédiée, `individuals-management-samples`, séparée de la
branche principale `individuals-management`. Elle n'est donc jamais appliquée par
`geonature db autoupgrade`. Pour l'installer :

```bash
GEONATURE_CONFIG_FILE=... geonature db upgrade individuals-management-samples@head
```