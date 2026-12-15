
from threading import RLock


class CommandManager:

    def __init__(self, actuators, sensors=None, security=None):

        self.actuators = actuators
        self.sensors = sensors
        self.security = security
        self.lock = RLock()

    def execute(self, command):

        with self.lock:

            # Commandes des actionneurs
            actions = {
                "ouvre_la_porte": (
                    "door_open", True,
                    self.actuators.open_door,
                    "open_door", "door_already_open"
                ),
                "ferme_la_porte": (
                    "door_open", False,
                    self.actuators.close_door,
                    "close_door", "door_already_closed"
                ),
                "allume_la_lumiere": (
                    "light", True,
                    self.actuators.light_on,
                    "light_on", "light_already_on"
                ),
                "eteins_la_lumiere": (
                    "light", False,
                    self.actuators.light_off,
                    "light_off", "light_already_off"
                ),
                "allume_la_clim": (
                    "fan", True,
                    self.actuators.fan_on,
                    "fan_on", "fan_already_on"
                ),
                "eteins_la_clim": (
                    "fan", False,
                    self.actuators.fan_off,
                    "fan_off", "fan_already_off"
                )
            }

            if command in actions:

                key, target, action, response, already = actions[command]

                with self.actuators.lock:

                    status = self.actuators.get_status()

                    if status[key] is target:
                        return already

                    action()

                return response

            # Securite
            if command == "active_la_securite":

                if self.security is None:
                    return "security_unavailable"

                if not self.security.enable():
                    return "security_unavailable"

                return "security_on"

            if command == "desactive_la_securite":

                if self.security is None:
                    return "security_unavailable"

                self.security.disable()

                return "security_off"

            # Temperature
            if command == "demande_temperature":

                if self.sensors is None:
                    return None

                return {
                    "type": "temperature",
                    "value": self.sensors.get_temperature()
                }

            # Humidite
            if command == "demande_humidite":

                if self.sensors is None:
                    return None

                return {
                    "type": "humidity",
                    "value": self.sensors.get_humidity()
                }

            # Mot d'activation
            if command == "alumo":
                return "wake_up"

            # Bruit et silence
            if command in ("noise", "silence"):
                return None

            return "unknown"
