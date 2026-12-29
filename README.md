# ALUMO · SmartHouse

**Assistant vocal domotique sur Raspberry Pi 5**
Anas Bouzbouz et Amine Ait Saleh · Master Intelligence Artificielle · FSSM Marrakech
Module Introduction aux systèmes embarqués

Un iPhone transmet le son de son microphone au Raspberry Pi sur le réseau local.
La carte détecte le mot « ALUMO », reconnaît dix commandes en français,
pilote les GPIO et répond sur le haut-parleur. Une interface web permet aussi
de commander la maquette, de consulter les mesures et de comparer les performances.

[Installation](#installation) · [Démarrage](#démarrage) · [Commandes](#commandes) · [Tests](#tests) · [Performances](#performances)

## Démarrage

Sur une carte **déjà configurée**, depuis le compte qui utilise la sortie audio PipeWire :

```bash
cd ~/SmartHouse
source .venv/bin/activate
python -m web.server
```

Pour activer le filtre personnalisé, définir `ALUMO_PROFILE_DIR` **avant** de lancer le serveur.
Exemple pour un profil compatible déjà copié sur la carte :

```bash
export ALUMO_PROFILE_DIR="$HOME/alumo_profils/amine"
```

Sans profil, utiliser `unset ALUMO_PROFILE_DIR`. Un répertoire configuré mais vide
ou incompatible peut empêcher le chargement. Vérifier la ligne de démarrage
« DS-CNN seul » ou « DS-CNN + Ridge ».

1. Connecter l’iPhone au même réseau que la carte. Relever l’adresse avec `hostname -I`.
2. Ouvrir `https://<adresse-du-Pi>:8443/` avec un nom ou une IP couvert par le certificat.
3. Autoriser le micro, garder la page au premier plan et rester silencieux pendant les trois secondes de calibration.
4. Dire « ALUMO », attendre la réponse, puis dire « Allume la lumière ». Vérifier la LED et l’historique.
5. Le bouton de réveil manuel permet aussi de repasser en veille. L’arrêt de l’IA désactive la détection vocale.

Arrêter le serveur avec `Ctrl+C`. Une seule session microphone peut être active.
Consulter les statistiques depuis un second appareil pour garder le microphone de l’iPhone actif.

## Installation

### Préparer une nouvelle carte

Environnement du prototype : Raspberry Pi 5, Raspberry Pi OS 64 bits, architecture
`aarch64`, Python 3.13.5. Utiliser une session utilisateur avec accès aux GPIO, au SPI
et au périphérique audio. L’installation des paquets nécessite une connexion réseau.

```bash
sudo apt update
sudo apt install -y git python3-venv python3-dev build-essential swig liblgpio-dev \
  libportaudio2 libsndfile1 ffmpeg sox pipewire-bin openssl
sudo raspi-config
```

Activer SPI dans les options d’interface si l’écran est utilisé. Vérifier que
`/dev/spidev0.0` existe après le redémarrage éventuel. Associer le haut-parleur
Bluetooth et le sélectionner comme sortie par défaut.

```bash
git clone https://github.com/Anasbouzbouz/SmartHouse.git
cd SmartHouse
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
```

Le fichier liste les dépendances directes du serveur et des utilitaires audio.
Il ne fige pas toutes les versions de la carte et ne couvre pas les notebooks
d’entraînement. La disponibilité des paquets natifs dépend de la distribution
et de la version Python. Sur une carte fonctionnelle, conserver l’environnement
existant et enregistrer ses versions avant tout changement :

```bash
python -m pip freeze > "$HOME/alumo-versions-pi.txt"
python -m pip check
```

### Ressources à vérifier avant le premier lancement

| Emplacement | Utilisation |
|---|---|
| `ai/models/wakeword/` | `alumo.tflite`, `frontend.npz` et `config.json` |
| `ai/models/final_model/` | `classifier.pth`, `scaler.pkl`, `classes.json` et modèle local `wav2vec2/` |
| `audio/responses/` | Réponses MP3 préenregistrées avec ElevenLabs, lues par FFplay |
| `audio/voices/` | Voix Piper féminine `fr_FR-siwis-medium.onnx` et fichier `.onnx.json` associé, à fournir localement |
| `web/certs/` | Certificat HTTPS `server.crt` et clé privée correspondante `server.key`, à fournir localement |
| `$ALUMO_PROFILE_DIR` | Profil Ridge facultatif au format NPZ, stocké hors du dépôt |

Restaurer les fichiers locaux depuis une sauvegarde de confiance. Pour une nouvelle
adresse, faire émettre un certificat incluant cette IP ou le nom DNS dans ses
SAN. Installer la confiance dans l’autorité locale sur le téléphone avec son
certificat public `ca.crt`. Garder la clé privée de l’autorité hors du serveur web.
Réserver le prototype à un réseau local de confiance. Ne pas publier les clés,
les profils vocaux ou la base de mesures.

```bash
openssl x509 -in web/certs/server.crt -noout -dates -ext subjectAltName
ls -lh web/certs/server.key audio/voices/fr_FR-siwis-medium.onnx{,.json}
ls -lh ai/models/final_model/wav2vec2/model.safetensors
command -v ffplay sox pw-play
python -m piper --help
```

## Commandes

| Fonction | Exemples de phrases |
|---|---|
| Porte | « Ouvre la porte » · « Ferme la porte » |
| Éclairage | « Allume la lumière » · « Éteins la lumière » |
| Ventilateur | « Allume la clim » · « Éteins la clim » |
| Surveillance | « Active la sécurité » · « Désactive la sécurité » |
| Mesures | « Température » · « Humidité » |

La climatisation de la maquette est simulée par un ventilateur. Les annonces
de température et d’humidité utilisent les mesures du DHT22 et la voix locale
Piper, avec traitement SoX et lecture PipeWire. En cas d’échec, l’interface
date les dernières valeurs valides. La réponse vocale signale l’indisponibilité.

Lorsque la surveillance est active, le capteur ultrasonique surveille la distance.
**Ignorer une alerte** coupe le buzzer tout en conservant la surveillance.
La désactivation de la sécurité est une commande distincte.

## Architecture embarquée

```mermaid
flowchart TD
    A["iPhone · microphone"] -->|"WSS /audio"| B["Flask-Sock sur Raspberry Pi"]
    B --> C{"État vocal"}
    C -->|Veille| D["DS-CNN LiteRT et filtre Ridge facultatif"]
    D -->|Réveil accepté| E["Attente d’une commande"]
    C -->|Éveillé| E
    E --> F["Audio mono 16 kHz · 3 s"]
    F --> G["Wav2Vec2 puis MLP"]
    G -->|Commande acceptée| H["Gestionnaire de commandes"]
    I["Interface web HTTPS"] -->|Commande manuelle| H
    H --> J["GPIO · capteurs et actionneurs"]
    H --> K["Réponse MP3 ou synthèse Piper"]
    J --> L["Journal SQLite"]
    G --> L
```

Le détecteur de réveil traite des segments de 1,5 s. Le classifieur de commandes
utilise les représentations Wav2Vec2, une normalisation et un MLP. Le serveur
limite PyTorch à deux threads. Les poids et le prétraitement doivent rester
cohérents avec la version entraînée. Charger uniquement des artefacts de confiance.

| Réglage | Valeur du dépôt | Fichier |
|---|---:|---|
| Début et fin du segment de réveil, relativement au bruit | +8 / +4 dB | `ai/wakeword_predictor.py` |
| Seuil DS-CNN | 0,87 | `ai/models/wakeword/config.json` |
| Seuil de reconnaissance des commandes | 0,85 | `ai/wav2vec_predictor.py` |
| Temporisation d’inactivité configurée | 10 s | `config.py` |
| Temporisation audio | 0,5 s | `config.py` |
| Intervalle DHT22 | 3 s | `config.py` |
| Distance de détection | 20 cm | `config.py` |

Le prédicteur de commandes utilise sa propre constante. Modifier uniquement
`CONFIDENCE_THRESHOLD` dans `config.py` ne change pas le seuil de Wav2Vec2.

### Affectation des GPIO

Numérotation BCM reprise de `config.py`.

| Composant | GPIO ou bus |
|---|---|
| LED | 16 |
| Servomoteur de la porte | 12 · ouvert 180°, fermé 75° |
| Ventilateur sur alimentation externe | 17 · commande par transistor |
| Buzzer | 26 · commande par transistor |
| DHT22 | 23 |
| Capteur ultrasonique | TRIG 5 · ECHO 6 |
| Écran | SPI0 CE0 · BL 18 · RST 27 · DC 22 |

Le ventilateur utilise deux éléments de 3,5 V selon le montage du prototype.
Les numéros GPIO désignent les signaux de commande. Ce tableau ne décrit pas le
câblage de puissance.

## Interface et données

Chemins relatifs à l’adresse HTTPS du serveur sur le port 8443.

| Chemin | Fonction |
|---|---|
| `/` · `/assistant` | Tableau de commande mobile et visage de l’assistant |
| `/status` · `/api/devices` · `/api/sensors` · `/api/security` | Consultation de l’état avec GET |
| `/api/security/silence` | Acquittement de l’alarme avec POST |
| `/history` · `/history.csv` | Historique filtrable et export des événements |
| `/benchmark` · `/api/benchmark` · `/benchmark.csv` | Performances en direct, données JSON et mesures de session |

Ajouter `?excel=1` aux routes CSV pour inclure la déclaration de séparateur
destinée à Excel. Pour un traitement automatisé, utiliser le CSV standard
délimité par des points-virgules. Le journal crée `database/alumo.db` et
`logs/alumo.log` sur la machine qui exécute le serveur. Les heures du journal
sont en UTC. Un simple `git pull` ne transfère pas ces données.

## Tests

Depuis la racine, environnement virtuel activé :

```bash
python -m unittest -v tests.control.test_journal tests.control.test_benchmark \
  tests.control.test_reliability tests.control.test_modes
python -m unittest -v tests.ai.test_wakeword_stream
python -m tests.control.test_state_manager
python -m tests.ai.test_wakeword
python -m tests.ai.test_wav2vec
```

Pour tester un enregistrement, passer le chemin WAV après `tests.ai.test_wav2vec`.
Arrêter le serveur avant les essais physiques qui réservent les mêmes GPIO.
Voir [les consignes de test](tests/README.md). Les essais matériels peuvent
déclencher le buzzer ou déplacer la porte.

## Performances

1. Laisser le serveur se stabiliser et vérifier que le micro est prêt.
2. Conserver le même état de sécurité et la même sortie audio pendant les deux phases.
3. Mesurer la veille avec le mot de réveil actif, puis répéter une série connue de commandes en mode éveillé. Viser au moins 60 relevés par mode.
4. Exporter le CSV avant l’arrêt. La fenêtre conserve 300 relevés système et 500 étapes de traitement. Un relevé est pris environ toutes les deux secondes.

Le tableau compare les moyennes des intervalles dont les deux extrémités présentent
le même mode et le même état de sécurité que le dernier relevé. Il exclut les
échantillons sans micro prêt et l’état désactivé. Le mode éveillé regroupe aussi
l’attente, l’écoute et la réponse. Une transition courte peut échapper à l’échantillonnage.

Le CPU global correspond à la carte entière. Le CPU du serveur compte 100 %
par cœur. La mémoire RSS correspond au processus. Ces compteurs ne mesurent pas
la puissance en watts. Le P95 indique la durée non dépassée par 95 % des essais.
La mesure du réveil commence après segmentation. Le temps vocal total va de la fin
de capture sur la carte jusqu’à la fin de la réponse, délai de reprise inclus.
Pour évaluer la reconnaissance, comparer chaque commande attendue au résultat
et inclure les rejets. Le score de confiance seul ne mesure pas le taux de réussite.

## Dépannage

| Symptôme | Vérification |
|---|---|
| `GPIO busy` | Chercher une seconde instance avec `pgrep -af 'web.server'` et arrêter celle qui utilise le matériel. |
| Micro indisponible | Contrôler l’adresse du certificat, l’autorisation du navigateur et la présence d’une autre session. |
| Réveil difficile | Refaire la calibration en silence, vérifier le profil et distinguer rejet du segment et rejet du modèle. |
| Mesure absente | Consulter l’historique. Trois échecs consécutifs du DHT22 déclenchent une entrée d’erreur. |
| MP3 audible mais mesures silencieuses | Vérifier la paire ONNX/JSON de Siwis, Piper, SoX et la sortie PipeWire. |
