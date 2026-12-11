---
layout: default
version: 4.x
lang: fr
---

# Installation de Pod v4.x

## Compatibilités et prérequis

* [Compatibilités et prérequis](compatibility-and-requirements_fr)

## Installation

### Choix du type d’installation

* [Installation standard](install_standalone_fr)
* [Installation via Docker](install_docker_fr)
* [Installation via Ansible (par l’ENSAM)](https://gitlab.ensam.eu/apps/esup-pod)

### Configuration

* [Configuration de la plateforme](configuration/configuration_fr)
* [Configuration des groupes d’accès](configuration/access-group_fr)
* [Intégration oEmbed dans Moodle](configuration/oembed_fr)
* [Utilisation de l’API Rest](configuration/rest-api_fr)
* [Utilisation du mode Maintenance](configuration/maintenance-mode_fr)

### Installation et paramétrage avancé

* [Configuration et usage de REDIS](redis_fr)
* [Personnalisation visuelle](visual-customisation_fr)
* [Mise en production](production-mode_fr)
* [Optimisation Web](web-optimisation_fr)

### Gestion de l’encodage, de la transcription et de l’xAPI

#### Mode local

* [Encodage local](local-encoding_fr)
* [Installation de l’autotranscription](optional/auto-transcription-install_fr)

#### Mode déporté sur une machine distante

* [Déporter l’encodage sur un ou plusieurs serveurs](remote-encoding_fr)
* [Installation de l’autotranscription](optional/auto-transcription-install_fr)
* [Mise en place de l’xAPI sur le serveur d’encodage](optional/remote-xapi_fr)

#### Mode déporté sur une machine ou un docker en microservice

* [Mise en place des microservices d’encodage, de transcodage et de xAPI](optional/microservices_fr)

#### Mode déporté via Esup-Runner ![Nouveauté v4.2](https://img.shields.io/badge/Nouveaut%C3%A9-v4.2-f39c12?style=flat-square)

* [Déporter les services d'encodage et de transcription via Esup-Runner](optional/esup-runner_fr)

### Fonctionnalités optionnelles

#### BigBlueButton

* [Couplage avec BigBlueButton](optional/meeting-install_fr)
* [Migration d’infrastructure BigBlueButton](optional/bbb-infrastructure-migration-install_fr)
* [Mise en place du mode webinaire pour les sessions BigBlueButton](optional/set-up-webinar-mode-bbb-install_fr)
* [Importer une vidéo externe / un enregistrement BigBlueButton au format vidéo](optional/import-external-video-bbb-recording-install_fr)

#### OpenCast Studio

* [Installation d’OpenCast Studio](optional/opencast-studio-install_fr)
* [Mise en place de la publication de vidéos depuis des enregistreurs](optional/video-publication-from-recorders_fr)

#### Autres

* [Mode PWA et notifications](optional/mode_pwa_notification_fr)
* [Mise en place d’un direct Live](optional/set-up-live_fr)
* [Mise en place de l’enrichissement par l’IA Aristote](optional/aristote_fr)
* [Mise en place de l’authentification avec Shibboleth](optional/shibboleth_fr)
* [Mise en place de l’authentification avec Keycloak et OpenID](optional/keycloak_fr)
* [Mise en place de l’obsolescence des vidéos](optional/obsolescence_fr)
* [Mise en place de plusieurs tenants](optional/tenant_fr)
* [Mise en place des blocs d’affichage sur une page statique](optional/display-blocks_fr)
* [Mise en place du protocole ActivityPub](optional/activity-pub_fr)

## Mise à jour

* [Mise à jour standard](upgrade_standalone_fr)
* [Mise à jour via Docker](upgrade_docker_fr)
* [Mise à jour de NodeJS](upgrade_nodejs_fr)

## Migration

* [Migration des données entre la version 3 et la version 4](migrate_from_v3_to_v4_fr)

## Conseils et astuces, problèmes courants, FAQ

* [Conseils et astuces](tricks_fr)

## Documentations d’installation par les établissements

* [Université de Montpellier](install-by-etabs/university-montpellier_fr)
* [Université Grenoble Alpes](install-by-etabs/university-uga_fr)
