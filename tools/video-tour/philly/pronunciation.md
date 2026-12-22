# Pronunciation notes for the tour narration

The narrator is Kokoro v1.0 (`kokoro-onnx` 0.6.1), voice `af_heart`, speed `0.9`, language `en-us`. The same voice made the December 18, 2026 tour and the lines added on December 22, 2026.

Captions show what viewers read. Spoken text is what goes to the voice. They differ only where a swap below applies. The swaps live in `config.json` (`substitutions`) and are applied by `narration.py`, so captions never change.

| Caption text | Spoken as | Why |
|---|---|---|
| `O*NET` | `O-net` | Kokoro spells out the asterisk. Matches the December 18 lines. |
| `$150,000` | `150,000 dollars` | Matches the December 18 lines. |
| ` vs. ` | ` versus ` | Without it Kokoro says "vee-ess". Approved December 22, 2026 for "Entry vs. senior". |

Words checked and left as they are:

- **Jooble** comes out as "JOO-bul" (`dʒˈuːbəl`).
- **median annual pay** is read normally.
- **Dates** such as "December 22, 2026" are read as a date.

To hear how Kokoro will say something before you generate a line, print its phonemes:

```
python -c "from kokoro_onnx import Kokoro; k=Kokoro('work/models/kokoro-v1.0.onnx','work/models/voices-v1.0.bin'); print(k.tokenizer.phonemize('Entry vs. senior', 'en-us'))"
```

If a line needs a one-off reading that shouldn't apply everywhere, give that line its own `"spoken"` field in `script.json` instead of adding a global swap. Add a row here when you add a swap.
