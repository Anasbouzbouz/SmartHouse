# Tests ALUMO

Lancer depuis la racine du dépôt, avec la .venv activée.
Les commandes utilisent les modules Python pour conserver les imports du projet.

## Tests sans actionneur

    python3 -m unittest -v tests.ai.test_wakeword_stream
    python3 -m tests.control.test_state_manager
    python3 -m tests.ai.test_wakeword
    python3 -m tests.ai.test_wav2vec
    python3 -m tests.audio.test_voice_alumo --demo --voix 1

Le chargement du profil personnel dépend de ALUMO_PROFILE_DIR.
Le test vocal utilise le haut-parleur. Sans --demo, démarrer Flask et vérifier --host.

## Tests manuels

Arrêter le serveur avant les tests GPIO. Vérifier les broches et les limites mécaniques
avant chaque essai. Le test du servo est indépendant du réglage de la porte.
Exécuter un seul test à la fois. Ctrl+C termine les boucles.

    python3 -m tests.audio.test_speaker
    python3 -m tests.control.test_security
    python3 -m tests.hardware.test_actuators
    python3 -m tests.hardware.test_buzzer
    python3 -m tests.hardware.test_dht22
    python3 -m tests.hardware.test_display
    python3 -m tests.hardware.test_fan
    python3 -m tests.hardware.test_lcd
    python3 -m tests.hardware.test_led
    python3 -m tests.hardware.test_sensors
    python3 -m tests.hardware.test_servo
