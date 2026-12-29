if __name__ == "__main__":
    from control.state_manager import StateManager, AssistantState

    manager = StateManager()

    # Test 1 : Initialisation
    print("\n1. Initialisation")
    print(manager.get_status())

    # Test 2 : Ecoute
    print("\n2. Listening")
    manager.set_state(AssistantState.LISTENING)
    assert manager.can_listen()
    print(manager.get_status())

    # Test 3 : Prediction
    print("\n3. Thinking")
    manager.set_state(AssistantState.THINKING)
    assert not manager.can_listen()
    print(manager.get_status())

    # Test 4 : Reponse vocale
    print("\n4. Talking")
    manager.set_state(AssistantState.TALKING)
    assert not manager.can_listen()
    print(manager.get_status())

    # Test 5 : Arret IA
    print("\n5. Disabled")
    manager.disable_ai()
    assert not manager.can_listen()
    print(manager.get_status())

    # Test 6 : Protection apres arret
    print("\n6. Protection")
    assert not manager.set_state(AssistantState.LISTENING)

    # Test 7 : Reactivation IA
    print("\n7. Reactivation")
    manager.enable_ai()
    assert manager.can_listen()
    print(manager.get_status())

    print("\nTous les tests sont valides.")
