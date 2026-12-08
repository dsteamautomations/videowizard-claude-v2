# 07 — Voices, languages, text overlays, mascot, the guide, drawings and motion graphics (HyperFrames)

Built from 57047a1 (server 0.140.0) on 6 Dec 2026, by a helper of Claude; every line number is of that commit.

Paths are under `server/app/` unless they start with `server/`. "session" means a JSON record in storage, named in each section.

## What this area does

- **Voices**: the operator searches the voice library, tries voices on a test passage, narrates the script, corrects words, and makes one narration final. That narration is the voice stage output.
- **Languages**: a finished film is converted into a run of its own in another language. Only the narration and subtitles are made; picture and on-screen text stay the source film's (release 1).
- **Text overlays**: the last step of visuals before the editor's package. The assistant proposes a list, the operator decides each overlay on a still picture, the server makes transparent clips.
- **Mascot**: a client's character, kept under the client, placed as six-second clips at moments of a film, directly after the text overlays.
- **The guide**: how an AI video shot is made: a Blender layout from a scene description, a fresh checker's verdict, a still from the layout's first frame, the operator's approval, a paid take.
- **Drawings, motion graphics (HyperFrames), 3D**: a thing's drawing set (`draw3d`), the older SVG scene renderer (`drawn`, `svg_scene`), and the HyperFrames project rules, finish layer, corner note and shared parts (`motion`).

---

## 1. Voices

Files: `voices.py`, `voice_direction.py`, `voice_timing.py`, `elevenlabs.py`, `spelling_hints.py`.

### 1.1 Steps in order

| # | Step | Where |
|---|------|-------|
| 1 | Direction and test passage, in the chat: one of `best_fit`, `experimental`, `none`, plus up to three test passages and the one chosen | `voices.py` `record_direction()` :416 |
| 2 | Browse: search library / account / favourites | `voices.py` `search()` :211 |
| 3 | Tryout: up to six voices read the chosen passage with the direction | `voices.py` `tryout()` :914; cap `TRYOUT_MAX` :17 |
| 4 | Narration: up to three voices read the whole script | `voices.py` `narrate_many()` :940, `narrate()` :872; cap `NARRATE_MAX` :17 |
| 5 | Per-voice tweak of one sentence's tag | `voices.py` `set_tweaks()` :463 |
| 6 | A word that sounds wrong: hear a respelling, make it final, narrate again | `voices.py` `try_word()` :756, `finalise_word()` :796, `remove_word()` :816 |
| 7 | Make one narration final: the voice stage output | `voices.py` `finalise()` :959 |

- Page steps are `STEPS = ('browse', 'try', 'narrations', 'final')` :18; `set_step()` :70.
- The one next thing inside the stage, as `vw next` says it: `voices.py` `voice_do_next()` :980. Pronunciation is never a chat question (:981).
- Once a final narration exists, tryouts, narrations and word tries are refused (`VOICE_FINAL`) until `vw revise --stage voice`: `refuse_after_final()` :865.
- At the first narration or first word try, the client's final words from their newest earlier film are copied in once: `ensure_client_words()` :832.
- A library voice not on the account is saved to it from its remembered identity: `ensure_on_account()` :302.
- The narration uses the settings of that voice's latest audition, else the defaults: `heard_settings()` :899, `v4_settings()` :907.

### 1.2 Decisions shown to the operator

| Decision | Values | Code |
|----------|--------|------|
| Direction | `best_fit`, `experimental`, `none` | `record_direction()` :421 |
| Test passage | 1..3, each 50 to 100 words, starting at a sentence start; a script under 50 words is its own passage | `voice_direction.py` `validate_passages()` :211, `PASSAGE_MIN/MAX/PASSAGES_MAX` :197 |
| Voices to try | 1 to 6, no repeat | `check_cap()` :86 |
| Voices to narrate | 1 to 3 | `check_cap()` :86 |
| Tag of one sentence | a suggested tag or a typed one; brackets added | `voice_direction.py` `SUGGESTED_TAGS` :21, `bracketed()` :25 |
| A word's spelling | typed; or Hindi/Tamil script suggestions on a button | `suggest_spellings()` :726 |
| Word final / removed | per word | `finalise_word()` :796, `remove_word()` :816 |
| Favourite, release, restore of a voice | | `set_favourite()` :290, `release()` :339, `restore()` :349 |
| Final narration | one job; the click is the choice, words kept when given | `finalise()` :959 |

### 1.3 Records and statuses

Storage, all under `<run id>/voice/` (`_key()` :379; `load_doc()` :383, `save_doc()` :393):

| File | Shape | Made by |
|------|-------|---------|
| `page.json` | `{contract: 'vw2-voice-page-v2', shortlist, excerpt, pick, narrations[], final, step, tried[]}` | `new_page_state()` :66 |
| `direction.json` | `{contract: 'vw2-voice-direction-v2', kind_of_film, options, registers, chosen, register, base[], digest, approved_by, at, number, quote, tweaks{voice_id: [...]}, test_passages, passage{n, first_word, last_word, words, text}, sentences}` | `record_direction()` :443 |
| `pronunciations.json` | `{version, items[], dictionary, dictionaries{digest: locator}, digest, by, at}`; item `{word, say_as, ipa, kind, final{say_as, ipa}|None, tries, heard{voice_id: {say_as, alone, job_id}}, from_run?}` | `try_word()` :786, `_rebuild()` :671 |

- A narration row on `page.json`: `{job_id, voice_id, name, model_id, direction_number, pronunciations_version, pronunciations_digest, settings, direction_digest, tweaks, by, at, from, number}`; marks `made_before_direction_change`, `made_before_pronunciations_change`: `narrate()` :885, `add_narration()` :96, `mark_direction_change()` :101.
- A tried row: `{voice_id, asked_as, name, job_id, settings, at}`: `tryout()` :933.
- Word state: `final` or `trying`: `words_view()` :637, `_is_final()` :632. A list from before design/194 has no states and reads as final: `_final_of()` :616.
- Whether a narration is behind the approved words: by digest, else by the counter: `narration_behind()` :662.
- Direction number: same digest keeps its number, a changed one takes the next: `direction_number()` :486.
- Voice stage output body: `final_body()` :107: files `narration.mp3`, `timing.json`; summary carries `voice_id, name, model_id, settings, duration_s, source_script, beats, direction_digest, tweaks, cost, content_digest, direction, recorded_from, recorded_at`.
- Per-beat rows from word timing: `beat_rows()` :125; `BREATHING_PAUSE_S = 0.8` :122.
- Database tables: `vw2_voices` (register: `voice_id, name, source, public_owner_id, original_voice_id, favourite, favourite_by, favourite_at, note`) `remember()` :265; `vw2_voice_events` (`voice_id, event, by_id, by_name, note`; events `favourite`, `unfavourite`, `release`, `restore`) `event()` :286.
- Timing file: `{contract: 'videowizard-generation-timing-v1', source_clock, method, source_script, text_sha256, alignments, script_characters_match, words[{id W00001, text, passage_id P001, start_s, end_s, character_start, character_end}], passage_parser, last_character_end_s, verification_scope}`: `voice_timing.py` `timing_evidence()` :100.

### 1.4 Jobs

All voice jobs are rows of `vw2_jobs` with `stage='voice'`, made by `jobs.submit_voice` (not in this file set).

| Request | Fields set here | From |
|---------|-----------------|------|
| Tryout | `kind: 'audition', voice_id, text, directed, passage, model_id, settings`; one sub-request id per voice | `tryout()` :930, `sub_request_id()` :76 |
| Narration | `kind: 'narration', voice_id, text, model_id, settings` | `narrate()` :883 |
| Word try | `kind: 'audition'` plus `pronounce: {word, say_as, alone, as_written?}` | `try_word()` :772, :782 |

- A word try is not counted as an audition of the voice: `aggregate()` :39, `heard_settings()` :903.
- A same try made before and not failed is reused, not paid again: `_kept_try()` :704; `KEPT_STATES` :701.
- `narrate_many()` leaves out a voice whose job raised `SAME_RECORDING` when others were made :948.

### 1.5 Outside services

| Service | Setting | Calls |
|---------|---------|-------|
| ElevenLabs (`https://api.elevenlabs.io`, fixed) | `ELEVENLABS_API_KEY` | `elevenlabs.py` `ElevenLabs.request()` :39. Paths used: `/v1/shared-voices`, `/v2/voices`, `/v1/voices/{id}` (GET, DELETE), `/v1/voices/add/{owner}/{voice}`, `/v1/user/subscription`, `/v1/models`, `/v1/text-to-speech/{id}[/with-timestamps]`, `/v1/pronunciation-dictionaries/add-from-rules` |
| Gemini text (model `gemini-3.8-flash`) | the server's Gemini key pool (`keys.pool('gemini', settings())`) | `spelling_hints.py` `suggest()` :44 |
| ffprobe / ffmpeg (local) | `FFPROBE_EXECUTABLE`, `FFMPEG_EXECUTABLE` | `voice_timing.py` `inspect_audio()` :25 |

- Models: `MODELS = ('eleven_v4', 'eleven_multilingual_v2', 'eleven_v3')`, `DEFAULT_MODEL = 'eleven_v4'`, `DEFAULT_SETTINGS`: `elevenlabs.py` :10-15.
- Output format `mp3_44100_128`; pronunciation dictionaries sent as `pronunciation_dictionary_locators`: `ElevenLabs.synthesize()` :92.
- Timeouts: read 480 s for synthesis, 120 s otherwise :44. No automatic retry (:66).

### 1.6 Public functions

`voices.py`

| Function | Line | One line |
|----------|------|----------|
| `aggregate(job_rows, output_rows)` | 27 | Usage per voice from ready jobs and voice outputs |
| `release_refusal(row)` | 56 | Why a voice cannot be released, or None |
| `new_page_state()` | 66 | Empty page record |
| `set_step(state, step)` | 70 | Set the page step, refuse an unknown one |
| `sub_request_id(request_id, i)` | 76 | One UUID per voice of a multi-voice action |
| `check_cap(voice_ids, cap, what)` | 86 | 1..cap voices, no repeat |
| `add_narration(state, narration)` | 96 | Append with its number for that voice |
| `mark_direction_change(state, new_digest)` | 101 | Mark narrations made under another direction |
| `final_body(job, source_script, beats, quote, direction, recorded_from)` | 107 | Voice stage output body from a kept narration |
| `beat_rows(script, timing)` | 125 | Measured narration per beat |
| `search_params(q)` | 146 | Provider query for one library search |
| `my_voices(provider)` | 195 | Every account voice as rows, cached 60 s |
| `search(conn, provider, q)` | 211 | One search (tabs `explore`, `mine`, favourites), cached 120 s |
| `known_voices(last_voice, favourites, mine)` | 247 | Voices narratable without a tryout |
| `register_rows(conn, voice_ids=None)` | 259 | Register rows by voice id |
| `remember(conn, voice, source=None)` | 265 | Upsert one register row |
| `remember_many(conn, rows)` | 275 | Upsert listed library voices in one statement |
| `event(conn, voice_id, what, user, note)` | 286 | One row of `vw2_voice_events` |
| `set_favourite(conn, provider, user, voice_id, on, note)` | 290 | Mark or unmark a favourite |
| `ensure_on_account(conn, provider, voice_id)` | 302 | Voice on the account, saving a library voice if needed |
| `preview_link(conn, provider, voice_id)` | 320 | Sample link of an account voice |
| `account(provider)` | 328 | Plan slots and characters, cached 60 s |
| `release(conn, provider, user, voice_id)` | 339 | Delete the account copy when allowed |
| `restore(conn, provider, user, voice_id)` | 349 | Save a released library voice again |
| `history(conn, voice_id=None)` | 367 | Usage directory from the database |
| `load_doc` / `save_doc` | 383 / 393 | Read / write one voice record |
| `page_state(store, run)` | 397 | `page.json` |
| `direction_of(store, run)` | 401 | `direction.json` or None |
| `script_text(store, outputs)` | 405 | (script doc, script output); refused without an accepted script |
| `record_direction(store, run, outputs, body, user)` | 416 | Record the direction and test passage |
| `tag_in_force(tag, behind)` | 457 | Refusal words for a tag equal to the one in force |
| `set_tweaks(store, run, outputs, voice_id, tweaks)` | 463 | Per-voice tags; refuses `TAG_IN_FORCE` |
| `next_direction_number` / `direction_number` | 481 / 486 | Direction numbering |
| `check_pronunciations(items)` | 498 | Shape check of an older-style list |
| `pronunciation_rules(items)` | 515 | ElevenLabs rules: phoneme (IPA) or alias, longest word first |
| `make_dictionary(name, rules)` | 526 | Create one ElevenLabs dictionary, return its locator |
| `pronunciations_of` / `dictionaries_for` | 532 / 536 | Record / locators for a narration |
| `set_pronunciations(store, user, run, items, quote)` | 541 | Older whole-list record (see `RETIRED_LIST` :572) |
| `last_client_list(store, runs)` | 561 | Newest list among the client's other runs |
| `word_pattern` / `places` / `check_word` | 577 / 582 / 586 | Word as written in the script; count; validation |
| `try_text(text, word, say_as, alone, direction)` | 603 | What the voice reads for one try |
| `words_doc` / `words_view` | 623 / 637 | Record with states filled / view for page and chat |
| `other_form(text, word, taken)` | 648 | Same word with first letter in the other case |
| `words_digest` / `narration_behind` | 656 / 662 | Identity of approved words / is a narration behind |
| `sentence_of(text, word)` | 720 | First sentence holding the word |
| `suggest_spellings(store, outputs, word)` | 726 | Hindi and Tamil spellings to start from |
| `try_preview(...)` | 734 | Characters a try would send, and a kept job if any |
| `token_times(timing, text)` | 747 | Start/end of every script word, or [] |
| `try_word(...)` | 756 | Hear one word, paid like a tryout |
| `finalise_word(...)` | 796 | Make a word's pronunciation final, rebuild the dictionary |
| `remove_word(...)` | 816 | Take a correction away |
| `ensure_client_words(...)` | 832 | Copy the client's final words in once |
| `direction_for(store, run, voice_id)` | 853 | Base list plus that voice's tweaks |
| `refuse_after_final(outputs)` | 865 | `VOICE_FINAL` once the stage has its output |
| `narrate(...)` | 872 | One full narration |
| `heard_settings` / `v4_settings` | 899 / 907 | Settings of the latest audition / validated defaults |
| `tryout(...)` | 914 | Up to six auditions on the test passage |
| `narrate_many(...)` | 940 | Up to three narrations |
| `finalise(...)` | 959 | Record the voice stage output |
| `voice_do_next(state, direction, words)` | 980 | The one next thing in the stage |
| `page_summary(store, run)` | 1007 | Counts and `do_next` |

`voice_direction.py` (pure)

| Function | Line | One line |
|----------|------|----------|
| `bracketed(tag)` | 25 | Add square brackets when left out |
| `sentences_of(text)` | 33 | `[{passage_id, sentence, start, end, text, first_words}]` |
| `validate(doc, text)` | 73 | Problems with `{register, items}` |
| `apply(text, items, register, tweaks)` | 102 | (tagged text, spans of inserted tags) |
| `already_read_as(text, items, register, tweaks)` | 132 | First tweak that changes nothing |
| `tag_at(text, items, register, tweaks, key)` | 151 | Tag a sentence is read with |
| `untag(tagged, spans)` | 163 | Remove tag spans |
| `strip(alignment, tagged, spans, text)` | 172 | Alignment returned to the accepted script |
| `digest(items, register)` | 189 | Identity of a direction |
| `words_of(text)` | 201 | Numbered words with character ranges |
| `passage_text(text, first_word, last_word)` | 206 | Text of a passage |
| `validate_passages(passages, text)` | 211 | Problems with test passages |
| `directed_passage(...)` | 243 | Test passage with register and tags |

Forbidden tags: reactions, pauses, accents (`REACTIONS`, `PAUSES`, `ACCENTS` :15-17, `_forbidden()` :52). Tag form `TAG` :13, at most 60 characters.

`voice_timing.py`: `spans()` :15 (paragraph spans of the script), `inspect_audio()` :25 (duration and format of the audio file), `decode_response()` :41 (audio bytes and alignment out of the provider's answer), `validate_alignment()` :50 (alignment matches the text, times in order), `clamp_words()` :68 (last characters held inside the decoded audio), `check_words()` :86 (the one rule for timing words, for producer and readers), `timing_evidence()` :100 (the timing file).

`elevenlabs.py`: `identifier()` :18 (a safe provider id or a refusal), `validate_settings()` :24 (exactly the model's settings, in range), `ElevenLabs.request()` :39 (one HTTP call, errors as codes), `.models()` :71 (model list, cached 600 s), `.public_voice()` :82 (a voice as the pages read it), `.voice()` :89 (one account voice), `.synthesize()` :92 (speech, with letter times when asked), `discover()` :104 (catalog search, 30 a page), `add_library_voice()` :138 (save a library voice to the account, never twice).

`spelling_hints.py`: `clean()` :20 (at most two spellings per script, Hindi first), `build()` :34 (the request to the model), `suggest()` :44 (the word in Hindi and Tamil script, or one plain problem line).

---

## 2. Languages

Files: `language.py`, `server/procedures/language.json`.

### 2.1 Steps in order

A language version is a run of its own (`PROCEDURE = 'language'` :106); its stages are `language`, then `delivery` taken from the film procedure (`server/procedures/language.json` `take` :22).

| # | Step | Code |
|---|------|------|
| 1 | Convert: new run linked to the source film (`film.language_of`) | `convert()` :131, `convertible()` :115 |
| 2 | Start: on-screen text choice and voice | `start()` :181 |
| 3 | Spoken sample (paid): measures the voice's speed in characters a second | `sample_request()` :237, `queue_sample()` :264, `take_sample()` :273 |
| 4 | The list to translate, each sentence with a length limit | `items()` :325, `listing()` :378, `limit_of()` :367 |
| 5 | Words recorded and checked | `put_words()` :457, `check()` :430 |
| 6 | Approval 1: the words | `approve()` :483 |
| 7 | Narration spoken (paid), measured, fitted | `narration_request()` :592, `queue_narration()` :601, `take_narration()` :632, `fit()` :611, `fitted()` :652 |
| 8 | Sentences that do not fit: shorter wording for two rounds, then accept late start or the operator's own line | `fit_words()` :665, `accept()` :683; `ROUNDS = 3` :42 |
| 9 | Language film: the proof film's render plan with the fitted voice | `queue_film()` :714, `lay()` :696 |
| 10 | Approval 2: watched and listened (both words required) | `approve_film()` :774 |
| 11 | Record: language stage output, named `assembly.mp4` | `record()` :785 |
| 12 | Editor's package reads it as a film | `as_film()` :818, `for_package()` :823 |

- `make()` :743 does the next server step: narration if state `speak`, film if `film`, refusal `LANGUAGE_FIT` if `fit`.
- `refresh()` :291 takes finished sample, narration and film jobs into the record.
- `standing()` :895 gives the next step for `vw next`.
- A language run can be dropped at any point with the operator's words: `drop()` :161.

### 2.2 Decisions shown to the operator

| Decision | Values | Code |
|----------|--------|------|
| Language | 14 in `LANGUAGES` :31; right-to-left ones refused (`RTL` :34) | `language_of()` :83 |
| On-screen text | `same` or `language`; only `same` is accepted (`TEXT_READY` :44) | `start()` :188-196 |
| Voice | `own` (source film's voice) or a voice id | `start()` :199-216 |
| A second version of the same language | `--again` | `convert()` :151 |
| Approval of the words | own words | `approve()` :483 |
| Accept late start, or a shorter line | own words | `accept()` :683 |
| Approval of the film | words must contain "watch" and "listen" | `approve_film()` :777 |
| Drop | own words | `drop()` :161 |

### 2.3 Record and statuses

One file: `<run id>/languages/session.json` (`_key()` :65): `{contract: 'vw2-languages-session-v1', languages: {code: entry}, projects: {sha: text nodes}, updated_at}` (`new_session()` :61).

Entry (`start()` :222): `{code, name, script, on_screen, voice{voice_id, name, own, settings, verified}, lines{id: {text, english, by, at, quote?, user?, after_approval?}}, started, sample{job_id, text, characters, at, audio_key, seconds, failed?}, speed, approval{quote, by, by_name, at, english{narration, overlays, labels}}, narration{job_id, digest, characters, texts, spans, rounds, at, times, fit[], audio_key, seconds, failed?}, accepted{digest, lines, quote, by, at}, film{job_id, digest, narration, base, status, at, error, result}, film_approval{quote, by, by_name, at, film_sha256}, recorded{output, film_sha256}}`.

Item kinds and ids (`items()` :325): `sentence` `S001`; `overlay` `O01.h` / `O01.1`; `label` `<shot>#k` (stays-in-English `<shot>#xk` with `stays: STAYS`); `note` `N1`. `keep: true` for a text of only numbers, signs and units (`kept()` :319).

States of a language (`view()` :527, `after_words()` :507):

| State | Meaning |
|-------|---------|
| `sample` | speed not measured yet |
| `out of date` | the English film changed since approval 1 (`out_of_date()` :477) |
| `translate` | check has problems |
| `approve` | words complete, not approved |
| `speak` | narration to be asked (or failed) |
| `speaking` | narration job running |
| `fit` | late sentences not accepted |
| `film` | film to be made, failed, or base film changed |
| `rendering` | film job not ready |
| `watch` | film ready, waits for approval 2 |
| `done` | approved as it stands |

- Fit row: `{id, source[t0,t1], spoken_s, speed, start_s, end_s, late_s, over_s, too_long, ok}`; constants `AIR, MAX_SPEED, LATE = 0.15, 1.08, 0.3` :40; `GROUP = 4` sentences a request :41.
- Checks: problems stop approval 1, marks do not: `_fault()` :403. Problems: no translation, English changed, numbers differ, a sign or unit gone (on-screen lines only), not in the language's script, the English sentence itself. Marks: over its limit; no letters of the language. The operator's own wording is not checked for numbers, signs, units or script (:409).
- Recorded output: stage `language`, files `assembly.mp4`, `narration.wav`, `Subtitles.srt`, `Timing.csv`; summary carries `language{code, name, on_screen}` and `source{..., film_sha256}`: `record()` :800-813.
- Run link: `film.language_of = {run_id, code, language, name}`; dropped: `film.dropped = {quote, by, at}`: `convert()` :154, `drop()` :176.

### 2.4 Jobs

| Job | `stage` | `provider` | Request | Made by |
|-----|---------|-----------|---------|---------|
| Sample | `language` | `elevenlabs` | `kind: 'language-sample'`, `timing_mode: 'generation'`, `digest` | `_queue()` :251 via `queue_sample()` :264 |
| Narration | `language` | `elevenlabs` | `kind: 'language-narration'`, `pieces[{offset, characters}]`, `digest` | `queue_narration()` :601 |
| Film | `language` | `render` | `kind: 'render', film: 'language', plan_key, out_key` | `queue_film()` :735 |

- The same request (by digest) with a status in `LIVE` (:45) is not made again: `_queue()` :255.
- `drop()` fails the run's queued jobs :174.

### 2.5 Outside services

- ElevenLabs, setting `ELEVENLABS_API_KEY`: model list read in `start()` :206 (`provider.models()`); speech by the voice worker (not in this file set).
- Render worker (local ffmpeg), not in this file set.

### 2.6 Public functions (`language.py`)

| Function | Line | One line |
|----------|------|----------|
| `new_session()` / `session_of()` / `save_session()` | 61 / 69 / 75 | The record |
| `language_of(said)` | 83 | `{code, name, script}` or refusal |
| `finished(outputs)` / `need_finished(outputs)` | 95 / 99 | Is the proof film recorded |
| `source_of(run)` | 110 | The link when the run is a language version |
| `convertible(source, outputs, store)` | 115 | Base film, or the refusal with its reason |
| `convert(conn, store, user, code, said, again, ...)` | 131 | Make the language run |
| `drop(conn, user, run, quote)` | 161 | End an unwanted language run |
| `start(session, items_, own, said, voice, provider, voice_of, user, text)` | 181 | Start or continue a language |
| `sample_lines(items_)` | 226 | First sentences to translate for the sample |
| `sample_request(entry, text, source_script, dictionaries)` | 237 | The sample's request; 80 to 1000 characters |
| `queue_sample(conn, run, entry, request)` | 264 | Hand the sample to the voice worker once |
| `take_sample(entry, job, timing)` | 273 | Speed from the sample's letter times |
| `refresh(conn, store, run, session)` | 291 | Take in finished jobs |
| `kept(text)` | 319 | Text of only numbers, signs, units |
| `items(film, events, sentences, overlay_session, graphics)` | 325 | Every line to word again |
| `digests(items_)` | 360 | What approval 1 stands on, by part |
| `limit_of(entry, item)` | 367 | A sentence's limit in characters |
| `need_speed(entry, items_)` | 372 | Refuse before the speed is measured |
| `listing(entry, items_, limit)` | 378 | The list in parts under `PART_BYTES` |
| `numbers(text)` | 397 | Numbers of a text, native digits read as 0-9 |
| `check(entry, items_)` | 430 | `{problems, marks, total, translated}` |
| `put_words(entry, items_, lines, quote, user)` | 457 | Record lines; a quote makes them the operator's |
| `out_of_date(entry, items_)` | 477 | Parts of the English film that changed |
| `approve(entry, items_, quote, user)` | 483 | Approval 1 |
| `after_words(entry, items_, base)` | 507 | State after approval |
| `view(entry, items_, base)` | 523 | State and the one next step, in words |
| `words_now(entry, items_)` | 573 | `{sentence id: words}` |
| `spoken(entry, items_)` | 578 | (text, pieces, spans) |
| `narration_request(...)` | 592 | The narration's request |
| `queue_narration(...)` | 601 | Hand it to the voice worker once per wording |
| `fit(items_, times)` | 611 | Each sentence against its slot |
| `take_narration(entry, job, timing)` | 632 | Sentence times from the recording |
| `fitted(entry, items_)` | 652 | Put the fit into the record once |
| `late_rows(entry)` | 661 | Rows that are not `ok` |
| `fit_words(entry, items_)` | 665 | What to do about them, in words |
| `accept(entry, quote, user)` | 683 | Late sentences stay |
| `lay(rows, fps, total)` | 696 | Fitted sentences as render pieces |
| `queue_film(conn, store, run, entry, base)` | 714 | Queue the language film |
| `make(conn, store, run, entry, items_, own, base)` | 743 | Next server step |
| `film_waits` / `film_done` | 764 / 769 | Ready and waiting / approved as it stands |
| `approve_film(entry, quote, user)` | 774 | Approval 2 |
| `record(conn, store, user, run, entry, items_, source_outputs, base)` | 785 | Language stage output |
| `as_film(outputs)` | 818 | Outputs with the language stage also as `assembly` |
| `for_package(conn, store, run, outputs, packaged)` | 823 | What the package is made from; `SOURCE_CHANGED` refusals |
| `drawings(store, run, outputs, cache)` | 841 | The film's graphic shots (motion graphics (HyperFrames) projects, and the older SVG route) with their text pieces |
| `lines_of(entry, items_)` | 864 | Sentences only when on-screen text is `same` |
| `base_of(store, run, outputs)` | 869 | Base film and its plan key |
| `opened(conn, store, run)` | 882 | (link, source run, source outputs, base); `LANGUAGE_MOVED` on a film's own run |
| `standing(conn, store, run)` | 895 | Next step for `vw next` |
| `film_now(store, run, outputs, session)` | 907 | (lines of the film now, the film's own voice) |

---

## 3. Text overlays

Files: `overlays.py` (pure check), `overlay_stage.py` (the step), `overlay_jobs.py` (worker), `overlay_template.py` (HyperFrames page), `overlay_titles.py` (editable titles), `overlay_fonts.py`, `font_sample.py`, `icon_sample.py`, `server/procedures/overlay-guide.md` (advice for the assistant).

### 3.1 Steps in order

| # | Step | Code |
|---|------|------|
| 1 | Start card: kinds and look, defaults ticked | `overlay_stage.py` `start_card()` :99 |
| 2 | Answer: `defaults`, `change`, `none` | `overlay_stage.py` `answer()` :119; `ANSWERS` :20 |
| 3 | The assistant's list, checked whole | `overlay_stage.py` `propose()` :205 → `overlays.py` `check()` :276 |
| 4 | A still of each new overlay on the shot's own frame | `overlay_stage.py` `after()` :588, `requests()` :419; worker `overlay_jobs.py` `still()` :78 |
| 5 | Review by card, one waiting overlay at a time, film order | `overlay_stage.py` `card()` :304, `card_answer()` :344 |
| 6 | When no overlay waits: transparent clips of the approved ones | `overlay_stage.py` `after()` :592; worker `overlay_jobs.py` `clip()` :55 |
| 7 | The editor's package waits behind the gate | `overlay_stage.py` `gate()` :181, `open_points()` :153 |
| 8 | Package: clips under `Media/Overlays/`, `Overlays.csv`, editable titles file | `overlay_stage.py` `package_rows()` :599, `overlays_csv()` :615; `overlay_titles.py` `package_files()` :155 |
| 9 | Proof film: clips laid over the film | `overlay_stage.py` `film_rows()` :634; `overlay_jobs.py` `lay()` :148 |

- The step needs every gap of visuals recorded: `overlay_stage.py` `context()` :539.
- The advice the assistant gets carries the film's shots and numbered words, and what is refused: `film_part()` :502, `rules_part()` :529.
- A changed look resets every non-removed overlay to `proposed` with no clip: `answer()` :142-145.
- The client's look is kept for their next film at `clients/<client id>/overlay-look.json`: `answer()` :149, `kept_look()` :47.

### 3.2 Decisions shown to the operator

| Decision | Values | Code |
|----------|--------|------|
| Start card answer | `defaults`, `change`, `none` | `overlay_stage.py` `ANSWERS` :20 |
| Kinds | `callout, number, list, title, name` | `overlays.py` `KINDS` :12 |
| Card | `dark, cream, bare, bar`, or own settings | `overlays.py` `CARDS` :20, `CARD_KEYS` :24, `_card()` :98 |
| Motion | `wipe, fade, rise, slide, cut` | `MOTIONS` :13 |
| Size | `small, medium, large, extra large, huge` | `SIZES` :14 |
| Weight | `regular, bold` | `WEIGHTS` :15 |
| Font | only the application's fonts that hold the film's scripts | `overlay_stage.py` `start_card()` :107, `fonts_for()` :291 |
| Heading case | `title, title all, sentence, caps, as written`; suggestion `title` | `overlays.py` `HEADING_CASES` :37; `overlay_stage.py` `SUGGESTED_CASE` :62 |
| Per overlay | Approve, Change, Remove, Approve all the rest | `card()` :340; `CHOICES` :287 |
| Change card | Place, Size, Font, Something else | `card()` :332; `FIRST_PLACES` :288 |
| Closing question | "Would you like to propose anything additional?" | `CLOSING` :284 |

Place: one of nine names (`PLACES` :17) or a spot `{x, y}` 0-100; `shift` `{x, y}` -100..100. Usual place per kind: `USUAL_PLACE` :18.

### 3.3 Record and statuses

`<run id>/visuals/overlays/session.json` (`overlay_stage.py` `key()` :23, `session_of()` :27):
`{contract: 'vw2-overlays-session-v1', start: {answer, kinds, look, at}|None, proposed: bool, rows: [...], updated_at}`.

Row (`_fresh_row()` :201): `{id 'O01', state, given (as written), row (as checked), still {key}|None, clip {key, bytes, sha256, frames}|None, failed?, busy?}`.

| `state` | Meaning |
|---------|---------|
| `proposed` | waits for the operator |
| `approved` | approved; clip made once no overlay waits |
| `removed` | removed; clip cleared |

Checked row (`overlays.py` `_row()` :261): `{kind, lines, card{ground, opacity, text, accent, corner, border, second_ground?, second_text?}, motion, size, weight, font, heading_case, place, start_frame, end_frame, facts[], heading?, shift?, stress?, icon?, why?, item_frames?}`.

- Row fields allowed: `ROW_KEYS` :28. Look fields allowed: `LOOK_KEYS` :27. Defaults: `LOOK` :26.
- Moment: `start_s`+`end_s` kept exactly; else from `word` / `item_words` with reading time `max(1.5, 1.0 + 0.4 × words)` s; may start up to 2 s before its word to stay in its shot: `_moment()` :166, `_reading_frames()` :148, constants :30.
- Facts are text only, never a refusal: `_crossed()` :156.
- Documentary or explainer: an overlay reaching into a kept part (subtitles band, logo corners) is refused with the places that keep clear: `_row()` :264-272 (uses `reserved` and `overlay_titles.layout`).
- A row written exactly as before keeps its number, approval and clip: `propose()` :222.
- Package row: `{id, file 'Media/Overlays/O01.mov', key, sha256, bytes, frames, record_in_frame, record_out_frame, track, kind, text, card, motion, place}`: `package_rows()` :609. Overlapping overlays go on the next track.
- `package_digest()` :628: what the package and proof film compare.

### 3.4 Jobs

All rows of `vw2_jobs` with `stage='visuals'`, `provider='motion'`, `unit=<overlay id>`: `overlay_stage.py` `queue()` :564.

| `request.kind` | Makes | Output key |
|----------------|-------|-----------|
| `overlay-still` | JPEG: overlay on the shot's frame (with the kept-parts guide where it applies) | `<run>/visuals/overlays/O01-<digest12>.jpg` |
| `overlay-clip` | transparent `.mov` | `<run>/visuals/overlays/O01-<digest12>.mov` |

- The full request is stored at `.../requests/<id>-<kind>-<digest12>.json`; the job row carries `{kind, request_key, overlay, digest}` :571-574.
- A request with the same overlay, kind and digest that did not fail is not asked twice :569.
- Results are taken in only for the overlay as written now (digest match): `collect()` :447, `_digest()` :415.
- Worker entry: `overlay_jobs.py` `process()` :115; cost `{provider: 'motion', inr: 0}`.
- A clip is passed on only when frames, size and transparency are right: `clip_faults()` :48.
- The package's gate reads finished results first: `take_in()` :472.

### 3.5 Outside services

None paid. Local tools:

| Tool | Setting | Used by |
|------|---------|---------|
| HyperFrames CLI | `MOTION_CLI`, `MOTION_HOME`, `MOTION_GSAP`, `MOTION_TIMEOUT` | `overlay_jobs.py` `project()` :31 → `motion.prepare`, `motion.snapshot`, `motion.render_mov` |
| ffmpeg / ffprobe | `FFMPEG_EXECUTABLE`, `FFPROBE_EXECUTABLE` | `overlay_jobs.py` `probe()` :41, `compose()` :71, `frame_of()` :99, `lay()` :148 |
| Headless Chromium (Playwright) | none | `font_sample.py` `render()` :154 (font picture, font sample, icon sample) |

### 3.6 Public functions

`overlays.py`: `heading_text(text, case)` :51 (a heading as drawn), `heading(row)` :84, `look_of(given, film)` :142 (the look as templates read it), `check(doc, film)` :276 (the one check; returns `{look, rows, problems}`).

`overlay_stage.py`

| Function | Line | One line |
|----------|------|----------|
| `key` / `session_of` / `save_session` | 23 / 27 / 37 | The record |
| `kept_look(store, client_id)` | 47 | The client's look from their last film |
| `heading_colour(film, kept, look)` | 89 | Heading colour and where it comes from |
| `start_card(film, kept)` | 99 | The one start card |
| `answer(store, run, session, body, film)` | 119 | Record the start card's answer |
| `open_points(session)` | 153 | What the package still waits for |
| `first_line(store, run)` | 175 | What `vw next` says while the step is open |
| `gate(session)` | 181 | Refuse the package while points are open |
| `film_of(events, words, fps, frames, font, scripts)` | 189 | The film as `overlays.check` reads it |
| `propose(store, run, session, doc, film)` | 205 | Record the assistant's list |
| `decide(store, run, session, rid, what, film, given)` | 235 | approve / remove / change one overlay |
| `approve_all(store, run, session)` | 259 | Approve every waiting overlay |
| `listing(session, film)` | 269 | One line of facts per overlay |
| `fonts_for(row, film)` | 291 | Fonts an overlay can be set in |
| `card(session, film, page, busy, then)` | 304 | The next review card |
| `card_answer(...)` | 344 | The operator's answer on a card |
| `font_picture(store, run, session, rid, film, render)` | 369 | The font picture, drawn once and kept |
| `accent_of(words)` | 399 | The film's accent colour, else `ACCENT` :396 |
| `base_of(events, keys, frame)` | 404 | The shot's file and second under a still |
| `requests(run, session, ids, what, page, events, keys)` | 419 | One worker request per overlay |
| `stills_due` / `clips_due` | 434 / 438 | Ids lacking a still / a clip |
| `collect(session, page, jobs)` | 447 | Worker results into the record |
| `waiting(session, page, jobs)` | 465 | Overlays the worker is busy with |
| `take_in(conn, store, run, outputs, session)` | 472 | Results taken in before the package decides; never raises |
| `drawn_ids(store, run, outputs)` | 493 | Names of the film's shots with `visual_type` `'drawn'` |
| `film_part(film, events, drawn)` | 502 | Shots and numbered words for the advice |
| `rules_part(category)` | 529 | What is refused, for the advice |
| `context(store, run, outputs)` | 539 | (film, page, events, keys) |
| `jobs_of(conn, run)` | 559 | The run's overlay jobs |
| `queue(conn, store, run, reqs, jobs)` | 564 | Queue requests, never twice |
| `report(...)` | 579 | The step as the operator's side reads it |
| `after(...)` | 588 | After a proposal or decision: stills, then clips |
| `package_rows` / `overlays_csv` / `package_digest` / `film_rows` | 599 / 615 / 628 / 634 | Package and proof-film views |

`overlay_jobs.py`: `FFMPEG()` :18 (the ffmpeg setting), `faces(font, scripts)` :22 (font files plus Noto Sans fallback), `project(folder, row, page, ...)` :31 (the overlay's project folder, written afresh), `probe(path)` :41 (what a made clip is), `clip_faults(seen, frames, width, height)` :48 (the three checks of a made clip), `clip(...)` :55 (the transparent clip, stored), `compose(...)` :71 (the overlay laid on a frame of the film), `still(...)` :78 (the picture the operator approves), `frame_of(...)` :99 (the picture under a still, as bytes), `process(store, request, folder, ...)` :115 (one queued request, made), `lay_args(...)` :136 (ffmpeg arguments to lay clips over the film), `lay(film, overlays, out, fps)` :148 (the proof film with its overlays).

`overlay_template.py`: `height_px(row, page)` :52, `still_at(row, fps)` :57 (seconds at which everything is in), `page(row, film)` :65 (the `index.html`). Constants: `SHARE` :12, `FACTOR` :14, `EDGE, TOP, BOTTOM = 5, 6.5, 21` :16, `ENTRY_S, EXIT_S` :17.

`overlay_titles.py`: `measure(...)` :32 (width of one line in pixels), `layout(row, page)` :47 (lines and the overlay's box in pixels), `lines_of` :102 (an overlay's lines as drawn), `approved(session)` :106 (the approved overlays), `fcpxml(code, session, page, frames)` :121 (the titles file; titles shown together on separate lanes), `page_of(run, timeline)` :150 (the film's page from its timeline), `package_files(code, session, page, frames)` :155 (the files and the OPEN-EDIT section; never refuses a package). Texts `ASSISTANT_LINE` :14, `NOTE` :18, `FAILED` :28.

`overlay_fonts.py`: `page(names, scripts, text, card)` :13 (HTML of the font picture), `picture(...)` :29 (PNG bytes or None).

`font_sample.py`: `drawn_shots(plan)` :37 (the plan's shots with `visual_type` `'drawn'`), `drawn_labels(plan)` :41 (their labels in plan order), `shorten()` :52 (cut at a word with an ellipsis), `label_for()` :61 (the film's first label in a language), `rows(offer, scripts, labels)` :74 (one row per offered font), `colours_of(words)` :104 (background and text from the film record), `page(rows_, bg, fg)` :125 (the HTML Chromium draws), `render(html)` :154 (the picture, by headless Chromium), `sample(offer, scripts, plan, colours_words, render)` :172 (the sample or why not; never raises).

`icon_sample.py`: `page(colours)` :28, `sample(colours)` :35 (three icon styles `line, filled, illustrated`; PNG or None).

---

## 4. Mascot

Files: `mascot.py` (the client's library), `mascot_stage.py` (the step of the film), `mascot_new.py` (a new clip), `server/procedures/mascot-guide.md` (advice for the assistant).

### 4.1 Steps in order

Library (belongs to the client, not a film):

| # | Step | Code |
|---|------|------|
| 1 | Add the mascot: name, fixed description (`lock`), 1 to 3 pictures | `mascot.py` `add_mascot()` :89 |
| 2 | Add a clip on green: 6 s, 16:9, plain green; a check picture on dark and light is made | `mascot.py` `add_clip()` :207, `clip_faults()` :111, `check_picture()` :198 |
| 3 | The operator approves or rejects the clip, with words | `mascot.py` `decide_clip()` :253 |
| 4 | Mark never-use | `mascot.py` `never_use()` :264 |

Film step (after the text overlays, before the editor's package):

| # | Step | Code |
|---|------|------|
| 1 | Start question: `yes` / `none` (asked for every client) | `mascot_stage.py` `answer()` :40; `ANSWERS` :12 |
| 2 | The assistant's list of moments, checked | `propose()` :206 → `check()` :174 |
| 3 | A still per moment (mascot on the shot's frame) | `after()` :490, `requests()` :347 |
| 4 | The operator's word per moment: approve / remove / change | `decide()` :238 |
| 5 | When none waits: transparent clips of approved moments | `after()` :499 |
| 6 | Package gate, package rows under `Media/Mascot/`, proof film | `gate()` :67, `package_rows()` :512, `film_rows()` :538 |

New clip for a moment (`row.new`):

| Way | Steps | Code |
|-----|-------|------|
| `pictures` | end-pose picture (paid) → operator approves the pose → six-second video (paid) → clip joins the library as `pending` → operator approves in the library → moment takes it | `mascot_new.py` `ask_pose()` :297, `pose_approved()` :117, `ask_video()` :312, `collect_videos()` :182, `adopt()` :208 |
| `edit` | video edit of a library clip (paid) → library → approval → moment takes it | `ask_video()` :312, `video_snapshot()` :41 |

- A paid request over the film's cost limit waits and is sent when the owner raises the limit: `mascot_new.py` `wait()` :90, `go_waiting()` :331.
- When the cut changes, a moment tied to a word moves with it and is shown again: `mascot_stage.py` `refresh()` :281.

### 4.2 Decisions shown to the operator

| Decision | Values | Code |
|----------|--------|------|
| Clip in the library | approve / reject with words; never-use with reason | `mascot.py` `decide_clip()` :253, `never_use()` :264 |
| Does this film have a mascot | `yes`, `none` | `mascot_stage.py` `ANSWERS` :12 |
| Each moment | approve, remove, change | `decide()` :238 |
| End-pose picture | approve with words, or ask again with other words | `mascot_new.py` `pose_approved()` :117 |
| The paid video | sent only on the operator's word | `ask_video()` :312 |

Facts stated, never refused: opening shot, on a graphic, runs over a cut, a title at this time, an overlay at the same place, clip used twice, gap under 2 s: `mascot_stage.py` `_facts()` :148; `GAP_S = 2.0` :14.

### 4.3 Records and statuses

Library: `clients/<client id>/mascot/library.json` (`mascot.py` `_key()` :23): `{contract: 'vw2-mascot-library-v1', name, lock, pictures[{key, mime_type, sha256}], tolerance[sim, blend], clips[], updated_at}` (`add_mascot()` :101).

Clip: `{name, slug, best_for, status, green '0xRRGGBB', box[x,y,w,h], source?, key, check_key, sha256, bytes, added_at, words?, decided_at?, never_use?}` (`add_clip()` :235).

| Clip `status` | Meaning |
|---------------|---------|
| `pending` | added, waits for the operator |
| `approved` | offered to films unless `never_use` (`usable()` :84) |
| `rejected` | kept out; its name may be reused |

Film step: `<run id>/visuals/mascot/session.json` (`mascot_stage.py` `key()` :20): `{contract: 'vw2-mascot-session-v1', start{answer, at}, proposed, rows[]}`.

Row: `{id 'M01', state proposed|approved|removed, given, row, still, clip, failed?, busy?, making?}`. Checked row (`_row()` :145): `{start_frame, end_frame, place, height, clip, new{action, way, from?}, why, facts[]}`. Row fields allowed: `ROW_KEYS` :17. Defaults `PLACE, HEIGHT = 'bottom left', 0.25` :14; `seconds` 1 to 6; `height` 0.1 to 0.6. Top corners refused in a documentary or explainer: `LOGO_PLACES` :15.

`making` on a moment (`mascot_new.py` docstring :6): `{way, pose{words, job, key, state, error?, words_of_approval?}, video{words, job, name, best_for, state, error?}, waiting{what, words, name?, best_for?, why}}`.

| `pose.state` | `asked` → `ready` / `failed` → `approved` |
|---|---|
| `video.state` | `asked` → `made` (in the library, waits) → `approved` / `rejected`; or `failed` |

One line of what a new clip waits for: `mascot_new.py` `status()` :226.

### 4.4 Jobs

| Job | `stage` | `provider` | `request.kind` | Made by | Cost |
|-----|---------|-----------|----------------|---------|------|
| Moment still | `visuals` | `motion` | `mascot-still` | `mascot_stage.py` `queue()` :465 | free |
| Moment clip | `visuals` | `motion` | `mascot-clip` | `mascot_stage.py` `queue()` :465 | free |
| End-pose picture | `visuals` | `mascot` | `mascot-pose` | `mascot_new.py` `_queue()` :287 via `ask_pose()` :309 | paid |
| Six-second video | `visuals` | `video` | `take` with `mascot: true` | `mascot_new.py` `ask_video()` :326 | paid |

- Free requests are made at most `TRIES = 3` times for a moment as written: `mascot_stage.py` `queue()` :471, `TRIES` :442.
- Worker for free jobs: `mascot_stage.py` `process()` :367 → `mascot.py` `keyed()` :300 / `still()` :283. Worker for the pose: `mascot_new.py` `process_pose()` :260.
- A running job far older than a worker would take is failed in words: `_stopped()` :154 (15 min pose, 30 min video).
- Results taken in: `mascot_new.py` `sync()` :344.
- Every library write waits on a per-client lock: `mascot.py` `lock()` :45.

### 4.5 Outside services

| Service | Setting | Where |
|---------|---------|-------|
| OpenAI images edit (`/images/edits`), model `visuals_stage.IMAGE_MODELS['edit']`, size `1536x864`, quality `high` | the key used by `visual_workers._openai` (not in this file set) | `mascot_new.py` `process_pose()` :269, `pose_request()` :31 |
| Google Gemini Omni video, model `gemini-omni-1.2-flash`, 720p, 6 s, 16:9 | the video take worker's key (not in this file set) | `mascot_new.py` `MODEL, SIZE` :13, `video_snapshot()` :41 |
| ffmpeg / ffprobe (local): chromakey, despill, ProRes 4444 | `FFMPEG_EXECUTABLE`, `FFPROBE_EXECUTABLE` | `mascot.py` `key_filter()` :147, `key_args()` :182, `probe()` :133 |

Both paid calls check the film's cost limit first: `VS.check_cap` in `ask_pose()` :304 and `ask_video()` :321. Price of the video: `price()` :255.

### 4.6 Public functions

`mascot.py`

| Function | Line | One line |
|----------|------|----------|
| `slug(name)` | 27 | A name as a file-safe slug |
| `library(store, client_id)` | 31 | The client's mascot with its clips, or None |
| `lock(conn, client_id)` | 45 | Every write of a client's library waits here |
| `served(run, key)` | 51 | May this file be downloaded by the film's operator |
| `uploaded(store, run, key)` | 75 | Bytes of an uploaded file, only from `<run>/mascot-upload/` |
| `usable(lib)` | 84 | Clips a film may be offered |
| `add_mascot(...)` | 89 | Create the client's mascot |
| `clip_faults(seen)` | 111 | Why a file cannot be a mascot clip |
| `probe(path)` | 133 | Length, size and corner colours of a clip |
| `key_filter(green, tolerance)` | 147 | The ffmpeg filter that removes the green |
| `union_box(found)` | 151 | The box that holds the character on every frame |
| `box_of(src, green, tolerance)` | 160 | The character's box over the whole clip |
| `spot(box, page, place, height)` | 172 | Where the character sits in the film's frame |
| `key_args(...)` | 182 | ffmpeg arguments for the transparent clip |
| `still_args(...)` | 190 | ffmpeg arguments for a moment's picture |
| `check_picture(...)` | 198 | Middle frame keyed, on dark and light side by side |
| `add_clip(...)` | 207 | A clip on green joins the library as `pending` |
| `decide_clip(...)` | 253 | The operator's decision on a clip, with words |
| `never_use(...)` | 264 | Mark a clip never-use with its reason |
| `still(...)` | 283 | One moment's picture, stored |
| `keyed(...)` | 300 | The transparent clip of one moment, stored under the film |

Constants `LENGTH_S = 6.0` :18, `TOLERANCE = (0.05, 0.03)` :19.

`mascot_stage.py`

| Function | Line | One line |
|----------|------|----------|
| `key` / `session_of` / `save_session` | 20 / 24 / 34 | The record |
| `answer` | 40 | Record the answer to the start question |
| `open_points(session, lib)` | 54 | What the package still waits for |
| `gate` | 67 | Refuse the package while points are open |
| `fingerprint(session)` | 74 | What the film shows of the mascot; a change puts the proof film out of date |
| `check(doc, film, lib, overlays)` | 174 | The one check of a moment list |
| `propose` | 206 | Record the assistant's list |
| `decide` | 238 | approve / remove / change one moment |
| `refacts` | 272 | Facts of every moment told again after a change |
| `refresh` | 281 | Move moments with a changed cut |
| `shot_kinds(outputs)` | 308 | What each recorded shot is |
| `listing` | 322 | One line of facts per moment |
| `requests` | 347 | One worker request per moment |
| `process` | 367 | One queued mascot request, made (free) |
| `clips_due` / `stills_due` | 391 / 455 | Moments lacking a clip / a picture |
| `collect` | 400 | Worker results into the record |
| `waiting` | 420 | Moments the worker is busy with |
| `take_in` | 426 | Results taken in before the package decides |
| `failed_words` | 445 | Each moment's failure in words |
| `jobs_of` | 460 | The run's mascot jobs |
| `queue` | 465 | Queue requests, never twice, at most `TRIES` |
| `report` | 481 | The step as the operator's side reads it |
| `after` | 490 | After a proposal or decision: stills, then clips |
| `first_line` | 504 | What `vw next` says while the step is open |
| `package_rows` | 512 | Approved moments as the package carries them |
| `with_overlays(mascot_rows, overlay_rows)` | 526 | One list for timeline and package; mascot on the lower tracks |
| `package_digest` | 532 | What the package and proof film compare |
| `film_rows` | 538 | Clips as the proof film lays them, before the overlays |
| `context(store, run, outputs)` | 545 | (film, page, events, keys, overlays, library) |
| `library_part(lib)` | 568 | The mascot as the assistant needs it for the list |

`mascot_new.py`

| Function | Line | One line |
|----------|------|----------|
| `pose_prompt` / `video_prompt` / `edit_prompt` | 17 / 22 / 27 | The three prompts |
| `pose_request` | 31 | The end-pose picture's request |
| `video_snapshot` | 41 | What the take worker sends to the video model |
| `making(session, rid)` | 59 | The moment and its `making` record |
| `pose_free` | 76 | Refuse a pose for an edit or while one is being made |
| `pose_asked` | 85 | Record that a pose was asked |
| `wait` | 90 | Keep a request that would pass the cost limit |
| `waiting(session)` | 96 | Moments with a waiting request |
| `send_waiting` | 100 | Ask again what waited; never raises |
| `pose_approved` | 117 | Record the operator's approval of the pose |
| `video_ready` | 124 | Checks before the paid video |
| `video_asked` | 136 | Record that a video was asked |
| `named(lib, name, best_for)` | 141 | The new clip's name and use, checked |
| `busy(r)` | 161 | A paid picture or video is on its way |
| `collect_poses` | 167 | Picture worker results into the record |
| `collect_videos` | 182 | Finished videos added to the library |
| `adopt` | 208 | A moment takes its approved new clip |
| `status(r)` | 226 | What a new clip waits for, in one line |
| `price()` | 255 | Price of the six-second video |
| `process_pose` | 260 | One end-pose picture, made |
| `ask_pose` | 297 | Queue the paid picture |
| `ask_video` | 312 | Queue the paid video, on the operator's word |
| `go_waiting` | 331 | Called when the owner sets another cost limit |
| `sync` | 344 | Workers' results taken in |

---

## 5. The guide (how an AI video shot is made)

Files: `guide.py`, `guide_spec.py`, `guide_drawing.py`, `guide_worker.py`; Blender script `server/blender/guide_scene.py` (listed, not read).

### 5.1 Steps in order

| # | Step | Code |
|---|------|------|
| 1 | A helper's scene description; shape check, then every check that needs no Blender; refused before anything is rendered or paid | `guide.py` `set_scene()` :316; `guide_spec.py` `problems()` :293, `checks()` :469 |
| 2 | The shot's drawing (through the camera, from above), free | `guide.py` `_draw()` :252; `guide_drawing.py` `description()` :47 |
| 3 | Check frames rendered (first, middle, last) | job `guide-frames`, `set_scene()` :354-356 |
| 4 | A fresh `vw-guide-check` helper's verdict; one verdict per scene | `guide.py` `verdict()` :374 |
| 5 | Pass: first frame (quick job), then layout video (render lane) | `guide.py` `_render()` :195 |
| 5b | Third failed check in a row: the server takes the layout as it is | `guide.py` `go_on()` :126, `held()` :101; `MAX_ROUNDS = 3` :44 |
| 6 | The still (paid): GPT image edit from the first frame, the two drawings, approved pictures each with its job, the place's picture added by the server | `guide.py` `request_still()` :465, `with_places()` :441 |
| 7 | Overlay check picture made with the still (guide edges in red) | `guide_worker.py` `overlay()` :64, `process()` :95-107 |
| 8 | Operator approves the exact file; with `shoot` it is also the word for the paid take | `guide.py` `approve_still()` :569; reject `reject_still()` :639 |
| 9 | The take's words | `guide.py` `set_prompt()` :691, `prompt_problems()` :655 |
| 10 | The take (paid), ordered by the server once words and layout video both exist, or on the operator's word | `guide.py` `order_due()` :615, `shoot()` :735 |
| 11 | Frames of the returned take kept (no check) | `guide_worker.py` `take_frames()` :270 |

- Every write path first calls `VS.need_free` (an open defect holds the shot): e.g. `set_scene()` :319.
- The operator never approves a layout: `DRAWING_RETIRED` :57, `drawing_verdict()` :281 (refuses by name).
- A masked repair of one wrong part of a still: `request_still(..., repair_of, region)` :485; `REPAIR_OPEN` :43.
- One automatic remake of a start still whose check failed: `request_still()` :528-547 (`session['still_retries']`).
- A shot with no people and an asked camera move is sent without the layout video: `MOVE_OPEN`, `MOVE_LINES` :34-37, `effective_prompt()` :681.
- The same take request is never sent twice, except `again` after a provider failure or `same` from a correction: `shoot()` :760-767, `same_of()` :729.

### 5.2 Decisions shown to the operator

| Decision | Values | Code |
|----------|--------|------|
| The still | approve (exact sha256, own words), with or without `shoot`; reject with notes | `approve_still()` :569, `reject_still()` :639 |
| The take's go-ahead when approved "not yet" | own words (`--quote`) | `shoot()` :752 |
| Send the same request once more after a provider failure | `--again` with words | `shoot()` :765 |
| Support check override | `{'support': '<why>'}`, the only override | `set_scene()` :333 |
| Held layout (kept for layouts held before 27 Nov) | `use`, `again`, `change` | `held_answer()` :144 |

What the card before a paid take shows: `ready_card()` :710 (warnings with `before_take`).

### 5.3 Record and statuses

Everything of a shot is under `session['guides'][shot_id]` in `<run id>/visuals/session.json` (`guide.py` docstring :4; `set_scene()` :357):

`{sha256, key, seconds, recipe, process_note, marks, fronts?, checks[], overrides[], frames{job_id, status, frames[{n,key}], strip_key, error?}, verdicts[], rounds_before, rounds_from?, accepted?, change?, drawing{status, sha256, views[], how, changes, notes, at, verdict?}, render{frame1_job_id, frame1_key, frame1_sha256, frame1_error?, job_id, status, guide_key, sha256, bytes, render_seconds, look?, reused?, error?}, stills[], take_prompt{prompt, by, by_name, at}, camera_move, takes[{job_id, same, camera, preparation_id, quote, by, at}], auto_shoot{stamp, at, refused?}, again?, moved_at, by, at}`.

| Field | Statuses |
|-------|----------|
| `frames.status` | `queued`, `ready`, `failed` (`apply_result()` :803) |
| `render.status` | `queued`, `ready`, `failed` (`_render()` :210, `apply_result()` :812) |
| still `status` | `generating` → `candidate` / `failed` → `approved` / `rejected` / `superseded` (`request_still()` :541, `apply_result()` :820, `approve_still()` :586-587) |
| `drawing.status` | `proposed`; `approved` when the server or a held answer takes the layout; `rejected` only from the older way (`_draw()` :269, `go_on()` :136, `rebuild()` :98) |
| verdict | `{round, sha256, pass, looks[{look, pass, where, fix}], notes, by, by_name, at}` (`verdict()` :392) |

Predicates: `accepted(g)` :81, `checked(g)` :86, `rebuild(g)` :94, `held(g)` :101, `finding(g, n)` :108.

Scene description (`guide_spec.py` `problems()` :293): `recipe` (`RECIPES` :32), `process_note` (12+ words), `seconds` (whole, 3 to 15), `camera{position, aim, lens 18-135}`, `sun{direction, from}`, `set[]` (box `min/max` or cylinder; `spin`, `path`, `facing`, `front`, flags `ground`, `hung`, `seat`, `level`, `pole`, `drawn_as`, `turn`), `people[]` (`height`, `at` or `path`, `facing`, `watches`, `pace`, `hands{right, left}`, `seated`), `props[]` (`size`, `at`, `path` or `held[{from, to, by 'PERSON.right', grip?}]`), `action{start, end}`, `changed_from_plan[]`, `marks{band, stripes}`, `beats[]`.

Check rows (`checks()` :469): `{check, level, message, ...}`; level `refuse`, `warn`, `info`.

| `check` | Level | Rule |
|---------|-------|------|
| `support` | refuse (can be overridden) | everything rests on something :483-497 |
| `reach` | refuse / info | hand within `REACH = 0.62` m of the shoulder :500-507 |
| `right_hand` | refuse | the right hand works, on the camera's side :508-519, :547-555 |
| `posture` | refuse / info | no hand behind the shoulders; watched point within `HEAD_TURN = 45` degrees :521-545 |
| `clash` | refuse | nobody passes through anything :558-570 |
| `first_frame` | refuse / warn / info | everybody and every prop in the first frame, or walks in :594-610 |
| `boxes` | refuse | every plan subject has a box :611-614 |
| `speed`, `pace`, `crossing`, `visible_share`, `untried`, `still`, `beat`, `level_edge`, `pole`, `action_fills`, `colours` | warn / info | :571-647 |

What the checks cannot see: `BLIND` :667.

Take request file (`shoot()` :772): `{contract: 'videowizard-guide-take-v1', kind: 'guide', run_id, shot_id, plan_digest, shot_print, attempt, guide{key, sha256, seconds, scene_sha256}, start_image{...}, prompt, effective_prompt, provider, model, aspect_ratio, resolution, duration_seconds, recipe, camera_move?, placement{...}}`.

Storage keys: `<run>/visuals/guides/<scene sha>/` holds `scene.json`, `check-NNNN.png`, `check-strip.jpg`, `frame1.png`, `guide.mp4`, `drawing-<view>[-plain].png`, `overlay-<still id>.jpg` (`set_scene()` :352, `guide_worker.py` `process()` :94-151, `_draw()` :265).

Every step is also written to the record of generations with `HOW = 'guide'` :21 (`generations.add`).

### 5.4 Jobs

All rows of `vw2_jobs` with `stage='visuals'`, `unit=<shot id>` (`guide.py` `_queue()` :180).

| `provider` | `request.kind` | What | Cost | Lane (`guide_worker.py` `tick()` :200) |
|-----------|----------------|------|------|------|
| `guide` | `guide-frames` | check frames + strip, in the video's look | free | quick lane, one at a time |
| `guide` | `guide-frame1` | first frame, EEVEE, `GUIDE_FRAME1_SAMPLES` | free | quick lane, claimed before `guide-frames` |
| `guide` | `guide-render` (`split: true`) | every frame + `guide.mp4` | free | one render at a time, and only when `renders_free(conn, MOTION_CAP)` |
| `guide-still` | `guide-still` | the still (op `edit`), then the overlay | paid | first in each tick |
| `video` | `take` | the take | paid | the video take worker (not in this file set) |

- A queued job of an older scene is failed as `SUPERSEDED`: `SUPERSEDE` :188.
- A video job queued by older code (no `split`) gets a first-frame job once: `BACKFILL` :192, `BACKFILL_LOCK` :197.
- Renders run in chunks of `GUIDE_CHUNK` frames with the job's claim renewed between: `process()` :139-142.
- The result is written to the session under the run's lock: `guide_worker.py` `finish()` :158 → `guide.py` `apply_result()` :794 (ignored when the scene changed).
- The frame folder is deleted whatever happened: `process()` :155.

### 5.5 Outside services

| Service | Setting / constant | Where |
|---------|--------------------|-------|
| Blender (local) | `BLENDER_BIN`, `GUIDE_TIMEOUT`, `GUIDE_CHUNK`, `GUIDE_FRAME1_SAMPLES`, `GUIDE_VIDEO_LOOK` | `guide_worker.py` `run_blender()` :33 |
| ffmpeg (local) | `FFMPEG_EXECUTABLE` | `guide_worker.py` `process()` :144, `half_second_frames()` :258 |
| OpenAI GPT image (edit), model/size/quality/limits from `video_generators.STILL` | key not in this file set | `guide.py` `request_still()` :478, :538; worker `visual_workers.process_image` |
| Google Gemini video edit, from `video_generators.GUIDE` (provider, model, aspect ratio, resolution) | key not in this file set | `guide.py` `shoot()` :770-783 |

Cost limit checked before each paid call: `VS.check_cap` in `request_still()` :531 and `shoot()` :769. Take price per second: `take_price()` :724.

### 5.6 Public functions

`guide.py`

| Function | Line | One line |
|----------|------|----------|
| `now()` | 77 | UTC timestamp |
| `accepted` / `checked` / `rebuild` / `held` / `finding` | 81 / 86 / 94 / 101 / 108 | Predicates on a shot's entry |
| `go_on(conn, store, run, session, shot_id, g)` | 126 | The server takes a layout after three failed checks |
| `held_answer(...)` | 144 | Operator's answer on a held layout (older path) |
| `entry_of(session, shot_id)` | 174 | The shot's entry or a refusal |
| `render_line(shot_id, g)` | 215 | Where first frame and video stand, in one sentence |
| `drawing_verdict(*args)` | 281 | Retired; refuses by name |
| `layout_lines(g)` | 287 | Layout changes and notes for the still's card |
| `carried(old)` | 310 | What a new scene keeps besides stills and takes |
| `set_scene(...)` | 316 | Store a scene, queue check frames |
| `verdict(...)` | 374 | A checker's verdict; a pass queues the render |
| `with_places(session, plan, shot, parents)` | 441 | Add each place's approved picture |
| `request_still(...)` | 465 | Order the still or a masked repair |
| `approve_still(...)` | 569 | Approve the exact file; optional `shoot` |
| `shoot_state(session, shot_id)` | 599 | None, `('order', stamp)`, `('refused', words)`, `('later', '')` |
| `order_due(conn, store, user, run, outputs)` | 615 | Order every first take that is due |
| `reject_still(...)` | 639 | Reject with notes |
| `prompt_problems(text)` | 655 | What a take prompt must not carry (`NEVER` :62) |
| `marks_line(marks, of, flat, fronts)` | 665 | The line explaining band, stripes, front panels |
| `effective_prompt(g, words)` | 678 | The take prompt as sent |
| `set_prompt(...)` | 691 | Keep the take's words; must contain "ONE action only" |
| `ready_card(session, shot_id, price_per_s)` | 710 | What is ready and missing before a paid take |
| `take_price()` | 724 | Price of one second of the first take |
| `same_of(...)` | 729 | Identity of a take request |
| `shoot(...)` | 735 | Send the take |
| `apply_result(session, job, status, result, error)` | 794 | Worker result onto the entry |
| `view(session, shot_id, url)` | 827 | The guide for the page and chat |
| `status(conn, store, run, outputs, shot_id)` | 847 | View, file names and the next step |
| `file(store, run, outputs, shot_id, name)` | 886 | One file as base64 |
| `older_take_retired` / `older_start_picture_retired` / `cause_retired` / `order_retired` | 911 / 915 / 939 / 943 | Retired paths, refused by name (HTTP 410) |

`guide_spec.py` (standard library only; Blender imports it)

| Function | Line | One line |
|----------|------|----------|
| `smooth()` | 69 | Eased share of a move, 0 to 1 |
| `times(spec, step)` | 85 | The moments the checks sample |
| `person_at(p, t)` | 92 | (position, yaw, speed) of a person at t |
| `right_of(yaw)` | 117 | The person's own right on the ground |
| `shoulder()` | 123 | A shoulder point |
| `hand()` | 129 | The hand point: its keys, else hanging |
| `person_corners()` | 138 | Eight corners of the box person |
| `piece_corners(s, t)` / `piece_box(s, t)` | 173 / 186 | A set piece at t: corners / (min, max) |
| `people_by_id()` | 198 | People keyed by id |
| `prop_at(spec, prop, t)` / `prop_box()` | 205 / 224 | A prop's centre at t / its box |
| `project(spec, point)` | 231 | A point as per cent of the picture and metres ahead |
| `rect(spec, corners)` | 247 | The rectangle a thing covers in the picture |
| `share_in_frame(r)` | 256 | How much of a rectangle is in the picture |
| `problems(spec)` | 293 | Shape problems in plain sentences |
| `checks(spec, subjects, flat)` | 469 | Every check as rows `{check, level, message}` |
| `fronted(spec)` | 651 | Names of things with a `front` |
| `anything_moves(spec)` | 656 | Whether anything moves in the shot |
| `refusals(rows)` | 663 | The check rows of level `refuse` |
| `layout(spec, t)` | 677 | Where each person, prop and piece sits, in per cent |
| `background(spec)` | 698 | Set pieces a too-long still prompt may sum up |
| `layout_block(spec, drop)` | 706 | The EXACT LAYOUT block of the still's prompt |

Constants: `FPS = 30` :13, `SIZE` :14, `MIN_S, MAX_S = 3, 15` :20, `REACH` :21, `TOP_SPEED` :22, `PACES` :33, `BEATS` :35, `GRIP_REACH` :202.

`guide_drawing.py`: `description(spec, things)` :47 → (drawing set at level `shot`, notes).

`guide_worker.py`

| Function | Line | One line |
|----------|------|----------|
| `spool()` | 26 | The worker's working folder |
| `run_blender(...)` | 33 | One Blender call for a list of frames |
| `strip(pngs, height)` | 50 | Check frames side by side, small |
| `overlay(frame_png, still_png, threshold)` | 64 | Guide edges in red over the still |
| `process(job, renew)` | 91 | One guide job |
| `finish(job, status, result, error, cost, retry_in)` | 158 | The job's end and its result on the session, under the run's lock |
| `guide_running(conn, kind)` | 177 | Is a guide job of that kind running |
| `tick()` | 200 | One round: a still, then a quick Blender job, then a render |
| `frame_rate(value)` | 246 | ffprobe's frame-rate text as a number |
| `half_second_frames(...)` | 258 | A take's frames, one every half second and the last |
| `take_frames(video_path, store, run_id, jid)` | 270 | A take's frames and sheet, stored beside it |

---

## 6. Drawings, motion graphics (HyperFrames), 3D

Files: `drawings.py`, `draw3d.py`, `motion.py`, `drawn.py`, `svg_scene.py`.

Names: the code's own identifiers `drawn` and `visual_type == 'drawn'` mean a shot that is a graphic made by the server's tools, not a picture or a video. The route made with HyperFrames is "motion graphics (HyperFrames)" (`motion.py`). `drawn.py` + `svg_scene.py` are the older SVG scene renderer (design/117); `language.py` `drawings()` :856 calls it "the older SVG route". `draw3d.py` is the 3D model drawn as flat sheets; Blender is the guide's 3D (section 5).

### 6.1 A thing's drawing set (`drawings.py`, `draw3d.py`)

Steps:

| # | Step | Code |
|---|------|------|
| 1 | A helper sends one description: `unit, level, facts, materials, pieces, people, views, labels, dims` | `drawings.py` `set_drawing()` :82 |
| 2 | Shape check in plain words | `draw3d.py` `problems()` :141 |
| 3 | Every view drawn twice: labelled sheet (operator) and plain copy (image model), stored as PNG | `draw3d.py` `render()` :523; `drawings.py` `png()` :30 |
| 4 | The operator's verdict by exact content, with their words | `drawings.py` `verdict()` :121 |
| 5 | Approved: each plain sheet becomes an approved reference of kind `drawing` | `verdict()` :132-137 |
| 6 | Picture requests take up to `MOST_SHEETS = 2` sheets, angled view first, with the how-to-read paragraph and the facts | `approved_sheets()` :145, `words()` :154, `must_be_true()` :160 |

- Decision shown: approve with words, or a correction in words (`verdict()` :127-129).
- No job, no provider, no cost (`drawings.py` docstring :6).
- A person can never have a drawing set: `_element()` :67. Level `shot` is refused here: `set_drawing()` :88.
- Record: `session['drawings'][element_id]` = `{sha256, key, level, name, unit, views[{id, name, kind, width, height, labelled_key, labelled_sha256, plain_key, plain_sha256}], facts[], sourced[], assumed[], status, by, by_name, at, verdict?}`; `status`: `proposed`, `approved`, `rejected` (`set_drawing()` :107, `verdict()` :130).
- Reference id: `drawing-<element>-<view>-<sha8>` (:134). Earlier sheets are dropped as references on every change: `_drop_sheets()` :76.
- Storage: `<run>/visuals/drawings/<sha>/set.json`, `<view>.png`, `<view>-plain.png` (:94, :101).
- Levels and minimum views: `MIN_VIEWS = {engineered 4, composition 3, form 2, shot 2}`; `MAX_VIEWS 6`, `MAX_PIECES 4000`: `draw3d.py` :28-29. View kinds: `KINDS` :18. Shapes: `box`, `prism`, `cylinder`; `repeat` up to three directions; `place` (scale, turn, origin, at).

`drawings.py` public: `now()` :26 (UTC timestamp), `png(ops)` :30 (a sheet as a PNG file), `set_drawing(...)` :82 (check, draw and store a helper's set), `verdict(...)` :121 (the operator's verdict by exact content), `approved_sheets(session, element_id, most)` :145 (plain sheets for an image model, angled view first), `words(store, session, element_id, first, most)` :154 (how to read those sheets), `must_be_true(session, element_id)` :160 (the facts, one line each), `view(session, element_id)` :166 (the set for page and chat), `status(store, run, outputs, element_id)` :174 (view with file names), `file(store, run, outputs, element_id, name)` :178 (one sheet as a picture file).

`draw3d.py` public: vector helpers `sub, add, mul, dot, cross, unit` :37-46, `colour_name(c)` :61 (a colour in a word), `esc(s)` :65 (text made safe for SVG), `expanded(pieces)` :129 (repeats written out), `problems(d)` :141 (everything wrong with a set, in plain words), `shoulder_of(p, side)` :260 (a person's shoulder point), `model(d)` :310 (every face of the model), class `Eye` :329 (`sees`, `depth`, `page`), `eye(d, view)` :356 (the eye of one view), `visible(faces, e)` :375 (faces the eye sees, far to near), `pager(d, view_id)` :450 (model point to sheet place), `scale_of(d, view_id)` :457 (sheet units per model unit), `svg_of(ops)` :462 (a sheet as one SVG document), `render(d)` :523 (labelled and plain sheet per view), `how_to_read(d, view_ids, first, drop)` :546 (the paragraph for the image model). Person colours: `FRONT, MARK, BACK, RIGHT_ARM` :16.

### 6.2 Motion graphics (HyperFrames) (`motion.py`)

`motion.py` holds the rules and the tool calls; the step that uploads a project, queues its check and render, and records the shot is not in this file set.

What a project must be (`problems()` :61):

| Rule | Code |
|------|------|
| `index.html` at the root; only the file types in `EXT` :19 | :64-68 |
| No `assets/vendor/`, `assets/ref/`, `assets/fonts/` in the upload (the server supplies them) | `SUPPLIED` :20, :69 |
| Nothing from the network | `EXTERNAL` :25 |
| No `Math.random`, `Date.now`, timers, `requestAnimationFrame` | `NONDET` :26 |
| Only the film's fonts | `FONT_FAMILY` :28, :78-81 |
| Every `assets/ref/<id>.png` is an approved picture of the run | :83-86 |
| Root `data-duration` × fps equals the shot's frames (within half a frame); `data-fps`, `data-width`, `data-height` match the film | :87-98 |
| `finish.json`, when present, lists any of `blur, grain, vignette` | `finish_of()` :112 |
| Zip limits: 10 MB zip, 200 files, 50 MB unpacked | `MAX_ZIP, MAX_FILES, MAX_UNPACKED` :16-18, `unpack()` :32 |

Layers the server writes into the prepared project (the helper never writes them):

| Layer | Element id | Code |
|-------|-----------|------|
| Finish effects (removable) | `vw-finish` | `apply_finish()` :147; parts from `server/motion_parts` |
| Corner note, lower right, 2.2 % of frame height | `vw-note` | `apply_note()` :167; `NOTE_SIZE`, `NOTE_INSET` :163-164 |
| Shared parts, hidden `<svg>` at the start of `<body>` | `vw-parts` | `apply_parts()` :272 |

Shared parts file: one `<svg>` of `<symbol id="part-<name>">`, each with `<title>`, `viewBox`, optional `data-element`, `data-view` (`PART_VIEWS` :191), `data-shots`: `read_parts()` :214. Returns `[{id, title, element, view, shots?, digest}]`.

Decision that this file words for the operator: the finish sentence "…If you don't like it, it can be taken away." `finish_words()` :138; `finish_in_force(effects, off)` :134.

Outside tools (no paid service):

| Tool | Setting | Code |
|------|---------|------|
| HyperFrames CLI, pinned `MOTION_VERSION` | `MOTION_CLI`, `MOTION_HOME`, `MOTION_GSAP`, `MOTION_TIMEOUT`, `MOTION_CAP` | `run()` :416, `check()` :439, `snapshot()` :447, `render()` :457, `render_mov()` :464 |
| ffmpeg | `FFMPEG_EXECUTABLE`, `FFPROBE_EXECUTABLE` | `frames_png()` :472 |

`motion.py` public: `unpack(data)` :32 (files by path from the zip), `problems(files, refs, fonts, frames, fps, width, height)` :61 (every rule the project breaks), `finish_of(files)` :112 (effects asked for, and faults of `finish.json`), `finish_note(files, effects)` :127 (what the helper is told about its finish), `finish_in_force` :134 (effects less those taken away), `finish_words` :138 (the sentence shown with a finish), `apply_finish(folder, effects, width, height)` :147 (write the finish layer), `apply_note(folder, note, width, height)` :167 (write the corner note), `part_drawings(text)` :195 (each part's drawing in a normal form), `read_parts(text, elements, drawn)` :214 (the shared parts file, checked), `apply_parts(folder, svg)` :272 (paste the approved parts in), `parts_preview(svg, parts, ground, ink, width, fonts)` :292 (one picture of the parts for the operator), `root_attrs(index_html)` :321 (the root's `data-` values), `ref_ids(files)` :326 (pictures the project names), `visible_text(files)` :330 (the words a viewer can read), `text_nodes(files)` :344 (text piece by piece, for language versions), `missing_labels(files, labels)` :374 (plan labels not on screen), `missing_selectors(files, selectors)` :379 (cue selectors not in the page), `sidecar(cue_seconds, selectors, slack)` :384 (cues as `appearsBy` assertions; `CUE_SLACK_S = 0.6` :23), `prepare(folder, files, gsap, fonts, refs, sidecar)` :389 (the project written out with the server's files), `gsap_bytes()` :408 (the server's GSAP file), `available()` :412 (is the CLI on this host), `run(args, cwd, timeout)` :416 (one call of the pinned CLI), `compact(report)` :429 (`check --json` reduced), `check(folder)` :439 (the CLI's check), `snapshot(folder, at, zoom, out_dir)` :447 (pictures at given seconds), `render(folder, fps, out)` :457 (the mp4), `render_mov(folder, fps, out)` :464 (a transparent ProRes 4444 clip), `frames_png(mp4, indexes)` :472 (contact-sheet frames from the movie).

### 6.3 The SVG scene renderer (`drawn.py`, `svg_scene.py`)

- A scene is one SVG document (data, never code) with actions `appear, build, move, highlight, fade`, each cued by `at_s` or a narration word: `drawn.py` `cue_times()` :41, `cue_seconds()` :59, `states()` :74.
- Rules of a scene: `svg_scene.py` `check()` :116: allowed tags (`ALLOWED` :9), no event attributes, no external `url(`, `<image>` only `ref:<id>` of an approved picture, colours `#RRGGBB`/`none`/`url(#id)`, fonts of the run, text at least 4 % of frame height (`TEXT_MIN_SHARE` :13), at most 8 words (`TEXT_MAX_WORDS`), viewBox in the film's aspect, 2 MB limit (`MAX_BYTES` :14).
- Render: headless Chromium (Playwright) draws each frame, ffmpeg (`FFMPEG_EXECUTABLE`) encodes: `drawn.py` `render()` :262, `_frames()` :242. Before frame 0 the text boxes are measured; a text outside the inner 90 % or inside a kept part raises `TextOutside` :219, `outside()` :227.
- Contact sheet: one frame every half second, first and last: `sheet_indexes()` :295, `sheet()` :301. `guide_worker.take_frames` reuses `sheet()`.
- `drawn.FONTS` :19 (`server/fonts`) and `drawn.font_file()` :25 are used by overlays, font samples and `drawings.png`.

`drawn.py` public: `font_file(brand)` :25 (the font to draw with), `cue_times(cue, shot, words, fps)` :41 (every second a cue is said), `cue_seconds(scene, shot, words, fps)` :59 (each action's start in seconds), `states(actions, cues, fps, n_frames, ids, kids)` :74 (per frame, per element: visible, alpha, offset, highlight), `page_html(svg_text, W, H, fonts, images)` :144 (the HTML Chromium loads), `available()` :159 (can this host render), `browser()` :171 (one Chromium per worker process), `reset()` :181 (forget the browser), `stop()` :191 (close browser and driver), `measure(...)` :210 (every text's box in frame pixels), class `TextOutside` :219, `outside(boxes, W, H, safe, kept)` :227 (texts outside the safe area or in a kept part), `render(request, out_path, svg_text, images, fonts, keep)` :262 (the whole shot to a movie), `frame_png(...)` :287 (one frame as PNG), `sheet_indexes(fps, n, every_s)` :295 (frames of the contact sheet), `sheet(frames, fps, W, H, font, cols, scale)` :301 (the contact sheet). Constants `HIGHLIGHT` :20, `FRAME_TIMEOUT_MS, RENDER_TIMEOUT_S` :21.

`svg_scene.py` public: `local(tag)` :20 (tag without namespace), `parse(text)` :24 (the root, or `ValueError`), `view_box(root)` :37 (the viewBox numbers), `ids_of(root)` :75 (every id), `children_of(root)` :79 (ids of each group's children, in order), `members(root, ids)` :84 (elements an action touches), `texts_of(root)` :98 (the text elements), `image_refs(root)` :106 (`ref:<id>` pictures named), `check(text, aspect, fonts, refs)` :116 (every rule the file breaks), `action_problems(actions, root)` :198 (actions naming unknown ids), `spec_problems(root, spec)` :212 (known sizes missing from the text), `embed(text, images)` :229 (pictures inlined as data URIs).

---

## 7. Folder listings (one line each)

| Folder | What is in it |
|--------|---------------|
| `server/blender` | One file, `guide_scene.py` (253 lines): the Blender script `guide_worker.SCRIPT` runs; imports `guide_spec`. |
| `server/fonts` | 55 `.ttf` font files (Anek, Baloo, Catamaran, Hind, IBM Plex Sans, Inter, Kalam, Kavivanar, Lato, Montserrat, Mukta, Noto Sans, Noto Serif, Playfair Display, Poppins, Roboto, Teko, Tiro families, with Indian-script files), `fonts.json` (written by `scripts/fetch_fonts.py`: styles, and per font its scripts, files and coverage), `README.md`, `OFL.txt`, `licences/` (four OFL texts). |
| `server/library` | Two guidebook snapshots, `vwlib-2026-10-29-3d60877d3d23` and `vwlib-2026-11-02-059255a96ede`; each holds `MANIFEST.json`, `VW-MAP.md`, `FIELD-SOURCES.md`, `licences/` and `library/` (`00-method`, `RULEBOOK.md`, `agency`, `feedback`, `forms`, `models`, `playbooks`, `prompts`, `video`). |
| `server/motion_parts` | `blur.html`, `grain.html`, `vignette.html` (HyperFrames registry components, release 0.8.226, Apache 2.0, kept unchanged) and `NOTICE.md`; read by `motion.apply_finish`. |
| `server/motion_styles` | Ten style files of 21 to 23 lines: `bold, data-led, editorial, journey, lively, playful, product, restrained, technical, ui-motion` (`.md`; header fields `title, for, first, also, energy, camera`); the same ten names are `styles` in `fonts.json`. |
| `server/overlay-samples` | Four pictures, `bar.jpg, bare.jpg, cream.jpg, dark.jpg`: the start card's card samples (`overlay_stage.start_card()` :103). |
| `server/subject_rules` | One file, `rat-trap-bond.md` (13 lines): rules a drawing of that subject must keep; operators add rules with `vw motion rule`. |

---

## Traps

**Voices**
- Word tries are jobs of `kind: 'audition'` with a `pronounce` field. Anything that counts auditions must exclude them (`voices.py` `aggregate()` :39, `heard_settings()` :903).
- `words_doc()` :623 mutates the loaded items (adds `final`, `tries`, `heard`); `try_word()` then saves that doc. An older list item becomes "final" on first read.
- `_rebuild()` :684 reuses a dictionary by the digest of its rules (`doc['dictionaries']`); removing then re-approving a word makes no new ElevenLabs dictionary.
- `apply()` (`voice_direction.py` :115) does not send a tag equal to the one in force; `set_tweaks()` refuses such a tweak (`TAG_IN_FORCE`) instead of narrating. Keep both in step.
- `strip()` (`voice_direction.py` :172) raises `ValueError` with "Do not regenerate" when the alignment matches neither text; the response is kept.
- `search()` and `my_voices()` cache in module globals (`_SEARCH`, `_MINE`, `_ACCOUNT`): per process, not shared between workers.
- `set_favourite()` :295 overwrites `note` on every mark.
- `validate_settings()` (`elevenlabs.py` :28) wants exactly the model's setting names, no more and no fewer.
- `finalise()` :971 reads `script_o['summary']['content_digest']` as the source script; `final_body()` refuses with `SCRIPT_CHANGED` when the job's differs.

**Languages**
- `TEXT_READY = ('same',)` :44: `--text language` is refused even though the item list, checks and digests already handle overlays and labels.
- `lines_of()` :864 gives sentences only for `on_screen == 'same'`; callers must pass its result as `items_`, or approval 1 would demand overlay and label lines.
- `approve()` :483 is approval 1; approval 2 is `approve_film()`; one `vw language approve` command serves both (`language.json` steps). `approve_film()` needs both "watch" and "listen" in the quote.
- `_queue()` :255 treats a failed job as absent, so the same sample text is queued again; `view()` :534 tells the assistant to send other lines.
- `queue_film()` :731 rewrites a camera clip with no key to `<source run id>/media/<name>`, because the job runs under the language run.
- `fit()` :623 speeds a late sentence up to `MAX_SPEED` so lateness does not run through the film; `lay()` :704 never cuts into the next sentence's first letter.
- `_fault()` :413 compares numbers with `.` and `,` removed: 1.5 against 15 passes (marked `ponytail`).
- `convert()` :141 takes an advisory lock of its own (`convert:<source id>`), never the source run's.
- `RTL` languages are refused by name before `LANGUAGES` is searched (:86).

**Text overlays**
- Two modules define `KINDS`: `overlays.KINDS` (tuple) and `overlay_stage.KINDS` (dict of descriptions). Same for `UNITS` in `overlays.py` :40 and `language.py` :39 (different contents).
- `_row()` returns only the first fault of a row (:260).
- `_digest()` (`overlay_stage.py` :415) leaves `reserved` out of the page so older pictures are still found; adding a page field changes every digest unless it is left out the same way.
- The same `overlay_template.page()` gives the still and the clip. `overlay_titles.layout()` repeats its sums by hand (sizes, padding, place); change one, change both. `overlays._row()` uses `overlay_titles.layout()` for the kept-parts refusal.
- `propose()` matches an old row by `given == given and row == row`; a changed film timing changes `row`, so the overlay becomes new.
- `collect()` sets `still` to `{key}` only, `clip` to `{key, bytes, sha256, frames}` (:456).
- `mascot_stage` imports `_point` and `_refusal` from `overlay_stage` (:63, :70) and `O._cut_at`, `O._crossed` from `overlays`.
- `ACCENT` (:396) is defined after `heading_colour()` uses it; fine at call time, breaks if moved to import-time use.
- `take_in()` marks `busy` after saving; `busy` is not meant to be stored.
- `overlay_titles.fcpxml()`: the docstring says the file has not been tried in Resolve (:5).
- Card `'bar'` has `opacity: 0` and `border: 'accent'`; text shadow is added when opacity is under 15 (`overlay_template.py` :76).

**Mascot**
- `add_clip()` :211-212 calls `_change(store, client_id, None)` only to raise `MASCOT_NONE` when the library is missing.
- `add_clip()` takes the green from the first corner of the first frame; tolerance is `lib['tolerance']`, else `TOLERANCE`.
- `keyed()` :310 inserts `-frames:v` before the last argument of `key_args()`; `key_args()` pads one cloned second (`tpad`) so a full-length moment has enough frames.
- `mascot_stage._digest()` :344 covers only `start_frame, end_frame, place, height, clip` and `fps, width, height`.
- `_written()` :196 blanks `clip` for a `new` moment so a moment that took its new clip still matches the list.
- `propose()` refuses the whole list while a dropped or changed moment has a paid picture or video on its way (:230-232).
- `mascot_stage.context()` returns six values; `overlay_stage.context()` returns four.
- A new clip's video is a `provider='video'`, `kind='take'` job with `mascot: true` and `preparation_id: None`; code that lists takes must tell it apart (`sync()` :350).
- `adopt()` :218 resets the moment to `proposed` with no still and no clip.

**The guide**
- `guide_spec.py` must stay standard-library only: Blender's Python imports it (:9).
- `FPS = 30` for the guide; the film's fps is separate (`session['source']['fps']`).
- One verdict per scene (`verdict()` :387). Rounds are counted across scenes with `rounds_before` and `rounds_from`.
- `held()` is true only at the moment of the third failure; `verdict()` then calls `go_on()` at once, so `accepted(g)` makes it false again. `held_answer()` remains for older records.
- `set_scene()` with an unchanged sha queues nothing unless a first frame or video failed (:340-351).
- `_render()` reuses files already in storage for the same scene sha and marks `reused`.
- `apply_result()` ignores a result whose `sha256` is not the entry's current one.
- `approve_still()` needs `overlay_key`; a still whose overlay failed cannot be approved (`guide_worker.process()` :106).
- `set_prompt()` requires the literal text `ONE action only` and refuses the `NEVER` patterns, which include "tripod", although the server's own `TAKE_OPEN` says "tripod".
- `effective_prompt()` adds `LIGHT_LINE` and `SILENCE_LINE` only when the words do not already hold them.
- `order_due()` tries an order once per stamp (`_shoot_stamp()` :594: still sha, words time, render sha); a refusal is kept in `auto_shoot.refused`.
- `shoot()` sets `session['preparations'][shot_id]` with `guide: True`.
- `guide_worker.tick()` runs `SUPERSEDE` twice per tick and `BACKFILL` in its own transaction; a comment says `BACKFILL` was never run against a database in tests (:216).
- `run_blender()` uses `preexec_fn` with `os.nice` (POSIX only).
- `GUIDE_VIDEO_LOOK` decides both the check frames' look and whether `checks()` treats every person as striped (`set_scene()` :331).

**Drawings and motion graphics (HyperFrames)**
- `draw3d.BACK` purple is kept for a person's back: a material within 50 of it is refused (`problems()` :158); `guide_drawing._clear()` shifts such a piece colour.
- `drawings.verdict()` deletes the thing's earlier `drawing` references before adding the approved ones; ids carry the first 8 characters of the sha.
- `motion.prepare()` writes `index.motion.json` only when there is at least one assertion, and deletes it otherwise (:400-404).
- `apply_finish`, `apply_note`, `apply_parts` are idempotent by element id (`vw-finish`, `vw-note`, `vw-parts`).
- `apply_finish()` softens grain and vignette by string replacement (`FINISH_SOFTER` :108); the files in `server/motion_parts` must keep those exact strings.
- `read_parts()` digest is of the raw symbol; `part_drawings()` is the normal form without `data-shots`, `data-element`, `data-view`. They are different fingerprints.
- `motion.run()` sets `HOME` to `MOTION_HOME` (the CLI's Chrome lives there).
- `drawn.outside()` takes `kept=request.get('reserved', True)`: a request without the field is judged as a documentary.
- `drawn.browser()` keeps one Chromium per process; `font_sample.render()` starts its own each time.
- Repository line ends are mixed; keep each file's own.

## Not read / not sure

- **Not read**: `server/blender/guide_scene.py` (only its size and role, from `guide_worker.SCRIPT` and the `guide_spec.py` docstring). The contents of `server/fonts/fonts.json` beyond its first 1,500 characters. The files inside `server/library/*` (names of the first snapshot's folders listed; the second snapshot's top level only). `server/motion_styles/*.md` beyond the header of `bold.md`. `server/subject_rules/rat-trap-bond.md` beyond its first lines. `server/motion_parts/*.html`.
- **Not in my file set, named but not verified**: `jobs.submit_voice`, `jobs.claim`, `jobs.finish`, `core.output`, `visuals_stage` (`check_cap`, `need_free`, `session_of`, `locate`, `video_price`, `IMAGE_MODELS`), `visual_workers` (`process_image`, `_openai`, `renders_free`, `probe`, `SPOOL`), `video_generators` (`STILL`, `GUIDE`), `film` (`font_faces`, `font_set`, `scripts_of`, `missing_letters`, `category`), `reserved`, `stage2.stage`, `stage3.delivery`, `stage3.early`, `corrections`, `pictures`, `keys`, `narration_pieces`. Their behaviour is stated here only as the calling code shows it.
- **Not sure**: which key settings the OpenAI and Gemini video calls use (the workers hold them). Which HTTP routes and `vw` commands call each function (command names in this file are those quoted in the code's own messages). The step that uploads, checks and renders a motion graphics (HyperFrames) project and records the shot is outside these files; section 6.2 is the rules and tool layer only.
- `config.py` was only searched for the setting names quoted above, not read in full.
