
from enum import Enum
from threading import RLock
import time

from config import INACTIVITY_TIMEOUT, WAKE_WORD_ENABLED


class AssistantState(str, Enum):

    SLEEP = "sleep"
    AWAKE = "awake"
    WAITING = "waiting"
    LISTENING = "listening"
    THINKING = "thinking"
    TALKING = "talking"
    SUCCESS = "success"
    ERROR = "error"
    DISABLED = "disabled"


class StateManager:

    def __init__(self):

        self.lock = RLock()
        self.ai_enabled = True

        self.state = (
            AssistantState.SLEEP
            if WAKE_WORD_ENABLED
            else AssistantState.WAITING
        )

        self.last_activity = time.monotonic()

    # Modifier l'etat
    def set_state(self, state):

        with self.lock:

            state = AssistantState(state)

            if not self.ai_enabled:
                return False

            if state == AssistantState.DISABLED:
                return False

            self.state = state
            self.last_activity = time.monotonic()

            print("AmiNas state:", state.value)

            return True

    # Recuperer l'etat actuel
    def get_state(self):

        with self.lock:
            return self.state.value

    # Autoriser la reception audio
    def can_listen(self):

        with self.lock:

            return self.ai_enabled and self.state in (
                AssistantState.SLEEP,
                AssistantState.WAITING,
                AssistantState.LISTENING
            )

    # Arreter l'IA
    def disable_ai(self):

        with self.lock:

            self.ai_enabled = False
            self.state = AssistantState.DISABLED

            print("AI disabled")

    # Reactiver l'IA
    def enable_ai(self):

        with self.lock:

            self.ai_enabled = True

            self.state = (
                AssistantState.SLEEP
                if WAKE_WORD_ENABLED
                else AssistantState.WAITING
            )

            self.last_activity = time.monotonic()

            print("AI enabled")

    # Reinitialiser le compteur
    def reset_activity(self):

        with self.lock:
            self.last_activity = time.monotonic()

    # Verifier les 10 secondes d'inactivite
    def check_inactivity(self):

        with self.lock:

            if not self.ai_enabled:
                return False

            if not WAKE_WORD_ENABLED:
                return False

            if self.state != AssistantState.WAITING:
                return False

            elapsed = time.monotonic() - self.last_activity

            if elapsed >= INACTIVITY_TIMEOUT:

                self.state = AssistantState.SLEEP

                print("AmiNas returned to sleep")

                return True

            return False

    # Recuperer le statut global
    def get_status(self):

        with self.lock:

            return {
                "state": self.state.value,
                "ai_enabled": self.ai_enabled,
                "microphone_allowed": self.can_listen()
            }
