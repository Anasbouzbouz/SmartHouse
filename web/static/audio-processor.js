
class AudioProcessor extends AudioWorkletProcessor {

    constructor() {
        super();

        this.buffer = new Float32Array(4096);
        this.offset = 0;
    }

    process(inputs) {

        const input = inputs[0];

        if (input && input.length > 0) {

            const samples = input[0];

            for (let i = 0; i < samples.length; i++) {

                this.buffer[this.offset++] = samples[i];

                if (this.offset === this.buffer.length) {

                    const chunk = this.buffer.slice();

                    this.port.postMessage(
                        chunk,
                        [chunk.buffer]
                    );

                    this.offset = 0;
                }
            }
        }

        return true;
    }
}

registerProcessor("audio-processor", AudioProcessor);
