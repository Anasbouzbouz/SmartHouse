if __name__ == "__main__":
    from audio.speaker import Speaker
    from time import sleep

    speaker = Speaker()

    speaker.speak("startup")

    sleep(1)

    speaker.speak("light_on")

    sleep(1)

    speaker.speak({
        "type": "temperature",
        "value": 24.5
    })

    sleep(1)

    speaker.speak({
        "type": "humidity",
        "value": 48.2
    })

    sleep(1)

    speaker.speak("intrusion")
