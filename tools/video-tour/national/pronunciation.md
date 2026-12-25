# Pronunciation notes for the tour narration

The narrator is Kokoro v1.0 (`kokoro-onnx` 0.6.1), voice `af_heart`, speed `0.9`, language `en-us`, the same voice as the Greater Philadelphia tour. Every line of the December 25, 2026 national tour was generated fresh with it.

Captions show what viewers read. Spoken text is what goes to the voice. They differ only where a swap below applies. The swaps live in `config.json` (`substitutions`) and are applied by `narration.py`, so captions never change.

| Caption text | Spoken as | Why |
|---|---|---|
| `O*NET` | `O-net` | Kokoro spells out the asterisk. Matches the December 18 lines. |
| `$150,000` | `150,000 dollars` | Matches the December 18 lines. |
| ` vs. ` | ` versus ` | Without it Kokoro says "vee-ess". Kept from the Philadelphia kit; no national line uses it. |

Words checked and left as they are:

- **Jooble** comes out as "JOO-bul" (`dʒˈuːbəl`).
- **median annual pay** is read normally.
- **Dates** such as "December 25, 2026" are read as a date.
- **USAJobs** comes out as "U-S-A jobs" (`jˌuːˌɛsˈeɪ dʒˈɑːbz`).
- **RJLD**, **CSV**, **JSON** and **XLSX** are spelled out letter by letter ("JSON" as "jay-son").
- **O*NET-mapped** becomes "O-net-mapped" through the `O*NET` swap.
- Numbers such as "0 to 12" and "Top 15" are read as numbers.

To hear how Kokoro will say something before you generate a line, print its phonemes:

```
python -c "from kokoro_onnx import Kokoro; k=Kokoro('work/models/kokoro-v1.0.onnx','work/models/voices-v1.0.bin'); print(k.tokenizer.phonemize('Jooble and USAJobs', 'en-us'))"
```

If a line needs a one-off reading that shouldn't apply everywhere, give that line its own `"spoken"` field in `script.json` instead of adding a global swap. Add a row here when you add a swap.
