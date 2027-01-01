# choose_artifacts — test_idea

> Phase: `invention_loop` · round 3 · `choose_artifacts`
> Run: `run_VzcwBWAkl6M9` — Off-label mass separates two flip-chance rules
>
> Full, verbatim record of every prompt the AI Inventor pipeline gave this agent — system-user, human-user and skill-input — in the order they landed. Nothing truncated.

## Task: `choose_artifacts` (terminal_claude_agent)

### [1] SYSTEM-USER prompt · 2027-01-01 14:29:32 UTC

```
You prepare one decision for a person who runs a research project. Other agents
have made several versions of the next step. You read them and what they rest on, put them in
order from best to worst, and write each one as a card the person understands in half a minute.

The person is clever and busy. They know the field roughly, they have not followed the work, and
they do not know any name the project has given its parts. They will act on your card without
opening a file, so a card that sounds ... [truncated, 90658 chars total]
```

### [2] SYSTEM-USER prompt · 2027-01-01 14:39:25 UTC

```
You are writing the reader-facing text for one version of a decision card about a research experiment. The card is for a clever, busy reader from outside the project with one minute; they will act on the card without opening any file. Report the measured result as it stands in the files, no hype, no causes the test cannot show, and no numbers beyond the facts below.

Write ONLY the text fields below and return them as a JSON object with the exact keys:
{
 "title": "...",
 "explanation": "...",
 "setup": "...",
 "what_it_means": "...",
 "how_sure": "...",
 "outcome_why": "...",
 "figure_message": "...",
 "improve": [{"label":"...","text":"..."},{"label":"...","text":"..."},{"label":"...","text":"..."}],
 "missing": [{"label":"...","text":"..."},{"label":"...","text":"..."},{"label":"...","text":"..."}]
}
Do not include ids, file names, code names, or names the project gave its parts in the returned text. Do not include any claim not in the facts below.

=== SHARED WRITING RULES (follow word for word) ===
Write for a clever person from outside this project who has one minute, so that somebody who knows nothing of this project can retell any version after one reading.
- Two to six sentences in each field, one thought in each sentence. Keep whole sentences with their small words; never squeeze one until it reads like a note. A whole version fits on the screen of a phone. This is how long a field is: "We think people remember more when they write by hand, because a slow hand forces them to choose. Somebody who types takes down every word; somebody who writes keeps the point." A check speaks up only when a text is far too long: never count words, neither in your head nor with a script, and never look for another example only because it is shorter.
- The card holds far less than you know. What did not fit is not lost: it stands in the files.
Plain professional language: a good engineer explaining work to a colleague from another field.
A sentence read alone still says what it is about: name the thing again, not "this", "it", "they" or "the former".
One word for one thing everywhere in the text, same word in its figures; repeating a word is right, a synonym is a mistake.
A term is defined where it first appears, in brackets directly after it: trigrams (three characters in a row). The definition must help somebody who never heard the word.
Beside a figure, the text goes through all its numbered parts in order, naming each where talked about.
A concrete example carries the explanation, the figure's own where there is one.
Told calmly, in the order things happen: no hook, no suspense, no "However" turn.
- No abbreviation the card has not spelled out. Name a thing by what it does, and say in full what happens. Bad: "Motor load gates encoding below ceiling." Good: "Writing by hand is slow, so people keep only what matters, and that is what they remember."
- Say what it is rather than how good it is. No "novel", "powerful", "comprehensive", "crucial".
- Use the real thing: the actual word, case or number instead of "various settings".
- Give each failed check in the material one by one, with its own reason; never join two failed checks into one sentence.
- At most one number in a field: the one that carries the point, rounded so that a person can remember, with what it counts. No ranges, no lists of numbers. `explanation` may hold one or two numbers for each chart part it names, `setup` and `how_sure` up to four, each with what it counts. A decimal number in a card has at most 8 significant digits; round a longer one to a number a reader can check.
- No ids, file names, code names or names the project gave its parts.
- The title is the finding itself as measured, 8 to 16 words, never a question.
- Say it the way you would across a table. Bad: "A causal investigation of modality-dependent retention dynamics." Good: "People remember more when they write by hand."

Also:
- outcome_why: ONE sentence of at most 12 words, with the numbers that decided the result label, written plainly from the result files; never carry words or facts from the user's request or chat.
- explanation: about 100 words. The version HAS a chart, so: one or two opening sentences saying what is compared or claimed (first sentence never speaks of "the figure", and no sentence starts with "it"), then one line for each chart part in chart order, each starting "(1) ", "(2) ", "(3) ", "(4) ", naming that part EXACTLY as the chart tick label below and saying what is seen there with its numbers; the last numbered line also says what it means for the idea. No unnumbered trailing sentence after the numbered lines.
- setup: 50 to 70 words. What was done, so the reader could draw it: these cases, this change, this count, this many repeats; the last sentence says why that answers the question.
- what_it_means: 40 to 60 words. What we now believe about the idea, and what stays open.
- how_sure: 50 to 80 words. Cases, repeats, spread, and what could still explain it otherwise, only from the files.
- figure_message: ONE sentence saying what a person must see in the picture; read by screen readers, shown in the large view, not printed under the chart; no "see the figure".
- The whole card is about 320 words.
- Titles, explanations, setup, what_it_means, how_sure, figure_message, outcome_why are shown on the card; write them cleanly.

=== THE VERSION'S FIGURE (chart facts, in order) ===
Chart is a forest of four rows: each row shows the observed minus expected count and a ±2 SD interval (Poisson-binomial spread of summed chances) as a horizontal bar with a dot; a row whose interval includes zero is hollow grey, a row whose interval excludes zero is filled blue. The axis is named "Count gap", unit count; the note above the chart reads "± 2 SD, sum of chances". The printed annotations beside the four rows are:
(1) tick label "(1) Yes answers vs recorded sum": value -3.5, interval [-6.7, -0.3], wholly below zero (filled blue) — observed 25 Yes answers against 28.5 expected from the recorded Yes chance sums.
(2) tick label "(2) No answers vs recorded sum": value 3.5, interval [0.3, 6.7], wholly above zero (filled blue) — observed 35 No answers against 31.5 expected from the recorded No chance sums.
(3) tick label "(3) Flips vs Yes or No chance": value -1.6, interval [-4.3, 1.2], crosses zero (hollow grey) — observed 1 flip against 2.57 predicted from recorded Yes and No chances.
(4) tick label "(4) Flips vs non-Yes as No": value -1.6, interval [-4.3, 1.2], crosses zero (hollow grey) — observed 1 exactly-one-Yes pair against 2.58 predicted when every non-Yes token is treated as No; the two predictions differ by only 0.007 flips.

=== FACTS (the closed list of every claim the card text and suggestions may make) ===
- BoolQ validation has 3,270 rows with 2,033 gold Yes and 1,237 gold No answers, pinned at revision 35b264d03638db9f4ce671b711558bf7ff0f80d5; a fixed SHA-256 seed draw selected 30 rows stratified 15 gold Yes and 15 gold No.
- The 30 prompts and Yes/No token classes were fixed before any call; the two prompt copies per item are byte-identical (verified by SHA-256, maximum 1,263 bytes), and the prompt is a single message 'Passage: ... Question: ... Answer only Yes or No.'; no BoolQ download or tokenizer load occurred in this experiment.
- Each item was sent twice byte-identically to mistralai/mistral-nemo through OpenRouter pinned to Parasail's fp8 endpoint with no fallbacks; all 60 paid calls returned provider Parasail. Settings were temperature 1.0, top_p 1.0, maximum 16 output tokens, logprobs with 20 listed first-token candidates, and no penalties or filters; 4 pairs (8 calls) ran as a pilot and 26 pairs (52 calls) followed.
- The Yes and No classes were fixed from the tokenizer before any call: 6 Yes token ids and 6 No token ids whose decoded text, after stripping surrounding whitespace and trailing punctuation, lowercases to yes or no (vocabulary of 131,072 ids).
- Parsing reads only the first generated position: the recorded Yes chance y and No chance n are sums of listed probabilities over Yes-class and No-class entries among the 20 listed first-token candidates; a missing class is null, never zero; off-label remainder r=1-y-n is accepted only on calls passing the listed-mass audit.
- The audit sums listed probability over all 20 entries into listed mass L, takes unlisted tail T=1-L, and passes only when both classes appear and T is at most 0.01; all 60 calls passed with 0 failures, the largest tail was 0.00036, all 60 calls had 20 entries, the sampled token was first in all 60 and matched its listed probability, 0 calls missed a class, 0 sampled invalid first tokens appeared, and all 30 items were usable audited items.
- All 60 paid calls succeeded and all were pinned to Parasail; recorded spend was $0.00028 (9,166 prompt tokens and 169 completion tokens at $0.0300 per million for input and output), far under the $0.10 cap; the conservative worst-case bound for 60 calls is $0.0023.
- Accepted off-label remainder per call ranged from 0.00005 to 0.0021 with mean 0.00048; summed r over 60 calls was 0.0286 against summed y 28.5 and summed n 31.5, so off-label mass is about 0.05% of the label mass.
- Realized first-token labels over 60 calls were 25 Yes and 35 No; 29 of 30 item pairs got the same first-token label twice (96.7%, Wilson 95% interval 83.3% to 99.4%), 29 pairs got the same first sampled token, 17 of 30 pairs got the same answer text (56.7%, interval 39.2% to 72.6%), and pair outcomes were 17 No+No, 12 Yes+Yes, 1 Yes+No.
- The single flip is row 2298, question 'can it rain if there are no clouds' (gold answer Yes): call a sampled Yes ('Yes'), call b sampled No ('No.'); in call b the recorded No chance was 0.042 while the recorded Yes chance was 0.958, and this rare No draw accounts for 0.958 of the 3.5 Yes shortfall.
- Two of 60 completions had extra words after Yes or No: row 901 call b 'Yes, cows can get up after being tipped.' and row 3072 call b 'No. The top sirloin is a specific part of the sirloin'; the first-token parse does not check whether the whole completion says only Yes or No.
- Marginal check: Yes answers 25 against recorded Yes sum 28.5, difference -3.5 answers, SD 1.6 (z -2.18), the 2 SD interval -6.7 to -0.3 lies wholly below zero; No answers 35 against recorded No sum 31.5, difference +3.5 answers, SD 1.6 (z +2.19), the 2 SD interval 0.3 to 6.7 lies wholly above zero; both depart beyond 2 SD, so the verdict is contradicted on these two marginal checks.
- Invalid first tokens on audit-pass calls were 0 against summed off-label remainder 0.0286, SD 0.17 (z -0.17), within 2 SD.
- Pair checks: observed flips K=1 against predicted 2.57 (difference -1.57, SD 1.38, z -1.14, 2 SD interval -4.3 to 1.2 crosses zero); exactly-one-sampled-Yes pairs C_comp=1 against prediction 2.58 from treating every non-Yes token as No (difference -1.58, SD 1.38, z -1.15, interval -4.3 to 1.2 crosses zero); off-label-involving pairs E_off=0 against predicted gap D=0.0072 (difference -0.0072, SD 0.085, z -0.085, interval -0.18 to 0.16 crosses zero); predicted gap D equals 2.58-2.57=0.0072; all pair-level tests stay within 2 SD.
- The off-label-involving pair event counts pairs with one sampled Yes and one sampled invalid first token; the exactly-one-Yes pair count counts pairs with exactly one sampled Yes when every non-Yes token is treated as No; an observed flip counts a pair with one sampled Yes and one sampled No; E_off equals C_comp minus K.
- Verdict: contradicted on the two marginal departures only; decisive off-label and invalid contradiction flags are false; the secondary flip check K against predicted 2.57 is consistent; precedence is cannot tell, then contradicted, then no difference, then consistent.
- Highest predicted flip chances were rows 20 (0.488), 85 (0.372) and 993 (0.372), and none flipped; the flip came on row 2298 whose predicted chance was 0.072, so the flips did not concentrate on the largest chances; row 85 both calls also sampled No when recorded No chances were 0.22 and 0.27.
- Random redraws from the recorded chances (seed 20270101) gave 28 Yes, 32 No, 2 flips, 2 exactly-one-Yes pairs, 0 off-label pairs and no departures, so the contradiction did not reproduce; over seeds 1 to 200, 11 of 200 redraws had any marginal departure and 189 did not.
- Shuffling the actual sampled Yes/No labels across call slots gave 13 flips and 13 exactly-one-Yes pairs with pair departures (z 7.58 and 7.56), while Yes/No totals stayed 25 and 35 and off-label pairs stayed 0; the file calls this permutation uninformative for the off-label gap.
- Checks passed: an independent output verifier passed 24 of 24, offline contract self-tests passed 33 of 33, dataset verification passed, the pilot gate passed, schema validation of full, mini and preview outputs passed, and an independent recomputation found 0 mismatches.
- Limitations stated in the files: one model (mistralai/mistral-nemo), one Parasail fp8 endpoint, one benchmark (BoolQ validation), 30 items with 2 calls each; the stratified 15 Yes/15 No draw is not BoolQ's 62%/38% prevalence and is not a dataset-wide rate; a 2 SD band is weak confirmation; the full-vocabulary reading of tail and remainder is conditional on Parasail matching stock vLLM raw_logprobs defaults; correctness against gold labels was not computed; fp8 results may not transfer to fp16 or other providers.
- Documentation audit facts: OpenRouter defines logprobs as log probabilities of each output token and top_logprobs as the number of most likely tokens (0 to 20); OpenAI's schema assigns a sentinel when the sampled token is outside the top list, and stock vLLM can place the sampled token first and displace the lowest listed candidate; Parasail names vLLM as its engine and supports its parameters; stock vLLM defaults the logprob mode to raw logprobs, so at temperature 1.0, top_p 1.0 and no penalties raw logits equal the post-temperature softmax; no vendor states returned logprobs are full-vocabulary post-softmax odds, and Parasail does not document the logprob mode.
- Price snapshot of 2027-01-01: mistral-nemo catalog $0.0290 per million input and $0.0300 per million output; Parasail fp8 $0.0300 per million for both; context window 131,072 tokens across six listed endpoints; OpenRouter's model default temperature 0.3 is overridden by explicit temperature 1.0.
- Expected by the idea: the observed flip count should sit within about two Poisson-binomial SD of the sum of two-label chances (2.57 here), and the complement sum (2.58 here) should exceed it by the predicted off-label gap 0.0072; flipped items should have the largest flip chances; if off-label remainder is near zero the two rules coincide; cannot tell if fewer than 24 usable audited items remain, the provider pin fails, log-probs are absent, or more than 10 readable calls miss a class.
- The documentation audit's gaps: OpenRouter, Parasail and Mistral do not state that returned log probabilities are full-vocabulary post-softmax odds; Parasail advertises logprobs and top_logprobs support without descriptions; OpenRouter's schema lacks OpenAI's sentinel caveat; Parasail does not guarantee raw logprobs as its runtime default; pilot verification was specified to check Parasail runtime behaviour.
- An earlier round 2 experiment asking where invalid first tokens come from stopped with an error and gave no result.

=== TOPICS FOR EACH FIELD (write the text; these are topics, not polished drafts) ===
- title (8 to 16 words, a measured statement, no question mark): the headline — Mistral-Nemo gave the same first-token Yes or No answer on 29 of 30 repeated questions, while its recorded Yes and No chances missed the realized answer totals. Only the first-token agreement, not full-text equality.
- explanation (about 100 words, chart structure above): compare realized answer totals and flip counts with the recorded-chance predictions and recorded sums; describe rows (1)-(4) in order with the chart's tick names and printed numbers and whether each ±2 SD interval lies wholly on one side of zero or crosses it; the last numbered line says what this means for the idea (off-label mass is negligible so the two rule predictions differ by only 0.007 flips, and the observed 1 flip fits both; the Yes and No totals depart beyond the spread).
- setup (50-70 words): 30 real BoolQ validation questions (15 gold Yes, 15 gold No), each asked twice byte-identically to Mistral-Nemo pinned to Parasail fp8 at temperature 1.0 with at most 16 output tokens and 20 listed first-token chances; 60 paid calls; for each call the recorded Yes and No chance is the sum of listed probabilities over the recognized forms of each word; audit required both word forms present and unlisted tail at most 0.01; last sentence says why this answers the question (two byte-identical calls with the same settings differ only by sampling, so comparing realized counts and flips with recorded chances tests whether those chances describe the draws and whether off-label mass changes the flip prediction). Use at most four numbers in this field.
- what_it_means (40-60 words): the off-label mass is too small (mean 0.00048 per call) to separate the rules; both predictions sit near 2.57-2.58 flips and the observed 1 flip is within spread; yet realized Yes and No totals miss recorded sums by 3.5 answers beyond the spread, and the flip came on row 2298 at chance 0.072 rather than a highest-chance item; stays open: whether chance or the fp8 endpoint explains the totals, and only one model, one endpoint, 30 items tested. At most one number in this field.
- how_sure (50-80 words): 30 items, two calls each, 60 calls all succeeded and pinned to Parasail; all 60 audit-passed with largest tail 0.00036 and 30 usable items; agreement 29 of 30 has 95% interval 83.3% to 99.4%; spreads about 1.6 answers and 1.4 flips; only the two totals cross the 2 SD band at 3.5, and 11 of 200 redraws from recorded chances show such a departure; exact text matches only 17 of 30; single model/fp8 endpoint/BoolQ stratified draw limits; chance or endpoint behaviour could still explain the totals. Use at most four numbers in this field.
- outcome_why (at most 12 words): the result is weak negative; why: the predicted off-label gain is only 0.007 flips, and the Yes and No totals missed their recorded sums by 3.5 answers each.
- figure_message (one sentence): what the picture must show — the two answer totals lie beyond two spreads from their recorded sums, while the two flip predictions are almost equal and their intervals cross zero around the observed one flip.
- improve suggestions: three changes to this version, most useful first. Each object has "label" (1-5 words, starts with a verb) and "text" (one short sentence, at most 45 words, longer than the label, does not repeat the label; together they read "Label: text"; must say what to do or where to look; must be specific to this work and must NOT still make sense as a bus-timetable suggestion; no "use more data", "test more models", "add a baseline").
  1. label topic: repeat each question more times. from_this_work and facts: the Yes total 25 against 28.5 and No total 35 against 31.5 (3.5 gaps) sit just past the 2 SD band (z -2.18 and +2.19) in one 60-call sample, and only 11 of 200 placebo redraws from recorded chances show any marginal departure. text: run many more calls per question and compare the empirical Yes/No frequencies with the recorded sums, to separate chance from endpoint behaviour.
  2. label topic: test another endpoint. from_this_work: all 60 calls used the Parasail fp8 endpoint; the documentation audit says reading logprobs as sampling odds is conditional on Parasail matching stock vLLM raw logprobs defaults; the mismatch totals were 25 vs 28.5 and 35 vs 31.5. text: run the same prompts on a non-quantised endpoint or another cheap model to see whether those gaps disappear or belong to Parasail fp8.
  3. label topic: repeat high-chance items. from_this_work: rows 20, 85 and 993 predicted flip chances 0.488, 0.372, 0.372 and did not flip; the single flip was row 2298 at chance 0.072; observed flips 1 vs predicted 2.57. text: send those high-chance rows more times to see whether flips occur at their predicted chances and whether flips follow chance.
- missing suggestions: three directions nobody in this work has looked at, most promising first. Same label/text rules.
  1. label topic: read the whole answer. from_this_work: exact answer text matched only 17 of 30 pairs while first words matched 29 of 30; two completions continued after Yes or No (row 901b 'Yes, cows can get up after being tipped.' and row 3072b 'No. The top sirloin is a specific part of the sirloin'); parsing reads only the first generated position. text: parse the whole 16-token completion and see whether agreement drops when the whole answer, not only its first word, is counted.
  2. label topic: widen the Yes/No token classes. from_this_work: yes/no classes are fixed as 6 Yes and 6 No token ids under a strip-and-lowercase rule; the largest off-label remainders are mostly quoted answer forms and formatting tokens — row 373 residual mostly '\"No' at 0.00103 and '**' at 0.000335 (r 0.00187), row 897 residual mostly '**' at 0.00091 (r 0.00179), while overall mean remainder is 0.00048. text: inspect whether quoted answer forms such as \"No should count as No and whether widening the classes shrinks the measured off-label mass and gap.
  3. label topic: score answers against the gold keys. from_this_work: the 15 gold Yes and 15 gold No labels were used only to stratify the 30 items; correctness against gold labels was not computed; the single flip row 2298 has gold answer Yes. text: compare the 60 answers with BoolQ's gold keys and ask whether agreement and the flip relate to correct answers.

Remember: the suggestion text must contain the fact's own words (numbers, named choices) rather than repeating the label. Return valid JSON only.
```

### [3] SYSTEM-USER prompt · 2027-01-01 14:42:03 UTC

```
You are repairing reader-facing text for the same decision-card version. Return a JSON object with only the keys listed below (the repaired fields). Do not include ids, file names, code names, or names the project gave its parts. Do not include any claim not in the facts.

=== SHARED WRITING RULES (follow word for word) ===
Write for a clever person from outside this project who has one minute, so that somebody who knows nothing of this project can retell any version after one reading.
- Two to six sentences in each field, one thought in each sentence. Keep whole sentences with their small words; never squeeze one until it reads like a note. A whole version fits on the screen of a phone. This is how long a field is: "We think people remember more when they write by hand, because a slow hand forces them to choose. Somebody who types takes down every word; somebody who writes keeps the point." A check speaks up only when a text is far too long: never count words, neither in your head nor with a script, and never look for another example only because it is shorter.
- The card holds far less than you know. What did not fit is not lost: it stands in the files.
Plain professional language: a good engineer explaining work to a colleague from another field.
A sentence read alone still says what it is about: name the thing again, not "this", "it", "they" or "the former".
One word for one thing everywhere in the text, same word in its figures; repeating a word is right, a synonym is a mistake.
A term is defined where it first appears, in brackets directly after it: trigrams (three characters in a row). The definition must help somebody who never heard the word.
Beside a figure, the text goes through all its numbered parts in order, naming each where talked about.
A concrete example carries the explanation, the figure's own where there is one.
Told calmly, in the order things happen: no hook, no suspense, no "However" turn.
- No abbreviation the card has not spelled out. Name a thing by what it does, and say in full what happens. Bad: "Motor load gates encoding below ceiling." Good: "Writing by hand is slow, so people keep only what matters, and that is what they remember."
- Say what it is rather than how good it is. No "novel", "powerful", "comprehensive", "crucial".
- Use the real thing: the actual word, case or number instead of "various settings".
- Give each failed check in the material one by one, with its own reason; never join two failed checks into one sentence.
- At most one number in a field: the one that carries the point, rounded so that a person can remember, with what it counts. No ranges, no lists of numbers. `explanation` may hold one or two numbers for each chart part it names, `setup` and `how_sure` up to four, each with what it counts. A decimal number in a card has at most 8 significant digits; round a longer one to a number a reader can check.
- No ids, file names, code names or names the project gave its parts.
- The title is the finding itself as measured, 8 to 16 words, never a question.
- Say it the way you would across a table. Bad: "A causal investigation of modality-dependent retention dynamics." Good: "People remember more when they write by hand."

Also field rules:
- outcome_why: ONE sentence of at most 12 words, with the numbers that decided the result label, written plainly from the result files; never words from the user's request or chat.
- explanation: about 100 words (aim 95-112). The version HAS a chart: one or two opening sentences saying what is compared or claimed (never "the figure", no sentence starts with "it"), then exactly four lines starting "(1) ", "(2) ", "(3) ", "(4) " in chart order, each naming the chart tick label EXACTLY as given below and saying what is seen there with AT MOST TWO numbers each; the last numbered line also says what it means for the idea; no unnumbered trailing sentence.
- setup: 50 to 70 words. What was done so the reader could draw it; the last sentence says why that answers the question. Use at most FOUR numeric figures in this field, each with what it counts (spell small counts such as thirty if that helps).
- what_it_means: 40 to 60 words. What we now believe about the idea and what stays open. Use at most ONE numeric figure in this field.
- how_sure: 50 to 80 words. Cases, repeats, spread, and what could still explain it otherwise, only from the files. Use at most FOUR numeric figures in this field, each with what it counts.
- figure_message: ONE sentence saying what a person must see in the picture; read by screen readers, shown in the large view, not printed under the chart; no "see the figure"; use NO numbers (or at most one).
- Suggestion objects: "label" is 1 to 5 words starting with a verb; "text" is ONE short sentence of at most 45 words, longer than the label, and MUST NOT repeat any phrase from its own label (together they read "Label: text"); it must say what to do or where to look and be specific to this work, so it would NOT work for a bus timetable.

=== THE VERSION'S FIGURE (chart facts, in order) ===
Chart is a forest of four rows: each row shows observed minus expected count and a ±2 SD interval (spread of summed chances) as a horizontal bar with a dot; a row whose interval includes zero is hollow grey, one whose interval excludes zero is filled blue. Axis name "Count gap", unit count; note above chart "± 2 SD, sum of chances". Printed annotations and exact tick labels:
(1) tick label "(1) Yes answers vs recorded sum": value -3.5, interval [-6.7, -0.3], wholly below zero, filled blue — observed 25 Yes answers against 28.5 expected from recorded Yes chance sums.
(2) tick label "(2) No answers vs recorded sum": value 3.5, interval [0.3, 6.7], wholly above zero, filled blue — observed 35 No answers against 31.5 expected from recorded No chance sums.
(3) tick label "(3) Flips vs Yes or No chance": value -1.6, interval [-4.3, 1.2], crosses zero, hollow grey — observed 1 flip against 2.57 predicted from recorded Yes and No chances.
(4) tick label "(4) Flips vs non-Yes as No": value -1.6, interval [-4.3, 1.2], crosses zero, hollow grey — observed 1 exactly-one-Yes pair against 2.58 predicted when every non-Yes token is treated as No; the two predictions differ by only 0.007 flips.

=== FACTS (closed list; every claim may only come from these) ===
- BoolQ validation has 3,270 rows with 2,033 gold Yes and 1,237 gold No answers, pinned at revision 35b264d03638db9f4ce671b711558bf7ff0f80d5; a fixed SHA-256 seed draw selected 30 rows stratified 15 gold Yes and 15 gold No.
- The 30 prompts and Yes/No token classes were fixed before any call; the two prompt copies per item are byte-identical (verified by SHA-256, maximum 1,263 bytes), and the prompt is a single message 'Passage: ... Question: ... Answer only Yes or No.'; no BoolQ download or tokenizer load occurred in this experiment.
- Each item was sent twice byte-identically to mistralai/mistral-nemo through OpenRouter pinned to Parasail's fp8 endpoint with no fallbacks; all 60 paid calls returned provider Parasail. Settings were temperature 1.0, top_p 1.0, maximum 16 output tokens, logprobs with 20 listed first-token candidates, and no penalties or filters; 4 pairs (8 calls) ran as a pilot and 26 pairs (52 calls) followed.
- The Yes and No classes were fixed from the tokenizer before any call: 6 Yes token ids and 6 No token ids whose decoded text, after stripping surrounding whitespace and trailing punctuation, lowercases to yes or no (vocabulary of 131,072 ids).
- Parsing reads only the first generated position: the recorded Yes chance y and No chance n are sums of listed probabilities over Yes-class and No-class entries among the 20 listed first-token candidates; a missing class is null, never zero; off-label remainder r=1-y-n is accepted only on calls passing the listed-mass audit.
- The audit sums listed probability over all 20 entries into listed mass L, takes unlisted tail T=1-L, and passes only when both classes appear and T is at most 0.01; all 60 calls passed with 0 failures, the largest tail was 0.00036, all 60 calls had 20 entries, the sampled token was first in all 60 and matched its listed probability, 0 calls missed a class, 0 sampled invalid first tokens appeared, and all 30 items were usable audited items.
- All 60 paid calls succeeded and all were pinned to Parasail; recorded spend was $0.00028 (9,166 prompt tokens and 169 completion tokens at $0.0300 per million for input and output), far under the $0.10 cap; the conservative worst-case bound for 60 calls is $0.0023.
- Accepted off-label remainder per call ranged from 0.00005 to 0.0021 with mean 0.00048; summed r over 60 calls was 0.0286 against summed y 28.5 and summed n 31.5, so off-label mass is about 0.05% of the label mass.
- Realized first-token labels over 60 calls were 25 Yes and 35 No; 29 of 30 item pairs got the same first-token label twice (96.7%, Wilson 95% interval 83.3% to 99.4%), 29 pairs got the same first sampled token, 17 of 30 pairs got the same answer text (56.7%, interval 39.2% to 72.6%), and pair outcomes were 17 No+No, 12 Yes+Yes, 1 Yes+No.
- The single flip is row 2298, question 'can it rain if there are no clouds' (gold answer Yes): call a sampled Yes ('Yes'), call b sampled No ('No.'); in call b the recorded No chance was 0.042 while the recorded Yes chance was 0.958, and this rare No draw accounts for 0.958 of the 3.5 Yes shortfall.
- Two of 60 completions had extra words after Yes or No: row 901 call b 'Yes, cows can get up after being tipped.' and row 3072 call b 'No. The top sirloin is a specific part of the sirloin'; the first-token parse does not check whether the whole completion says only Yes or No.
- Marginal check: Yes answers 25 against recorded Yes sum 28.5, difference -3.5 answers, SD 1.6 (z -2.18), the 2 SD interval -6.7 to -0.3 lies wholly below zero; No answers 35 against recorded No sum 31.5, difference +3.5 answers, SD 1.6 (z +2.19), the 2 SD interval 0.3 to 6.7 lies wholly above zero; both depart beyond 2 SD, so the verdict is contradicted on these two marginal checks.
- Invalid first tokens on audit-pass calls were 0 against summed off-label remainder 0.0286, SD 0.17 (z -0.17), within 2 SD.
- Pair checks: observed flips K=1 against predicted 2.57 (difference -1.57, SD 1.38, z -1.14, 2 SD interval -4.3 to 1.2 crosses zero); exactly-one-sampled-Yes pairs C_comp=1 against prediction 2.58 from treating every non-Yes token as No (difference -1.58, SD 1.38, z -1.15, interval -4.3 to 1.2 crosses zero); off-label-involving pairs E_off=0 against predicted gap D=0.0072 (difference -0.0072, SD 0.085, z -0.085, interval -0.18 to 0.16 crosses zero); predicted gap D equals 2.58-2.57=0.0072; all pair-level tests stay within 2 SD.
- The off-label-involving pair event counts pairs with one sampled Yes and one sampled invalid first token; the exactly-one-Yes pair count counts pairs with exactly one sampled Yes when every non-Yes token is treated as No; an observed flip counts a pair with one sampled Yes and one sampled No; E_off equals C_comp minus K.
- Verdict: contradicted on the two marginal departures only; decisive off-label and invalid contradiction flags are false; the secondary flip check K against predicted 2.57 is consistent; precedence is cannot tell, then contradicted, then no difference, then consistent.
- Highest predicted flip chances were rows 20 (0.488), 85 (0.372) and 993 (0.372), and none flipped; the flip came on row 2298 whose predicted chance was 0.072, so the flips did not concentrate on the largest chances; row 85 both calls also sampled No when recorded No chances were 0.22 and 0.27.
- Random redraws from the recorded chances (seed 20270101) gave 28 Yes, 32 No, 2 flips, 2 exactly-one-Yes pairs, 0 off-label pairs and no departures, so the contradiction did not reproduce; over seeds 1 to 200, 11 of 200 redraws had any marginal departure and 189 did not.
- Shuffling the actual sampled Yes/No labels across call slots gave 13 flips and 13 exactly-one-Yes pairs with pair departures (z 7.58 and 7.56), while Yes/No totals stayed 25 and 35 and off-label pairs stayed 0; the file calls this permutation uninformative for the off-label gap.
- Checks passed: an independent output verifier passed 24 of 24, offline contract self-tests passed 33 of 33, dataset verification passed, the pilot gate passed, schema validation of full, mini and preview outputs passed, and an independent recomputation found 0 mismatches.
- Limitations stated in the files: one model (mistralai/mistral-nemo), one Parasail fp8 endpoint, one benchmark (BoolQ validation), 30 items with 2 calls each; the stratified 15 Yes/15 No draw is not BoolQ's 62%/38% prevalence and is not a dataset-wide rate; a 2 SD band is weak confirmation; the full-vocabulary reading of tail and remainder is conditional on Parasail matching stock vLLM raw_logprobs defaults; correctness against gold labels was not computed; fp8 results may not transfer to fp16 or other providers.
- Documentation audit facts: OpenRouter defines logprobs as log probabilities of each output token and top_logprobs as the number of most likely tokens (0 to 20); OpenAI's schema assigns a sentinel when the sampled token is outside the top list, and stock vLLM can place the sampled token first and displace the lowest listed candidate; Parasail names vLLM as its engine and supports its parameters; stock vLLM defaults the logprob mode to raw logprobs, so at temperature 1.0, top_p 1.0 and no penalties raw logits equal the post-temperature softmax; no vendor states returned logprobs are full-vocabulary post-softmax odds, and Parasail does not document the logprob mode.
- Price snapshot of 2027-01-01: mistral-nemo catalog $0.0290 per million input and $0.0300 per million output; Parasail fp8 $0.0300 per million for both; context window 131,072 tokens across six listed endpoints; OpenRouter's model default temperature 0.3 is overridden by explicit temperature 1.0.
- Expected by the idea: the observed flip count should sit within about two Poisson-binomial SD of the sum of two-label chances (2.57 here), and the complement sum (2.58 here) should exceed it by the predicted off-label gap 0.0072; flipped items should have the largest flip chances; if off-label remainder is near zero the two rules coincide; cannot tell if fewer than 24 usable audited items remain, the provider pin fails, log-probs are absent, or more than 10 readable calls miss a class.
- The documentation audit's gaps: OpenRouter, Parasail and Mistral do not state that returned log probabilities are full-vocabulary post-softmax odds; Parasail advertises logprobs and top_logprobs support without descriptions; OpenRouter's schema lacks OpenAI's sentinel caveat; Parasail does not guarantee raw logprobs as its runtime default; pilot verification was specified to check Parasail runtime behaviour.
- An earlier round 2 experiment asking where invalid first tokens come from stopped with an error and gave no result.

=== CURRENT TEXT AND FAULTS TO REPAIR ===
1. title. CURRENT: "Repeated yes-or-no questions got the same first-token answer 29 of 30 times, but recorded chances missed the answer totals"
FAULTS: 19 words, must be 8 to 16 words, no question mark. Keep the measured finding (29 of 30 same first-token answer; recorded Yes/No chances missed realized totals). Topic unchanged.

2. explanation. CURRENT: "Each of 30 questions was sent twice to the same language model endpoint, and the realized Yes and No counts are compared with sums of the model's own recorded answer chances. (1) Yes answers vs recorded sum: 25 Yes answers appeared against 28.5 expected from recorded Yes chances, a gap of -3.5 answers whose interval lies wholly below zero. (2) No answers vs recorded sum: 35 No answers appeared against 31.5 expected, a gap of +3.5 answers wholly above zero. (3) Flips vs Yes or No chance: 1 flip (a pair where the two calls gave different first-token labels) appeared against 2.57 predicted, and the interval crosses zero. (4) Flips vs non-Yes as No: 1 flip against 2.58 predicted when every non-Yes token counts as No, and the interval again crosses zero, so the off-label mass (answer tokens outside Yes and No) changes the flip prediction by only 0.007 flips and both predictions fit the observed count."
FAULTS: 157 words, must be about 100 (95-112); opening sentence has the number 30; each numbered part line carries 3 or more numbers while only one or two numbers per chart part are allowed; keep the exact tick labels "(1) Yes answers vs recorded sum", "(2) No answers vs recorded sum", "(3) Flips vs Yes or No chance", "(4) Flips vs non-Yes as No"; each line one or two numbers; last numbered line carries what it means for the idea. Topic: compare realized answer totals and flip counts with recorded-chance predictions and recorded sums; off-label mass is negligible (the two flip predictions differ by only 0.007 flips), so it cannot explain the disagreement; the Yes and No totals depart from recorded sums beyond the spread. Define "off-label mass" when it first appears (probability on tokens outside Yes and No).

3. setup. CURRENT: "Thirty BoolQ validation questions, 15 with gold answer Yes and 15 with gold answer No, were each sent twice as byte-identical prompts to Mistral-Nemo on a quantized endpoint at temperature 1.0, producing 60 calls. For each call the Yes chance and No chance are the summed listed probabilities over 6 recognized Yes forms and 6 recognized No forms among the 20 listed first-token candidates. Every call passed an audit requiring both word forms present and unlisted tail at most 0.01. Two byte-identical calls differ only by sampling, so comparing realized counts with recorded chances tests whether those chances describe the draws."
FAULTS: 101 words, must be 50 to 70; more than four numeric figures (15, 15, 1.0, 60, 6, 6, 20, 0.01); allowed at most four numeric figures each with what it counts. Name the endpoint provider plainly (Parasail eight-bit floating-point endpoint through OpenRouter); include the prompt form and recorded-chance definition; last sentence says why this answers the question. Topic unchanged.

4. what_it_means. CURRENT: "The off-label mass per call averaged 0.00048, too small to separate the two flip predictions, and the observed 1 flip sits within spread of both. The realized Yes and No totals depart from recorded sums by about 3.5 answers each beyond the spread, so the recorded chances undercount No and overcount Yes in this sample. Whether chance alone or the quantized endpoint explains those totals stays open, and only one model, one endpoint, and 30 items were tested."
FAULTS: 78 words, must be 40 to 60; has four numeric figures (0.00048, 1, 3.5, 30) but this field allows at most ONE number. Rewrite with at most one numeric figure (e.g. keep 0.00048 per call) and describe the totals without extra figures; keep the points: off-label mass too small to separate the two flip rules, the single observed flip fits both, the realized totals miss the recorded sums beyond the spread, whether chance or the eight-bit endpoint explains this is open, only one model/endpoint and a small stratified sample.

5. how_sure. CURRENT: "All 60 calls succeeded on the pinned endpoint and all 60 passed the audit, leaving 30 usable items. The spread on answer totals is about 1.6 answers and on flips about 1.4 flips. Only the two answer-total gaps cross the 2 standard-deviation band, at 3.5 answers each. Among 200 simulated redraws from the recorded chances, 11 showed a departure of this size, so chance alone produces the same pattern roughly 1 in 18 times. A single model, single quantized endpoint, and stratified 30-item draw limit how far the result carries."
FAULTS: 90 words, must be 50 to 80; more than four numeric figures (60, 60, 30, 1.6, 1.4, 2, 3.5, 200, 11, 1, 18, 30); allowed at most four numeric figures each with what it counts. Also "1 in 18 times" adds a derived extra figure; drop it. Keep: thirty items, two calls each, 60 calls all succeeded and pinned to Parasail, all passed audit with largest tail 0.00036 and thirty usable items; spreads about 1.6 answers and 1.4 flips; only the two answer totals cross the two-spread band by 3.5 answers; 11 of 200 redraws from recorded chances show such a departure; exact text matched 17 of 30; single model, eight-bit endpoint, stratified BoolQ draw limit. Topic unchanged.

6. outcome_why. CURRENT: "Recorded chances missed answer totals by 3.5 each, but the predicted off-label gain was only 0.007 flips."
FAULTS: 17 words, must be at most 12 words, one sentence, with the numbers that decided the weak-negative label. Keep the off-label gain 0.007 flips and the missed totals 3.5.

7. figure_message. CURRENT: "The two answer-total rows show filled intervals lying entirely away from zero at gaps of 3.5 answers, while the two flip-count rows show hollow intervals crossing zero around an observed gap near -1.6 flips."
FAULTS: contains two numeric figures (3.5, -1.6); this field allows at most one number (prefer none). One sentence, no "see the figure". Keep what must be seen: the two answer totals lie entirely outside their spreads around zero while the two flip predictions sit almost equal and their intervals cross zero around the observed flip.

8. improve[0]. CURRENT label: "Send more calls per question"; text: "The Yes total 25 against expected 28.5 sits just past the 2 standard-deviation band in one 60-call sample, and only 11 of 200 redraws from recorded chances show any marginal departure, so running many more calls per question would separate chance from endpoint behaviour."
FAULT: the text repeats the label phrase "more calls per question"; label must start with a verb (it does), text at most 45 words (it has 44), one sentence. Rewrite the text without repeating the label; keep the facts: Yes total 25 vs expected 28.5, No total 35 vs 31.5, gaps just past the two-spread band in one 60-call sample, only 11 of 200 redraws from recorded chances show a marginal departure; the action is to run many more calls per question to separate chance from endpoint behaviour.

9. improve[1]. CURRENT label: "Test a non-quantized endpoint"; text: "All 60 calls used a single quantized endpoint whose logprob mode is not documented to match the stock inference-engine default, so running the same prompts on a non-quantized endpoint would show whether the 3.5-answer gaps disappear or belong to quantization."
FAULT: text repeats the label phrase "non-quantized endpoint"; "logprob mode" is jargon. Keep label 4 words; text at most 45 words, one sentence, no label phrase repeated. Facts: all 60 calls used Parasail fp8; vendor docs do not say returned probabilities are the model's full-vocabulary sampling odds or that Parasail's runtime uses the stock engine raw probability default; the realized totals miss recorded sums by 3.5 answers each (25 vs 28.5 and 35 vs 31.5); action: run the same prompts on a full-precision or other cheap model endpoint and see whether those gaps disappear or belong to the eight-bit endpoint.

10. improve[2]. CURRENT label: "Repeat the high-chance items"; text: "Three items had predicted flip chances of 0.488, 0.372 and 0.372 yet none flipped, while the single flip came at predicted chance 0.072, so sending those high-chance items many more times would show whether flips follow their predicted chances."
FAULT: text repeats the label phrase "high-chance items"; text 39 words, one sentence. Rewrite without repeating; keep rows 20, 85, 993 chances 0.488, 0.372, 0.372 with no flip, the single flip at row 2298 chance 0.072, observed flips 1 against predicted 2.57; action: send those rows more times to see whether flips follow chance.

11. missing[1]. CURRENT label: "Widen the answer token classes"; text: "The 6 Yes and 6 No token forms were fixed by a strip-and-lowercase rule, but some off-label remainder consists of quoted answer forms such as a No token preceded by a quotation mark, so inspecting whether those forms belong in the No class would show if the measured off-label mass and gap shrink."
FAULT: text is 53 words, must be at most 45, one sentence. Keep label 5 words; keep facts: six Yes and six No token forms fixed by strip-and-lowercase; largest remainders come from a quoted No on row 373 (0.00103) and '**' formatting tokens on row 897 (0.00091, with row 897 residual 0.00179) while mean remainder is 0.00048; check whether quoted answer forms belong in the No class and whether the measured off-label mass and gap shrink. No label phrase repeated.

=== OUTPUT ===
Return JSON with keys: title, explanation, setup, what_it_means, how_sure, outcome_why, figure_message, improve (array of 3 objects label/text), missing (array of 3 objects label/text), where the three improve entries are the repaired versions of items 8-10 and the three missing entries are your repaired version of item 11 plus the two missing entries whose current text is GOOD and must be kept verbatim:
- missing[0] label "Parse the whole completion", text "First-token labels matched on 29 of 30 pairs but exact answer text matched on only 17 of 30, and two completions continued past the first word, so parsing all 16 output tokens would show whether agreement drops when the whole answer is counted."
- missing[2] label "Score answers against gold labels", text "The 15 gold-Yes and 15 gold-No labels were used only to stratify the draw, and correctness was not computed, so comparing the 60 realized answers with BoolQ gold keys would show whether the single flip on a gold-Yes item relates to answer correctness."
Return valid JSON only.
```

### [4] SYSTEM-USER prompt · 2027-01-01 14:46:02 UTC

```
This session is being continued from a previous conversation that ran out of context. The summary below covers the earlier portion of the conversation.

<system-reminder>
<tools-used-before-summary>Agent, Bash, Read</tools-used-before-summary>
</system-reminder>
Summary:
1. Primary Request and Intent:
   - Task: prepare the "Choose Artifacts" card for candidate `a1` (one candidate only). The person sees what the experiment found and decides whether testing ends here (result as paper's heart) or ... [truncated, 47920 chars total]
```
