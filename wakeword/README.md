# Kale's wake word

`kale.onnx` is Kale's own wake word model. Nobody recorded anything: it was trained on synthetic voices.

**How it was made**
1. `make_clips.py` uses Piper text-to-speech with 1,000+ different voices (British voice packs with 109+ speakers and lots of accents, plus 904 American speakers) to say "yo Kale", "hey Kale", "wait, Kale", "Kale"... Then it roughens each clip like a real room: echo, a cheap laptop mic, background noise and chatter, random volume.
2. It also makes **sound-alikes** that must NOT trigger ("Kyle", "Gail", "scale", "okay", "Yale"...) and everyday sentences.
3. `train.py` turns each 1.3 s clip into openWakeWord's sound features (16 x 96 numbers), adds about a million windows of real-world audio from the ACAV100M dataset, and trains a small neural network (1536 -> 128 -> 64 -> 1) written in plain numpy. Two extra rounds of **hard negative mining** retrain it on the real-world clips that fooled it most.
4. It's exported to ONNX (the format openWakeWord loads) and scored on voices it never trained on, and on 10.7 hours of real audio to count false alarms per hour.

**Safety net:** when the wake word fires, Kale transcribes what was said and only answers if "Kale" is really in it. A false alarm costs a second of CPU and nothing else.

To retrain it you need the voices (`python -m piper_tts.download_voices --data-dir voices ...`) and the openWakeWord feature datasets from Hugging Face (`davidscripka/openwakeword_features`), about 4 GB in total.
