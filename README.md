# Spica Mini GHSE – Trip-Planning Engine

Picks 2–3 places from a JSON input, decides the order to visit them, and gives a short reason for each step. No external APIs; distance via Haversine, travel time from a fixed walking speed.

## How to run

```bash
# use sample input, print result
python main.py

# your own input file
python main.py path/to/input.json

# save result to a file
python main.py path/to/input.json path/to/output.json
```

## Input and output

- **Input:** JSON with `user` (lat, lng, time_available_minutes, preferences, avoid, start_time) and `places` (id, name, type, lat, lng, avg_duration_minutes, crowd_level, open_from, open_to).
- **Output:** `sequence` (list of place IDs in order), `total_time_minutes`, `explanation` (one short reason per place).

## Project layout

- `main.py` – reads JSON, runs engine, prints or writes result
- `spica_engine/engine.py` – filter → score → sequence → explain
- `spica_engine/constraints.py` – open hours, avoid, time budget checks
- `spica_engine/distance.py` – haversine distance and travel time
- `spica_engine/explain.py` – builds the explanation text for each place
- `sample_input.json` – example input

## Required Explanation (README or comments)

### 1. constraints which mattered most in decision-making and why?

- **Time budget** – We only keep places where travel time + visit duration fits in `time_available_minutes`. So time is a hard filter first, then we use it again when we add up the full sequence (user → place1 → place2 → …). If a sequence goes over the budget we drop it.
- **Open hours** – A place has to be open at some point during the user’s window (from `start_time` to start_time + time_available). We only check overlap, not that we’d actually reach it before it closes. Still, it mattered because we don’t want to suggest places that are closed the whole time.
- **Avoid** – If the user says avoid "crowded", we skip any place with `crowd_level: "high"`. So avoid is a hard filter and we never recommend something they said to avoid.
- **Preferences** – We use them as soft scoring: e.g. coffee → boost cafe, walk → boost park, quiet → boost low-crowd. They don’t remove places but they decide which 2–3 we pick and in what order when we compare permutations.
- **Distance** – Closer places get a bit more score, so we tend to get shorter travel. We don’t minimise distance alone but it’s part of what makes a sequence “good”.

### 2. constraints I intentionally ignore or simplified

- **Exact timing per place** – We don’t check that when you visit in order, each place is still open when you’d get there. E.g. we might put a place that closes at 19:00 last and never check if you’d reach it before 19:00. We only check that the place’s open window overlaps the overall trip window.
- **travel** – We assume walking at 5 km/h and use straight-line (haversine) distance. No roads, traffic, or other transport.
- **here is what preferences mean** – We only map "coffee" → cafe and "walk" → park. We don’t handle other types or extra tags.
- **here is what avoid means** – We only implemented "crowded" → exclude high crowd. Other avoid words are ignored.

### 3. what would break if the number of places doubled?

- **Speed** – We take the top 6 places by score and try all permutations of 2 and 3. So with 12 places we still only look at 6. If we increased that (e.g. top 10), we’d have way more permutations (e.g. 10×9×8 for 3 places) and the program would get slower. If we tried every subset and every order over all places, doubling places would make that blow up and we’d need a different approach (e.g. greedy, or cap how many we consider).
- **places getting picked** – With more places, more can pass the filters. The “top 6” could change, so the final sequence could change even for the same user, but the logic itself wouldn’t break.
- **Deterministic** – We always tie-break by place ID, so same input still gives same output.

### 4. Approach for a friend group instead of a single user?

- **Preferences** – We’d need a rule for combining them: e.g. merge everyone’s preferences, or require a place to match at least N people, or make sure nobody strongly dislikes it. That would replace the single `user.preferences` in scoring.
- **Avoid** – Same idea: e.g. skip a place if any friend has it in avoid, or if it’s crowded and anyone avoids crowded.
- **Time** – Could use one shared time budget or the minimum across the group. Maybe add “person X has to leave by …” later.
- **Rest of the pipeline** – Filter → score → sequence → explain could stay the same; we’d just feed in combined or multi-user inputs. The explanation could say something like “chosen to balance coffee and quiet” when it’s a compromise.

## Optional extension (no code required)

If this were in a mobile app (e.g. React Native):

- **Where:** Server. App sends user + places, gets back the plan. Keeps logic updatable without app releases.
- **API:** POST `/plan` with `{ user, places }`, response `{ sequence, total_time_minutes, explanation }`.
- **Constraints:** Keep latency low (small candidate set, cache if needed). Offline: simple fallback (e.g. pick by distance). Errors: 4xx when no valid plan, 5xx with retry. Stateless: re-request when user changes anything.

