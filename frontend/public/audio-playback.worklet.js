/**
 * AudioWorklet processor that plays back PCM16 audio from the voice agent.
 * Receives Int16Array buffers via port.postMessage from the main thread.
 * Accepts a "flush" command to clear the playback queue (on interrupts).
 */
class PlaybackProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this._queue = [];
    this._offset = 0;

    this.port.onmessage = (e) => {
      if (e.data === "flush") {
        this._queue = [];
        this._offset = 0;
        return;
      }
      // Expect ArrayBuffer of Int16 samples
      this._queue.push(new Int16Array(e.data));
    };
  }

  process(_, outputs) {
    const output = outputs[0];
    if (!output || !output[0]) return true;

    const channel = output[0];

    for (let i = 0; i < channel.length; i++) {
      if (this._queue.length === 0) {
        channel[i] = 0;
        continue;
      }

      const current = this._queue[0];
      channel[i] = current[this._offset] / 0x8000;
      this._offset++;

      if (this._offset >= current.length) {
        this._queue.shift();
        this._offset = 0;
      }
    }

    return true;
  }
}

registerProcessor("playback-processor", PlaybackProcessor);
