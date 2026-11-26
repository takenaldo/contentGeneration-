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

## User Test 1 — Radio Cut

**Date:** Pending
**Participants:** Not yet conducted

| Participant | What they said | What will change |
| ----------- | -------------- | ---------------- |
| Pending     | —              | —                |

**Changes made to storyboard:** Dialogue and delivery directions for Menelik II, Empress Taytu, and Count Antonelli should be reviewed during user testing for historical clarity and vocal differentiation.

---

## User Test 2 — Near-final Cut

**Date:** Pending
**Participants:** Not yet conducted

| Participant | What they said | What will change |
| ----------- | -------------- | ---------------- |
| Pending     | —              | —                |

**Changes made:** —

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

We have shown reviewers the first version of video and they commented - The sunlit in the room and the face of the characters is not - The face of the charcters is not close enough to the real characters

After we fixed the first version the reviewers find the second version better, - Better video but still needs more editing
