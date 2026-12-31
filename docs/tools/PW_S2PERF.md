# Step 2 time to a selectable raster offer

[PW-S2PERF-A](https://github.com/venomenon328/picross/issues/1506#issuecomment-8257445817) measures the local work behind [V2_2](../production/cards/V2_2.md) before [#1518](https://github.com/venomenon328/picross/issues/1518). The reference ends at a verified six-way offer. User response, detail review, choice and downstream work are outside it.

## What the public record establishes

On 2026-12-29 the [Singzikade history](https://github.com/venomenon328/picross/commits/b13d54d69260abf4d2188921e0e067571bc00f9c/content/authoring/pz-singzikade/current/record.json) keeps v5, `pw-raster/v2`, source `766d98801`, reveal-3 and commission revision 1 across these nine published states. This is visible step 2 ([wire step3](PW_REMOTE.md#four-step-wire)). The state string remains `reveal_review`. Read the parent, timestamp and full message with `git log -9 --format="%H %P %cI %B" b13d54d69 -- content/authoring/pz-singzikade/current/record.json`. Convert the +01:00 offset to UTC. The linked commits give the full `PW-Remote:` values. D shows the first 12 of 64 hex digits of a request digest, U the image order UUID.

| UTC commit | Commit | Marker | New observable result | Since previous | Claim commit UTC | Work check created UTC |
|---|---|---|---|---:|---|---|
|21:25:28|[0fcc40173](https://github.com/venomenon328/picross/commit/0fcc40173298545970539997e55695b83c0d0ab9)|D `293fb3ee8622`|Bound mono corridor, no drafts|4:18 from decision timestamp 21:21:10|[21:24:14](https://github.com/venomenon328/picross/actions/runs/52616946199)|[21:25:34](https://github.com/venomenon328/picross/actions/runs/52617152923)|
|21:31:09|[fc45873d0](https://github.com/venomenon328/picross/commit/fc45873d0f5fd476db8c068b6422261caeb361d8)|D `ca469e07f901`|Two direct|5:41|[21:29:45](https://github.com/venomenon328/picross/actions/runs/52617849422)|[21:31:15](https://github.com/venomenon328/picross/actions/runs/52618107821)|
|21:48:29|[1428c8a10](https://github.com/venomenon328/picross/commit/1428c8a104cf3f078348f731e34f69ef7def0292)|U `2262d29d-08db-4768-bd19-ddc4c1a1e748`|Both templates|17:20|[21:48:02](https://github.com/venomenon328/picross/actions/runs/52620937926)|[21:48:37](https://github.com/venomenon328/picross/actions/runs/52621017253)|
|21:53:30|[3694e04e3](https://github.com/venomenon328/picross/commit/3694e04e37a046f0207895348bbdbd94535b38d5)|D `a9df95314b7d`|A1–2|5:01|[21:52:48](https://github.com/venomenon328/picross/actions/runs/52621720668)|[21:53:35](https://github.com/venomenon328/picross/actions/runs/52621836273)|
|21:57:26|[6bc4e5af6](https://github.com/venomenon328/picross/commit/6bc4e5af64529331386fe4507f3cedc9649f7cbf)|D `a28d595c8d5f`|B1–2|3:56|[21:56:44](https://github.com/venomenon328/picross/actions/runs/52622365736)|[21:57:31](https://github.com/venomenon328/picross/actions/runs/52622475317)|
|22:01:54|[d0618e83c](https://github.com/venomenon328/picross/commit/d0618e83cd860f054da618aa0f337998bda7824d)|D `773d401a388b`|A3|4:28|[22:01:21](https://github.com/venomenon328/picross/actions/runs/52623127423)|[22:02:00](https://github.com/venomenon328/picross/actions/runs/52623219367)|
|22:06:11|[32c79d110](https://github.com/venomenon328/picross/commit/32c79d11068101f2b4b3a0bce1c5389f266e1f41)|D `9004807dac19`|A4–7|4:17|[22:05:08](https://github.com/venomenon328/picross/actions/runs/52623762553)|[22:06:16](https://github.com/venomenon328/picross/actions/runs/52623951699)|
|22:10:16|[ff6511655](https://github.com/venomenon328/picross/commit/ff6511655685418ead512b7aded9f19ef5a42761)|D `d63fe2cf35f9`|11 screenings, A2/3/5/6/7 rejected|4:05|[22:09:38](https://github.com/venomenon328/picross/actions/runs/52624525006)|[22:10:21](https://github.com/venomenon328/picross/actions/runs/52624633183)|
|22:15:04|[b13d54d69](https://github.com/venomenon328/picross/commit/b13d54d69260abf4d2188921e0e067571bc00f9c)|D `163830e62486`|B1, D2, D1, A1, A4, B2 shortlisted|4:48|[22:14:24](https://github.com/venomenon328/picross/actions/runs/52625327814)|[22:15:15](https://github.com/venomenon328/picross/actions/runs/52625443269)|

Thus 49:36 from bound state, 53:54 from recorded choice, including 17:38 after B2. The extra five precede any saved screening. Their trigger is unknown. All eleven have proof and difficulty references. The 49 references include 3 reveals, 2 templates and 44 raster files. Referenced sizes (e.g. 2,364,306 B for reveal-3) cannot establish actual reads or transfers. Consumption was 11/20 attempts, 0/5 repair rounds and 0/4 image corrections.

The [publisher](https://github.com/venomenon328/picross/blob/766d98801f3ad91c6f681c47c32fc643789f86a2/tools/work_publish.py#L1121-L1124) writes `remote_request['id']`. The [remote path](https://github.com/venomenon328/picross/blob/766d98801f3ad91c6f681c47c32fc643789f86a2/tools/production_remote.py#L322) computes `digest(req)` and [passes it to publication](https://github.com/venomenon328/picross/blob/766d98801f3ad91c6f681c47c32fc643789f86a2/tools/production_remote.py#L661-L680). This identifies the request separately from its [envelope digest](https://github.com/venomenon328/picross/blob/766d98801f3ad91c6f681c47c32fc643789f86a2/tools/production_remote.py#L816). The [local inbox writer](https://github.com/venomenon328/picross/blob/766d98801f3ad91c6f681c47c32fc643789f86a2/tools/production_workspace/inbox_writer.py#L388-L395) passes `order['request_id']` for the template import. All nine markers differ. Within the 17:20 gap, the template claim commit precedes the work commit by 27 s. Neither interval measures image creation or intake. All eleven [screening entries](https://github.com/venomenon328/picross/blob/ff6511655685418ead512b7aded9f19ef5a42761/content/authoring/pz-singzikade/current/record.json) declare `22:07:05Z`, 3:11 before their commit. This is a declared timestamp only.

On 2026-12-31 the [Actions query](https://api.github.com/repos/venomenon328/picross/actions/runs?created=2026-12-29T21:21:10Z..2026-12-29T22:30:00Z&per_page=100) returned 58 runs. Both linked columns use successful push checks (`work-growth.yml`). Match `content/pw/pz-singzikade` by exact work SHA and message. For each `work-prod-control/job/1381196633/pz-singzikade` check, the [claim message](https://github.com/venomenon328/picross/blob/766d98801f3ad91c6f681c47c32fc643789f86a2/tools/work_publish.py#L667-L679) names that work commit's parent in `PW-Catalog-Publish`. The claim commits themselves have main parent `766d98801` for the first two, then [24d49ae26](https://github.com/venomenon328/picross/commit/24d49ae26e762a105faf70626a81a3ce8fce49c7). The three publisher, remote and inbox files are identical at both bases.

No matching remote request ref push or [PW remote worker](https://github.com/venomenon328/picross/blob/766d98801f3ad91c6f681c47c32fc643789f86a2/.github/workflows/pw-remote.yml#L1-L7) appeared in this window. The [PW release](https://github.com/venomenon328/picross/actions/runs/52618221047), [editor release](https://github.com/venomenon328/picross/actions/runs/52618221197) and [game installer](https://github.com/venomenon328/picross/actions/runs/52618221375) runs target main. They provide no evidence of local starts. These checks cannot identify the execution host, recover request bodies or time the Codex session, individual requests, retries, model work, queue, push/readback, waits or updater activity. Do not add check durations to the commit gaps. [#1505's remote inventory](https://github.com/venomenon328/picross/issues/1505#issuecomment-8226866869) independently identifies this same head and leaves local receipt unresolved. Separately, [#1520's v1 Windows diagnostic](https://github.com/venomenon328/picross/pull/1524#issuecomment-8255470451) reduced five requests from 5,268,532 to 1,056,293 Git pack bytes with unchanged original responses. Overlapping ranges (90.442–99.749 vs 90.093–91.719 s) and additional inconsistent runs preclude a reliable time saving or subtraction here.

## Repeat the local comparison

Use [acb7e6366](https://github.com/venomenon328/picross/commit/acb7e63665fdef6cbb8bdf88f1c08d8f309a930f), Windows 11 build 26300 x64, AMD family 25 model 33 stepping 0, CPython 3.13.14, Pillow 12.3.0 and Git 2.55.0.windows.3. From the checkout, place a disposable driver in an owned sibling directory with TEMP and TMP there. Run with assertions enabled.

```powershell
$env:PYTHONPATH="$PWD;$PWD/tools"
$env:PYTHONDONTWRITEBYTECODE="1"
python -c "from tools.test_production_remote import SyntheticOfferTests,fixtures; import PIL; print(PIL.__version__)"
git --version
python ../bench.py N on
python ../bench.py Z on
```

Reconstruct the temporary driver as follows. Use [SyntheticOfferTests](../../tools/test_production_remote.py) for prepare/execute and [OfferIntakeTests](../../tests/puzzle_production/test_current_authoring.py) for local intake. Bypass the outer setup that would install templates early and limit attempts to eight. Start each fixture with the following setup.

```python
from tools.test_production_remote import SyntheticOfferTests, fixtures
s = SyntheticOfferTests()
f = s.case = fixtures.OfferIntakeTests()
f.setUp()
v = f.values()
for key, x in zip(("width", "height"), (15, 20)):
    v[key] = dict(kind="approximate", target=x, minimum=x-2, maximum=x+2)
f.values = lambda: v
r = s.root = f.root("worker")
f.start_offer(r)
```

1. Initialize a separate bare Git mirror under `f.stage` before timing. Use `finally: f.doCleanups()` for each fixture. Define `run(**kw)` as `s.execute(*s.prepare(**kw))` plus the Git check below. Start N or Z after binding, just before `d=f.direct_input(r)`. Keep its tested reveal, context, ink palette and protected (0,0). Replace only each draft's cells. For zero-based draft i and x=0…14, y=0…19 use `int(x <= (y+2)//2 + 3+i or y >= 17-i)`. Call `run(direct=d)`.
2. Read `raw=(r/f.path).read_bytes()`. Build A then B via `f.image(k,"black",json.loads(raw),k,pattern=[[int(x<n) for x in range(8)] for n in ns])` using row lengths 34456666 and 66655432 respectively. These 80×80 synthetic shapes exercise target/minimum previews and replay template assessments. Use `f.local(r,f.order(raw,images=images),raw)` then the Git check. No app or live intake.
3. Call `run(sweep=f.sweep_input(r,k,n))` with (A,2), (B,2). Z adds (A,1), (A,4) before screening to reproduce the observed attempt distribution. Use `sc=f.screening(run(sheet={}))`. In Z set outcome Verwerfen for exactly the five A IDs above. Submit `run(screening=sc)` then `run(shortlist=ids)` with d1, d2, sweep_a-1, sweep_a-2, sweep_b-1, sweep_b-2. Substitute sweep_a-4 for sweep_a-2 in Z. Stop after readback. The fixture puts d1 first and replays judgments. It tests bindings and technical parity only. The simple shapes, fixed feature, open dimensions at commission and small originals differ from the historical job.
4. After N time R alone from `run(status={})` entry to return, reopening the saved offer without mutation. Then time K from plan construction to replacement readback. Use `fixtures.fixed_plan(status,"d1","wing",solution,[(5,0)])` on d1's saved solution to extend its upper edge. Take `src=run(fixed=plan)["fixed_sources"]["wing"]`, then `run(fixed_screening=dict(source=src,screening=f.screening(run(sheet={}))))` and `run(fixed_shortlist=dict(source=src,shortlist=["wing"]+ids[1:]))`. This is a fixed correction, outside RP-5 search.
5. For each mutation including template intake, read local record bytes, pipe to `git hash-object -w --stdin` in r, feed the hex ID plus LF to `git pack-objects --stdout`, pipe the binary pack to `git unpack-objects -q` in the mirror and compare `git cat-file blob ID` there byte for byte. Use four synchronous subprocesses. No ref updates, remote service, claims or full history. The fixture reads real local payloads and supplies in-memory release metadata and original responses. Count every binary reply including repeats.

## Timing and checks

Run four serial rounds in order NZ, ZN, NZ, ZN, with one Python process per letter. Round 2 uses `off` instead of `on` for both controls. Cold means first fixture in that process, warm means second with fresh repositories and inputs. R and K inherit their N pass, so even cold R/K already have N's imports and files. No OS cache flush. Each worker call uses fresh order and predecessor bindings. Request UUIDs remain fresh.

Use `perf_counter_ns` at entry/return. Record parent launch through driver imports once per process outside fixture timing. For each timed call subtract the increase in accumulated child durations during it. Assign unwrapped wall to rest and require each nonnegative balance to close in ns. Controls retain outer clocks, byte counts, readback and assertions, dropping inner timers and hooks. Parent `process_time_ns` is separate active CPU, excluding Git and verifier children. Wall minus CPU includes child work, I/O and scheduling. No deliberate waits. Model generation, abstraction, matrix design, screening effort, human or service waits and network time remain unknown.

- Wrap the direct block, image pair creation (png), enclosing template block, individual initial sweeps, extra sweeps, fixed edit sequence, status, screening including sheet, and list. Include argument preparation inside direct, template, edit and screening. Sweep input and initial list construction fall in rest.
- Nest prepare (bind), transport callback (get), `production_offer._reopen` (open), `solver.solve`, `current_tools.raster` (cert), its `independent_verification` including fresh process start (verify), `catalog_analysis.analyze_single` (rate), and the Git round trip. Thus sweep and extra exclude nested solver, proof, rating, Git and reader work. Solve includes screening deductions and final solves. Uniqueness follows from complete deduction with independent verification and exact end comparison. No additional uniqueness search runs.
- Require ready, valid = shortlist, six conflict-free normalized matrices, two per source, no subset consent. Check all attempts for solved certification, orientation v3, expected screening and distinct definitions. Compare SHA-256 of UTF-8 Python default `json.dumps` of ID-sorted lists `[id, origin.kind, origin.source, definition_sha256, difficulty.rating_hash, screening]`. Keep 20/5/4 limits and zero repair/image use. Remove temporary driver and outputs after aggregation.

## Windows results, 2026-12-31

The series took 265.865 s including setup, teardown and controls. Process start through imports in seconds was 0.950, 0.879, 1.076 for N and 1.497, 0.939, 0.943 for Z. No second launch for warm. The table retains all observations. † marks deviations over 10% from the three-run median (descriptive only). Phase rows are arithmetic means across those three runs so their sums reproduce the mean wall within rounding. Zero means absent.

|Case|Wall s, run order|Median|Max−min|Control|Parent CPU s, same order|
|---|---|---:|---:|---:|---|
|N cold|9.162, 9.047, 9.583|9.162|0.536|8.913|6.234, 6.172, 6.500|
|N warm|9.826, 9.251, 9.374|9.374|0.575|8.836|6.625, 6.266, 6.203|
|Z cold|16.533, 15.703, 15.153|15.703|1.380|15.306|11.516, 11.203, 10.813|
|Z warm|15.823, 15.268, 17.331|15.823|2.064|15.795\*|11.266, 10.938, 12.234|
|R cold|0.308, 0.341†, 0.302|0.308|0.039|0.307|0.250, 0.250, 0.188|
|R warm|0.383, 0.313†, 0.356|0.356|0.070|0.294|0.281, 0.234, 0.250|
|K cold|4.652, 4.520, 4.695|4.652|0.175|4.528|3.516, 3.422, 3.563|
|K warm|5.189, 4.452, 4.909|4.909|0.737|4.458|3.969, 3.359, 3.734|

|Exclusive ms|N cold|N warm|Z cold|Z warm|R cold|R warm|K cold|K warm|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|direct|556.00|576.48|552.40|557.83|0.00|0.00|0.00|0.00|
|png|34.84|38.38|34.75|34.77|0.00|0.00|0.00|0.00|
|template|634.54|637.47|620.58|624.11|0.00|0.00|0.00|0.00|
|sweep|1552.10|1598.03|1590.47|1657.49|0.00|0.00|0.00|0.00|
|extra|0.00|0.00|2168.48|2164.01|0.00|0.00|0.00|0.00|
|edit|0.00|0.00|0.00|0.00|0.00|0.00|768.13|839.65|
|resume|0.00|0.00|0.00|0.00|217.23|232.28|0.00|0.00|
|screen|915.76|960.25|1364.21|1380.03|0.00|0.00|1006.81|1056.11|
|list|696.93|694.83|995.28|1020.86|0.00|0.00|736.33|769.80|
|bind|26.32|26.48|50.00|51.12|5.49|6.73|35.14|26.29|
|get|0.43|0.42|0.82|0.84|0.08|0.10|0.46|0.41|
|open|1180.79|1231.30|2331.44|2369.48|94.10|111.50|1115.45|1152.26|
|solve|94.01|90.36|171.94|181.00|0.00|0.00|2.38|2.49|
|cert|119.55|123.68|213.01|231.98|0.00|0.00|18.54|18.88|
|verify|1069.48|1081.84|1880.82|1945.08|0.00|0.00|204.50|196.68|
|rate|1328.30|1363.48|2380.42|2480.63|0.00|0.00|210.31|257.86|
|git|1053.62|1059.90|1438.97|1439.05|0.00|0.00|524.01|529.37|
|rest|1.27|1.04|2.63|2.38|0.07|0.06|0.01|0.01|
|total|9263.94|9483.95|15796.22|16140.64|316.97|350.67|4622.06|4849.79|

|Per instrumented run|N|Z|R|K|
|---|---:|---:|---:|---:|
|Attempts on record|6|11|6|7|
|Bind / open calls|6 / 12|8 / 16|1 / 1|4 / 7|
|Get calls / binary replies|124 / 118|246 / 238|29 / 28|128 / 124|
|Binary response B|634883|1378329|158577|712632|
|Git round trips|6|8|0|3|
|Record / pack B|77641 / 21308|138938 / 35544|0 / 0|64435 / 15810|
|Solve calls|43|79|0|1|
|Cert, verify, rate each|6|11|0|1|
|Screened revisions / lists|6 / 1|11 / 1|0 / 0|1 / 1|

All 24 measured balances closed. Signature prefixes were `0ef34832d2a7ef1e` (N and R), `7be7d3372c3226f0` (Z) and `7aaabfde7f9cc05e` (K). Separate fixture audits reproduced these signatures and checked normalized matrix keys across **all** attempts, corridor compliance and level 1 throughout. K retained d1 as wing's source. Every offer had six suitable, distinct entries and no subset. Z also had five rejected entries.

\* The first warm Z control passed structural checks but differed in signature (`789ade15d30ebbb4`), response bytes (1386306) and pack bytes (35566). Cause unresolved. Exclude it from timing equivalence. A repeat overlapping the separate audit matched both signatures at 19.087/18.334 s cold/warm, unsuitable for timing. A separate serial control matched both at 15.897/15.986 s. Compared with measured medians, matching controls differ by −0.538 to +0.194 s for N/Z and −0.451 to −0.001 s for K/R. With one initial control per state and visible scatter this cannot isolate timer overhead.

## Decision for the next comparison

Z adds 6.54 s cold and 6.45 s warm by difference of medians. The two extra A calls alone span 5.125–5.741 s cold and 5.028–6.290 s warm including nested work (already counted). Screening and reopening also handle more data. Z needs A4 for this replay's accepted set. Eliminating the additional attempts would change the result. Among Z's exclusive costs, both sweep groups together lead (~3.8 s), followed by rating and reopening (~2.3–2.5 s each), then independent verification (~1.9 s). None is proven avoidable. The local pack check measures a proxy for publication. It cannot price a live round trip.

No time target or optimization follows yet. First repeat Z with per-ID definition and rating hashes at each sweep boundary to locate the first divergent input or result. For #1518 compare identical direct predecessors and A/B bytes through ready readback on both paths. Isolate template intake, intermediate publication and re-open spans, retain the same proof, source, screening and limit checks and compare only matching outputs. To attribute the historical-scale delay would additionally require authorized, request-correlated monotonic start/end events for model work, handoffs, tool calls and waits on a future run. Keep overlapping time once and report unmatched intervals separately.
