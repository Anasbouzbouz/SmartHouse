
class AmiNasFace {

    constructor(containerId) {

        this.container = document.getElementById(containerId);

        this.container.innerHTML = `
            <svg class="aminas-face" viewBox="0 0 320 180">

                <g class="eyes-open">
                    <rect class="eye"
                          x="65" y="30"
                          width="58" height="70" rx="23"/>

                    <rect class="eye"
                          x="197" y="30"
                          width="58" height="70" rx="23"/>
                </g>

                <g class="eyes-closed">
                    <path d="M65 70 Q94 95 123 70
                             M197 70 Q226 95 255 70"/>
                </g>

                <g class="eyes-disabled">
                    <path d="M75 40 L115 85 M115 40 L75 85
                             M205 40 L245 85 M245 40 L205 85"/>
                </g>

                <text class="sleep-symbol"
                      x="265" y="35">zZ</text>

                <path class="mouth-smile"
                      d="M130 125 Q160 155 190 125"/>

                <ellipse class="mouth-sleep"
                         cx="160" cy="135" rx="8" ry="5"/>

                <ellipse class="mouth-talking"
                         cx="160" cy="135" rx="23" ry="18"/>

                <g class="thinking-dots">
                    <circle cx="140" cy="135" r="5"/>
                    <circle cx="160" cy="135" r="5"/>
                    <circle cx="180" cy="135" r="5"/>
                </g>

                <g class="listening-waves">
                    <circle cx="160" cy="135" r="9"/>
                    <path d="M35 45 Q15 70 35 95
                             M285 45 Q305 70 285 95"/>
                </g>

                <path class="mouth-disabled"
                      d="M140 135 H180"/>

                <path class="mouth-error"
                      d="M135 145 Q160 120 185 145"/>

            </svg>
        `;

        this.setState("sleep");
    }


    setState(state) {

        const validStates = [
            "sleep",
            "awake",
            "waiting",
            "listening",
            "thinking",
            "talking",
            "success",
            "error",
            "disabled"
        ];

        if (!validStates.includes(state)) {
            console.warn("Etat inconnu :", state);
            return;
        }

        this.state = state;

        this.container.dataset.state = state;
    }
}
