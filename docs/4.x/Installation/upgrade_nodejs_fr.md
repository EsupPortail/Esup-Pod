---
layout: default
version: 4.x
lang: fr
---

# Mise à jour de NodeJS

Cette procédure concerne **Debian/Ubuntu**, avec NodeJS installé via **APT/NodeSource**. Elle remplace le paquet système et le binaire `/usr/bin/node` par la dernière version disponible de la branche **24.x (LTS)**.

Les commandes d’administration nécessitent un compte disposant de `sudo`. Réaliser les vérifications avec les comptes de déploiement et d’exécution d’Esup-Pod, sur chaque serveur concerné.

## Identifier l’installation actuelle

```sh
dpkg-query -W nodejs
/usr/bin/node --version
type -a node npm corepack yarn
```

La commande `type -a` permet de repérer les installations parallèles qui pourraient être utilisées à la place du NodeJS système.

## Mettre à jour le paquet système

Configurer le dépôt 24.x avec le [script officiel NodeSource](https://github.com/nodesource/distributions/blob/master/scripts/deb/setup_24.x). Poursuivre uniquement si chaque commande réussit.

```sh
sudo apt-get update
sudo apt-get install ca-certificates curl gnupg

node_setup_dir=$(mktemp -d)
curl -fsSL https://deb.nodesource.com/setup_24.x -o "$node_setup_dir/setup_24.x" && sudo bash "$node_setup_dir/setup_24.x"

apt-cache policy nodejs
sudo apt-get --simulate --no-remove install nodejs
```

Vérifier que la version candidate appartient à la branche **24.x**, provient du dépôt NodeSource et que la simulation réussit, puis installer le paquet :

```sh
sudo apt-get --no-remove install nodejs
/usr/bin/node --version
dpkg-query -W nodejs
rm -- "$node_setup_dir/setup_24.x"
rmdir -- "$node_setup_dir"
```

> L’option `--no-remove` bloque l’opération si elle nécessite la suppression d’autres paquets. Dans ce cas, examiner les dépendances concernées avant de poursuivre.
{: .alert .alert-warning}

## Vérifier les installations utilisateur

Si une ancienne installation est prioritaire dans le `PATH` (`~/.local/share/nodejs`, `nvm`, `/usr/local`, etc.), adapter la configuration du compte pour utiliser `/usr/bin/node`.

Après validation du NodeJS système, désinstaller les anciennes versions avec leur gestionnaire d’origine et retirer les liens de commande devenus inutiles. Cette étape est optionnelle si aucune installation parallèle n’a été identifiée.

## Activer Yarn et vérifier les commandes

Cette procédure utilise **Yarn Classic 1.22.22**.

> Le passage à [Yarn moderne](https://yarnpkg.com/migration/guide) nécessite une migration et une validation du projet, notamment de l’installation des dépendances et de la génération des fichiers statiques.
{: .alert .alert-info}

Activer Yarn avec [Corepack](https://github.com/nodejs/corepack#utility-commands), fourni avec NodeJS 24 :

```sh
sudo /usr/bin/corepack enable --install-directory /usr/bin yarn
```

### Corriger les liens Yarn cassés après la mise à jour

Après la mise à jour de NodeJS, les liens symboliques `/usr/bin/yarn` ou `/usr/bin/yarnpkg` peuvent encore pointer vers des fichiers de l’ancienne installation de Corepack, par exemple sous `/usr/share/nodejs/corepack/dist/`.
Si la cible a disparu, `corepack enable` peut échouer avec une erreur telle que `ENOENT: no such file or directory, realpath '/usr/bin/yarnpkg'`.

Supprimer uniquement les liens symboliques dont la cible est introuvable, puis relancer l’activation de Yarn pour que Corepack les recrée.

```bash
for lien in /usr/bin/yarn /usr/bin/yarnpkg; do
    if [ -L "$lien" ] && [ ! -e "$lien" ]; then
        sudo unlink -- "$lien"
    fi
done

sudo /usr/bin/corepack enable --install-directory /usr/bin yarn
```

Une fois l’activation réussie, reprendre la procédure à l’étape de sélection de Yarn Classic 1.22.22 et de vérification des commandes, avec chaque compte concerné.

### Sélectionner Yarn et vérifier les commandes

Avec chaque compte concerné, sélectionner **Yarn Classic 1.22.22** et vérifier les commandes :

```sh
hash -r
corepack install --global yarn@1.22.22
command -v node npm corepack yarn
node --version
npm --version
yarn --version
```

Résultats attendus :

* `node` utilise `/usr/bin/node` et affiche une version `v24.x`.
* `npm`, `corepack` et `yarn` utilisent les commandes système sous `/usr/bin`.
* Yarn affiche `1.22.22`. Si le projet définit une version dans le champ `packageManager` de son `package.json`, Corepack utilise cette version en priorité.

## Valider Esup-Pod

Depuis la racine du dépôt Esup-Pod, avec le compte du projet, lancer les tests JavaScript si votre version contient des fichiers `pod/**/*.test.cjs` :

```sh
node --test $(git ls-files 'pod/**/*.test.cjs')
```

Si des services NodeJS étaient déjà démarrés, les redémarrer pour qu’ils utilisent le nouveau binaire. Adapter au préalable leur configuration si elle contient le chemin d’une ancienne installation, puis exécuter `sudo systemctl daemon-reload` si une unité systemd a été modifiée.

Les conteneurs disposent de leur propre installation de NodeJS : reconstruire les images et recréer les conteneurs concernés.
