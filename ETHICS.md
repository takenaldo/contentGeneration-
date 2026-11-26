# ETHICS.md

## Consent Records & Historical Likeness

This film depicts real 19th-century historical figures from 1890 (*Emperor Menelik II*, *Empress Taytu Betul*, and *Count Pietro Antonelli*) in an illustrated historical drama.

- **Historical Likeness Disclosure:** Because the keyframe and motion models generate visual depictions of named historical figures, **historical likenesses may exist** in the rendered imagery. These depictions are artistic interpretations based on historical descriptions (royal shamma, velvet cape, netela, 19th-century diplomatic uniform) and are not archival photographs.
- **No Living Person Likeness or Voice Cloning:** No living person's face, likeness, or cloned voice is used anywhere in the pipeline.
- **Synthetic Dialogue:** Scene dialogue is generated with prebuilt synthetic voices (`Charon`, `Kore`, and `Fenrir` via Gemini 3.8 Flash TTS). These voices dramatize historical figures and are not intended to impersonate recorded voices or claim historical authenticity.

| Subject | What is generated | Consent given? | Date | Notes |
|---------|------------------|----------------|------|-------|
| Historical figures (Menelik II, Empress Taytu, Count Antonelli) | Illustrated keyframes (`SC01`–`SC07`) & motion clips | N/A (19th-century historical figures) | 2026-11-25 | Artistic depictions; historical likenesses may exist |
| Character dialogue (`menelik_ii`) | Prebuilt synthetic TTS voice (`Charon`) | N/A (prebuilt synthetic voice) | 2026-11-26 | No voice cloning; dramatic interpretation |
| Character dialogue (`empress_taytu`) | Prebuilt synthetic TTS voice (`Kore`) | N/A (prebuilt synthetic voice) | 2026-11-26 | No voice cloning; dramatic interpretation |
| Character dialogue (`count_antonelli`) | Prebuilt synthetic TTS voice (`Fenrir`) | N/A (prebuilt synthetic voice) | 2026-11-26 | No voice cloning; dramatic interpretation |

## Viewer Consent and Test Materials

- Synthetic renders of historical figures do not require living-person consent, but
  release copy must disclose that likenesses are artistic interpretations.
- Audience participants should receive the same disclosure and a plain-language
  privacy notice before testing. Record only P1/P2/P3 identifiers unless a participant
  explicitly consents to attribution.
- No participant audio, face recording, or personal data should be committed to this
  repository. Test summaries should contain only the comment, its interpretation,
  and the resulting change.

## Model Licences

| Model | Licence | Commercial use? | Notes |
|-------|---------|----------------|-------|
| FLUX.1 schnell (`@cf/black-forest-labs/flux-1-schnell`) | Apache 2.0 | Yes | Used for keyframes (`SC01`–`SC07`) via Cloudflare Workers AI |
| Wan 2.2 TI2V-5B (`Wan-AI/Wan2.2-TI2V-5B-Diffusers`) | Apache 2.0 | Yes | Used for motion shots on Kaggle T4 GPU |
| Meta MusicGen (`facebook/musicgen-small`) | CC-BY-NC 4.0 (weights) / MIT (code) | **No** (non-commercial) | Used for `MUS_01_TENSION` and `MUS_02_DEFIANCE` |
| Gemini 3.5 Flash-Lite & 3.8 Flash TTS | Google API ToS | Per terms | Free tier |

## Labelling Plan

- YouTube / TikTok / Meta AI-content disclosure: **switched on**
- End card in film: `"Made with AI"` (2.5s end card rendered by `pipeline/assemble.py`)
- Provenance metadata: kept intact where supported

## Style & Cultural Respect Notes

- Prompts describe visual qualities (*"high-contrast chiaroscuro lighting, rich Ethiopian royal textiles, warm candle/sunbeam amber"*) rather than naming living artists.
- Historical framing treats the Treaty of Wuchale dispute and Empress Taytu Betul's historical role with respect and accuracy.
