# DESIGN.md

## Audience and Intent

**Audience:** General audiences, students, and Ethiopian/African history enthusiasts interested in concise, dramatic historical storytelling on digital platforms.

**Where they watch:** YouTube (16:9 widescreen) and short-form vertical feeds such as YouTube Shorts, TikTok, and Instagram Reels (9:16).

**Intent (one sentence):** To convey the tension, diplomatic deception, and unyielding sovereignty behind the 1890 confrontation over Article XVII of the Treaty of Wuchale through a focused, narrated historical short.

### Storytelling Approach

- **Dialogue-Driven Historical Drama:** The story is delivered through in-character dialogue, with Menelik II voiced by Charon, Empress Taytu Betul by Kore, and Count Pietro Antonelli by Fenrir. `pipeline/narration.py` generates each line separately so pacing, delivery, and character voice remain tied to the scene.
- **Visual Contrast:** Warm candlelit and sunbeam amber across Ethiopian royal textiles (`Menelik II`, `Empress Taytu Betul`) contrasted against cold metallic shadows and rigid European diplomatic framing (`Count Antonelli`).
- **Musical Arc:** Two continuous instrumental cues generated with `facebook/musicgen-small` — `MUS_01_TENSION` (low cello drone, masinko, soft pulse) crossfading into `MUS_02_DEFIANCE` (kebero drum, low strings, embilta horn) at Empress Taytu's intervention.

---

## Audience Testing Status

The target audience is students and Ethiopian/African-history enthusiasts, with an
additional quality check from digital-video viewers. The repository currently has
informal reviewer comments, but it does **not** contain documented evidence of three
separate people completing both cuts. Those records remain blank rather than being
fabricated.

## Radio-Cut Test Protocol

Recruit at least three participants from the stated audience. Give each participant
the 16:9 radio cut and ask them to:

1. Identify the clearest and least clear historical point.
2. Record whether character changes are distinguishable by voice.
3. Mark timing errors or places where the music masks dialogue.
4. Choose one visual or pacing change that would materially improve understanding.

Log participants as P1–P3, not with personal names. Record the exact comment,
whether the team agrees, and the storyboard or code change made as a result.

| Participant | Radio-cut evidence | What changed |
|-------------|--------------------|--------------|
| P1 | Pending | Pending |
| P2 | Pending | Pending |
| P3 | Pending | Pending |

## Near-Final-Cut Test Protocol

Recruit the same three participants or three additional audience members. Show the
near-final cut and compare it with the radio cut. Ask about shot continuity, character
likeness, pacing, historical clarity, and the epilogue.

| Participant | Near-final evidence | What changed |
|-------------|---------------------|--------------|
| P1 | Pending | Pending |
| P2 | Pending | Pending |
| P3 | Pending | Pending |

## Existing Informal Evidence

The repository records that a first review said the room was too sunlit and the
characters' faces were not close enough to identifiable historical figures. The
reported second review said the video was better but still needed further editing.
These comments informed a request for less dominant lighting and closer character
likeness, but they do not constitute three-participant test records.

---

## Shot Rationale

Each shot has a stated narrative and visual purpose:

| Shot # | Beat                                  | Description                                                                                             | Reason it exists                                                                                                                        |
| ------ | ------------------------------------- | ------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `SC01` | Establishing Tension                  | Wide sunlit hall at Entoto with a grand Ethiopian flag waving and the `"ADWA, But Why?"` title overlay. | Hooks viewers immediately, establishes the 1890 imperial setting, and frames the central question behind the Treaty of Wuchale dispute. |
| `SC02` | The Diplomatic Ultimatum              | Medium shot on Antonelli tapping the Italian column of the parchment.                                   | Introduces Rome's claim under the Italian text of Article XVII—framing Ethiopia as an Italian protectorate.                             |
| `SC03` | Sovereignty Asserted                  | Medium close-up on Menelik II, cutting to the Amharic vs. Italian script.                               | Reveals the deliberate translation discrepancy: the Amharic text offered an optional intermediary, not submission.                      |
| `SC04` | European Arrogance                    | Close-up over Menelik's shoulder on Antonelli with subtle handheld tension.                             | Shows diplomatic inflexibility as Antonelli insists Europe's powers have already been notified.                                         |
| `SC05` | Empress Taytu Intervenes              | Rapid push-in from two-shot to close-up on Empress Taytu Betul.                                         | Marks the emotional and musical turning point (`MUS_02_DEFIANCE` crossfade) as Taytu steps in to defend Ethiopia's honor.               |
| `SC06` | Climax: "We Do Not Fear the Italians" | Locked-off framing on Taytu raising and lowering her hand in golden light.                              | Delivers the moral climax of the film: choosing war over a shameful treaty.                                                             |
| `SC07` | The Final Break & Epilogue            | Slow pull-back as Menelik rises beside Taytu; fade to black with epilogue text.                         | Seals unified Ethiopian defiance and connects the 1890 confrontation to the 1896 victory at Adwa.                                       |

The strongest audience evidence available is that reviewers saw improvement between
the first and second versions but still requested better character likeness and
editing. That finding informed stronger character prompts and closer visual-continuity
review. It is candid but limited: the repository does not contain evidence for three
participants completing both required cuts.

## Reflection and Learning

The hardest technical problem was keeping a coherent, consistent pipeline while
external providers changed, exhausted quotas, ran out of memory, or failed endpoints.
The solution was staged caching, explicit fallback behavior, and FFmpeg as the local
synchronization layer.

The strongest audience lesson was that model output can improve materially without
becoming historically convincing. A better-looking second version was still not enough
for the reviewers, who asked for closer character likeness and further editing.

## Practices Tested

- **A practice that beat instinct:** Fast local FFmpeg fallbacks were expected to be
  only temporary, but they proved more useful than repeated provider calls for radio
  and near-final review. Evidence: `pipeline/shots.py` and the 35.94s assembly
  measurement in `COSTS.md`.
- **A practice that did not beat instinct:** Consolidating everything into a single
  historical narrator initially appeared safer for free-tier TTS, but it weakened the
  dialogue-driven dramatic format. The repository returned to character-specific lines;
  evidence is the voice map and cache implementation in `pipeline/narration.py`.

## Curiosity Beyond the Floor

The project tested more than provider success: it compared 16:9 and 9:16 exports,
radio and near-final assembly paths, Wan 2.2 against Ken Burns, and exact free-tier
failure behavior. It also exported reusable keyframe prompts and FFmpeg filter scripts,
making the intermediate stages inspectable outside the original pipeline.
An extra-language benchmark is not documented and should not be claimed until
Amharic/English pronunciation evidence is collected.
