if __name__ == "__main__":
    from hardware.display import DisplayManager
    from control.state_manager import StateManager
    from time import sleep

    state_manager = StateManager()
    display = DisplayManager(state_manager)

    display.start()

    try:

        states = [
            "sleep",
            "awake",
            "waiting",
            "listening",
            "thinking",
            "talking",
            "success",
            "error"
        ]

        while True:

            for state in states:

                print("Test :", state)

                state_manager.set_state(state)

                sleep(4)

            state_manager.disable_ai()
            sleep(4)
            state_manager.enable_ai()

    except KeyboardInterrupt:

        print("Test termine.")

    finally:

        display.close()
