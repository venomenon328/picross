# Step 2 time to a selectable raster offer

## Scope for the integrated comparison

Measure the [new production route](PW_FLOW.md#production-route) with matched inputs, outcomes, corrections and recovery. Keep time to a selectable offer distinct from the full run. Attribute Codex model work, tool launches, original transfers, handoffs, waits and retries separately from PW/Git completion, CI and confirmed integration. Count overlaps once, distinguish estimates from observations and leave missing intervals unknown. Include creative token cost and verify that completion invokes no model. No new ChatGPT worker comparison is required. Earlier measurements retain their original scope.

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

## Paired Windows comparison after PW-INTERN-A

[PW-S2PERF-B](https://github.com/venomenon328/picross/issues/1506#issuecomment-8282086654) compares **R**, the existing isolated intake, with **I**, the [private core](../../tools/puzzle_production/README.md#private-first-offer-pw-intern-a). Here R denotes the whole reference route. Package A used R for its resume probe. Run both on [e41490f12](https://github.com/venomenon328/picross/commit/e41490f1222a81f333e27a4f28becae78438b9de) with A's Windows versions and an isolated Pillow environment. The results above remain the earlier baseline with different boundaries.

### Inputs and execution

Use [A's fixture](#repeat-the-local-comparison) and the [v5 recipe and full hash rows](https://github.com/venomenon328/picross/pull/1527#issuecomment-8280956181). Reconstruct disposable drivers outside the checkout. Use a sibling `t` folder for drivers and TEMP/TMP. Keep A's PYTHONPATH and bytecode settings. The driver names below denote the operations specified here.

```powershell
$env:GIT_AUTHOR_DATE=$env:GIT_COMMITTER_DATE='2026-12-26T09:00:00Z'
python ../t/b.py init
python ../t/q.py diag
python ../t/qm.py main
```

1. Following `OfferIntakeTests.internal_order`, reproduce the main pin and editorial fixture before `start_offer`. Apply A's axes and cells, use `execute_offer` for direct. Freeze one checked synthetic repository, the two image rows and PNGs. Require the exact direct, A and B hashes from #1527 (`2683101db968`, `d57fe9e4c40d`, `4e8221acdb0d`). Copy afresh per observation. **L** uses that local copy. For **H**, call `transport(raw, seed)`, write each original again from its synthetic binary reply after SHA verification and supply the published bytes, publication pin and reader alongside the local pin. Keep those replies tied to the direct predecessor. Prepare R's empty bare mirror outside timing.
2. Start both clocks **before** constructing the route order, with all inputs available. R calls `build_offer` with motif order and staged local PNGs. For each subsequent operation use `operation` + `production_offer.local` on L or `SyntheticOfferTests.prepare/execute` with fresh synthetic responses on H. After each mutation including intake perform A's four-command record pack and byte comparison. I calls `production_internal.run` with `synthetic=True`, no phase, both `template(slot)` designs, zero image corrections and PNG map on first entry only. Carry the original order and predecessor throughout. No publication on I.
3. Keep A's sweep order, counts, verdicts and explicit ordered shortlist. I takes `extra=[]` for N and `[dict(slot='A',count=n) for n in (1,4)]` for Z. Bind each response to the returned `record_sha256`. After listing, independently reopen via R status or I run without response. Stop after checking the returned offer and reading and hashing the saved files again. Exclude teardown, process setup, matrix design and PNG creation. Use fresh UUIDs except on continuation.
4. Capture each growing `raster_offers.reopen_checked` result. In record order verify file bytes against their references and extract ID, definition SHA, rating hash, proof SHA, preview SHA and difficulty SHA. Require exactly rows 1–4, 1–6, then in Z 1–7 and 1–11 of #1527, with unchanged prefixes through readback. Require its sheet and record hashes too. Compare candidate revisions, origins, verdicts, selections, corridor, offer, limits, usage and normalized matrices. Check certified solved proofs, orientation v3, six different eligible entries in order (direct, A and B twice each), d1 first, ready without conflict, subset or raster choice. Expect N 6/0/0 and Z 11/0/0 against 20/5/4. Use the first different input or row to locate a mismatch. A matching ID alone proves nothing.

### Sampling and accounting

Run diagnosis first, then serial rounds 1–4. Odd rounds visit NL, ZH, NH, ZL, even rounds reverse that order. Instrument rounds 1, 3, 4 in RI, IR, RI order. Round 2 is an additional IR control with only outer clocks, fault and equality observations and byte accounting. One fresh interpreter per route and cell per round, cold then warm on separate copies, no OS cache flush. Stop a driver after 300 s, retain failed first observations and label any repeats separately. Never replace a pair. Compare only two matching, error-free observations in the same round, case, origin and temperature. Report median and range of I minus R, mark route walls over 10% from their three-run median in either direction. Treat fewer than three pairs as incomplete. A single control cannot isolate measurement overhead.

Use A's exclusive nanosecond accounting. Keep calls and returned bytes including repeats. Separate these nested spans, assigning each interval to its innermost scope.

| Span | Boundary |
|---|---|
| Binding and originals | Order construction, R operation or prepare, `_order`. Time transport callbacks separately from `catalog_io.read` on fixture data paths, including safety checks. Count returned bytes independently of calls that find no file. |
| Direct and templates | Predecessor `reopen_checked` plus remaining I `_basis`. R intake or I `_templates` and pair build. |
| Git, sweeps and proof | R pack round trips. R sweep operations or remaining I first run through sheet, with sheet answer separated. Subtract solver, raster certification, independent verifier and rating as in A. |
| Judgments and list | Sheet and replay through screening, then explicit list operation. Separate subsequent I `_answer` work. |
| Readback and rest | Other `reopen_checked` calls, final status or empty continuation with assertions, boundary audits and unassigned remainder. |

Check the sum against wall for every measured run. Parent CPU excludes children. Observe overlapping `Popen.communicate` spans separately as time in synchronous communication, including child activity. Neither that time nor wall minus CPU measures idle time. No intentional sleeps inside measurements.

### Windows fault control

Cross ZIL (restart after pair) and NIH (restart after A) with uninterrupted controls, serial or two concurrent workers in separate folders, each with and without cProfile. Stop after the successful boundary reopen, exit the process and resume from the same private receipt without PNGs. Keep both segments, exclude process gaps. These probes are outside the paired series.

Observe `current_tools.raster` inputs and results, `_sweep` counts and [rename](https://github.com/venomenon328/picross/blob/e41490f1222a81f333e27a4f28becae78438b9de/tools/puzzle_production/catalog_publication.py#L161-L168) for sweep outputs. On failure check source files, target existence and live Python FileIO objects under the source, without probing other processes. Time the entire failed raster call including cleanup and observation. Separately run uninterrupted NIH twice, first clean then raise `ctypes.WinError(5)` once immediately before moving the A1 definition `e90bcfef2d90` in the test only. Compare the next input under that ID, the resulting hashes, call counts and charges. Never alter system settings, lock someone else's file or run a real job.

### Paired results, 2027-01-01

One-time fixture setup took 1.495 s, direct creation 1.996 s and A/B preparation 0.065 s. Per-copy preparation including restoration or mirror setup took 0.067–0.168 s. The 64 serial windows totalled 831.646 s. All 48 instrumented balances closed in ns. No retries. Twenty of 24 measured pairs and five of eight controls matched. Seconds below include the local Git proxy on R.

| Case | Equal measured pairs | Median I − R | Range | Control I − R |
|---|---:|---:|---:|---:|
| N local cold | 2 | −1.631 | −1.808 to −1.455 | −1.704 |
| N local warm | 3 | −1.869 | −2.072 to −1.847 | −1.857 |
| N restored cold | 2 | −2.184 | −3.082 to −1.286 | −1.580 |
| N restored warm | 3 | −1.274 | −1.610 to −1.270 | unequal |
| Z local cold | 1 | −4.015 | single pair | unequal |
| Z local warm | 3 | −2.937 | −3.680 to −2.375 | −2.773 |
| Z restored cold | 3 | −3.135 | −3.762 to −2.871 | −2.789 |
| Z restored warm | 3 | −2.966 | −4.254 to −2.621 | unequal |

In the five complete cells I took less time in every matched pair. Even subtracting R's pack probe leaves median differences of −0.337 to −1.770 s in those cells. This arithmetic isolates the recorded interval only. The three incomplete cold cells cannot establish an advantage. Matching control walls differed from their respective matched route medians by −1.119 to +0.419 s. Scatter obscures the timer cost.

Ranked by observed differences in exclusive means per case and origin across matched temperatures, I avoids five or seven local pack checks (0.964–1.378 s). Remaining sweep work fell by 0.267–0.918 s, other reopen work by 0.190–0.515 s. I checks the direct basis four times instead of once, adding 0.54–0.60 s excluding nested work. File reads including safety checks were the largest single span (2.27–5.50 s) but varied from 0.853 s less to 0.131 s more on I. Defer caching or dropping checks. Reads include [fresh comparisons](https://github.com/venomenon328/picross/blob/e41490f1222a81f333e27a4f28becae78438b9de/tools/puzzle_production/current_authoring.py#L789-L793) against mutable inputs. No safe removable subset or solver shortcut was demonstrated. Neither simulated screening nor local Git estimates model or network time.

Nine serial observations (six measured, three controls) changed the record after one denied move each. Eight changed offered matrices. In round 3 both cold ZL routes even agreed on the same wrong B1 substitution, so comparison to the fixed reference matters. The six timed failures cost 435–654 ms each and each added one solve, certification, verification and rating without increasing booked attempts. These costs do not predict savings.

### What the failure establishes

In 16 natural Windows probes, the first serial unprofiled ZIL restart lost A7 in sweep 4. The uninterrupted ZIL control lost A1 and B2 in sweeps 1 and 2. The other 14 matched. This includes all eight profiled runs and all eight two-worker runs (overlapping sets). This small, ordered sample cannot estimate frequency or attribute differences to the profiler, concurrency or restart.

All three failures were PermissionError 5 at the move. Source present with definition, proof, difficulty and preview, destination absent, no live Python FileIO found under the source in the failing process. This cannot exclude native or external handles. The failed calls took 443, 485 and 427 ms respectively, including inspection and teardown. Successful replacements under those IDs took another 460, 419 and 507 ms. A7 was rejected, so the six offered definitions stayed the same in the first case. In the second, even the offered definitions changed. Both still reported 11/0/0.

The controlled A1 fault moved the first two A definitions from `e90bcfef2d90, 47059edeb03b` to `47059edeb03b, 9552928a5793` at the first sweep. The record moved from `0f54342ba520` to `864a75da4a8d`, matching the [earlier NIH2 deviation](https://github.com/venomenon328/picross/pull/1527#issuecomment-8280956181). Four certification, verification and rating calls each became five, 41 solves became 42. The failed raster cost 518 ms, its replacement 400 ms. Total 7.893 versus 8.374 s, a single observation with different results. Still 6/0/0. Only saved candidates are [charged here](https://github.com/venomenon328/picross/blob/e41490f1222a81f333e27a4f28becae78438b9de/tools/production_offer.py#L395-L410).

The [sweep](https://github.com/venomenon328/picross/blob/e41490f1222a81f333e27a4f28becae78438b9de/tools/puzzle_production/raster_sweep.py#L491-L532) catches an OS error with prior hits enabled, increments the uncertified count and tries another ranked input at the same rank. This explains the substitution. It does not explain why Windows refused a move. A genuine incomplete proof has different evidence. Keep the [earlier unexplained direct failures and duplicate handling](https://github.com/venomenon328/picross/pull/1527#issuecomment-8281763583) separate.

### Proposed action for #1506

Give the shared sweep maintainer the first correction, before [#1518](https://github.com/venomenon328/picross/issues/1518) connects the private route. Distinguish a technical output move failure from a failed logical certificate. Stop the affected batch with the ID, input digest and error class visible, preserve the last verified state and expose no substituted offer. Target zero silent replacements and zero new published rows or charges from an aborted batch. No automatic retry or budget change is approved here.

Before and after that change, replay the fixed A1 fault on both routes and a late move failure after an earlier hit in the same batch. Check the halt, unchanged predecessor, counter and absence of partial results. Reopen, explicitly rerun cleanly and demand the original hashes and charges. Separately test a genuinely uncertified candidate against the existing rules. Repeat the paired controls on the changed code with the same exclusions. Report failures and additional calls before comparing equal-result timings.

To explain the remaining historical gap, a later authorized run needs correlated job, request, attempt and parent IDs. Record monotonic begin/end for model work (including image generation, abstraction and screening), handoff send/receipt, each tool launch/exit and confirmed readback, queue entry/release, retry reason and any user or service wait. Keep cross-host clock uncertainty and uncovered intervals explicit. Count overlapping wall once. Leave transport changes to #1518 and [#1520](https://github.com/venomenon328/picross/issues/1520).

## Technical sweep stop on Windows

[PW-S2PERF-C](https://github.com/venomenon328/picross/issues/1506#issuecomment-8291027181) compares `bbe846481775e0e80818a8a95cdf0e40bd56a911` (before) with `9038bee0821fa7e8f42859dd608c6dec58c977ee` (after). The delivery adds this report. The after checkout used the same two production files throughout sampling. Round 1 overlapped targeted test work on the same host, including edits to test methods outside the fixture helpers. Keep those observations with that limitation.

In v2 a candidate I/O failure during certification or staging raises `SweepStopped` through the local, synthetic worker and private calls. The message gives sweep group, ID, SHA-256 of the attempted definition (canonical UTF-8 JSON with final LF), exception class and available numeric error codes. The worker CLI prints that safe message. No OS message, filename or original bytes. The entire batch is provisional up to the existing builder boundary. Reopen the last confirmed state and resolve any pending journal or uncertain publication first. On a confirmed unchanged predecessor after correcting the fault, explicitly repeat the identical bound operation. For I keep the original direct pins and session, omit admitted PNGs and resume at the first unsaved batch. An already committed operation follows normal receipt recovery.

Unchanged paths include the stalled diagnostic draft, genuine duplicates and shortfalls, explicit consent and legacy propagation with `prior_hits=None`. The previous handling of `Aborted`, `ValueError` and `TimeoutExpired` can still advance to another ranked input. The experiment isolates OS failures. No inference about the cause of Windows access denial, and no new retry, transport, selection, proof or budget rule.

### Reproducing C on 2027-01-01

Use [B's inputs](#inputs-and-execution), [sampling](#sampling-and-accounting) and [full references](https://github.com/venomenon328/picross/pull/1527#issuecomment-8280956181) with A's Windows 11 build 26300, AMD64 family 25 model 33 stepping 0, CPython 3.13.14, Pillow 12.3.0 and Git 2.55.0.windows.3. Use separate sibling checkouts with a common isolated environment and disposable sibling directory for the seed, copies and timers. Set TEMP and TMP there, set both Git dates as in B and set PYTHONPATH per checkout. Disable bytecode. The seed used direct `2683101db968` and PNGs `d57fe9e4c40d`, `4e8221acdb0d`. L and H retain B's local and restored paths. H rewrites every direct original from the synthetic response after checking its digest. R includes the four-command pack check for each mutation. I uses the private builder only.

Run rounds 1–4 serially in B's cell and route order. Within each route run before then after in odd rounds, reversed in even rounds. Each fresh process does cold then warm on separate copies. No OS cache flush. Round 2 keeps counts and outer clocks only. Start before order construction, end after status or empty continuation, offer checks and rehashing originals. Exclude fixture preparation and process gaps. At each growth from 4 to 6 and for Z to 7 and 11 rows, compare the ordered ID, definition, rating, proof, preview and difficulty digests with the published prefix. Verify the sheet and final record against the fixed references (N `d599c0b50139 / 0f54342ba520`, Z `1dcc9a96782c / 092270e75d88`). This binds the origins, revisions, checks, screenings, corridor and explicit list. Require a ready conflict-free 2+2+2 with d1 first, solved certificates, difficulty, no subset or raster choice and 6/0/0 or 11/0/0 against 20/5/4.

For the focused regressions use the isolated image environment with the checkout and tools on PYTHONPATH.

```powershell
python -m unittest -v -k technical_stop -k legacy_io -k sweep_diagnostic_fallback tests.puzzle_production.test_current_authoring.OfferIntakeTests tools.test_production_remote.SyntheticOfferTests
```

### Normal runs

Each cell gives case, origin, route and temperature (c cold, w warm). Wall seconds before/after in round order, × excludes that observation and its partner. Count, median and range use only error-free reference matches in rounds 1, 3 and 4. Differences are after minus before in seconds. Fewer than three pairs give descriptive values only.

| Cell | 1 | 2 control | 3 | 4 | n | Median | Range |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NHIc | 8.239/8.090 | 7.923/7.989 | 8.190/7.996 | 8.119/3.322× | 2 | -0.172 | -0.195…-0.149 |
| NHIw | 8.480/8.464 | 8.118/8.173 | 8.333/8.125 | 8.662×/8.403 | 2 | -0.112 | -0.207…-0.016 |
| NHRc | 9.925/12.091 | 9.767/10.939 | 9.621/10.398 | 10.136×/9.644 | 2 | +1.472 | +0.777…+2.167 |
| NHRw | 13.517/12.069 | 9.684/10.478 | 9.624/10.510 | 9.611/9.736 | 3 | +0.125 | -1.447…+0.886 |
| NLIc | 8.234/8.212 | 8.126/8.178 | 8.477/8.348 | 9.584/8.988 | 3 | -0.128 | -0.596…-0.022 |
| NLIw | 8.356/8.378 | 8.122/8.251 | 8.386/8.411 | 9.043/9.534 | 3 | +0.025 | +0.022…+0.492 |
| NLRc | 10.403/10.640 | 10.861×/10.022 | 10.619/10.229 | 11.609/10.797 | 3 | -0.391 | -0.811…+0.237 |
| NLRw | 10.543/10.750 | 10.777/10.060 | 10.352/10.474 | 10.957/10.780 | 3 | +0.122 | -0.177…+0.207 |
| ZHIc | 14.573/14.919 | 14.565/14.406 | 14.921×/17.639 | 15.392/16.453 | 2 | +0.703 | +0.346…+1.061 |
| ZHIw | 14.996/14.396 | 14.480/14.602 | 14.481/14.304 | 15.267/15.779 | 3 | -0.176 | -0.600…+0.511 |
| ZHRc | 18.993/18.851 | 17.229/17.698 | 17.190/17.307 | 17.129/17.235 | 3 | +0.106 | -0.142…+0.118 |
| ZHRw | 20.175/17.630 | 17.701×/17.371 | 17.362/17.868 | 19.422/17.254 | 3 | -2.168 | -2.546…+0.506 |
| ZLIc | 14.811/14.572 | 14.920/14.436 | 15.564/17.635 | 14.432/3.782× | 2 | +0.916 | -0.239…+2.071 |
| ZLIw | 14.883/14.592 | 14.883/14.738 | 15.602/14.595 | 16.763/8.201× | 2 | -0.649 | -1.007…-0.291 |
| ZLRc | 19.844/18.886 | 18.146/18.492 | 18.923/18.826 | 18.366/18.204 | 3 | -0.162 | -0.958…-0.097 |
| ZLRw | 18.036/4.973× | 18.344/19.464 | 18.320/18.929 | 18.298/18.207 | 2 | +0.259 | -0.091…+0.608 |

41/48 measured pairs and 14/16 controls matched. Total observation time 1637.129 s. Across matched instrumented pairs the median difference was -0.091 s, with 18 slower after. Control differences spanned -0.717…+1.172 s. One control per cell cannot separate instrumentation overhead from scatter. More than 10% from the respective three-wall median including stops (round then temperature, − before, + after) — NHI4c+, NHR1c+, NHR1w+, NHR1w−, NLI4c−, NLI4w+, ZHR1c−, ZHR3w−, ZLI3c+, ZLI4c+, ZLI4w+, ZLR1w+.

| Excluded | OS failure (ID, class, WinError, raster ms if timed) | Record or stop | Solve/cert/verify/rate | Reads and bytes | Replies and bytes | Pack count and bytes |
| --- | --- | --- | --- | --- | --- | --- |
| NHI4c+ | sweep_b-1 PermissionError 5 416 | stop 98f0f84aa0be | 40/3/3/3 | 293/1455561 | 13/54093 | 0/0 |
| NHI4w− | sweep_b-1 PermissionError 5 424 | 56133ae981be | 42/5/5/5 | 1337/7608222 | 52/216372 | 0/0 |
| NHR4c− | sweep_a-1 PermissionError 5 460 | 864a75da4a8d | 42/5/5/5 | 1317/7491351 | 162/824877 | 5/20329 |
| NLR2c− | sweep_b-2 PermissionError 5 – | 58b195ba22ac | 42/5/5/5 | 1605/9031925 | 0/0 | 5/20325 |
| ZHI3c− | sweep_b-1 PermissionError 5 416 | 892bf01dcd41 | 78/10/10/10 | 2519/15339278 | 52/216372 | 0/0 |
| ZHR2w− | sweep_b-1 PermissionError 5 – | 892bf01dcd41 | 78/10/10/10 | 2563/15539611 | 308/1722313 | 7/35046 |
| ZLI4c+ | sweep_b-2 PermissionError 5 421 | stop 8d15cad016f9 | 41/4/4/4 | 323/1613234 | 0/0 | 0/0 |
| ZLI4w+ | sweep_a-7 PermissionError 5 423 | stop 93ad0d94412f | 77/9/9/9 | 813/4486700 | 0/0 | 0/0 |
| ZLR1w+ | sweep_b-2 PermissionError 5 416 | stop 8d15cad016f9 | 41/4/4/4 | 452/2255844 | 0/0 | 2/6491 |

The five before failures returned changed definitions, each with one extra solve, certification, verification and rating and the original charges. All four after failures stopped with the attempted file digest, PermissionError, errno 13 and WinError 5. All 60 completed after runs matched. No retries in this series. Hashes below and above show the first 12 hex digits. The changed records map to these sheet and definition hashes, including the controlled N cases below.

| Before record | Sheet | Changed ID and definition |
| --- | --- | --- |
| 864a75da4a8d | 3dc489e41ad3 | A1 47059edeb03b, A2 9552928a5793 |
| 4a372c7d31ed | feca8c24e305 | A2 9552928a5793 |
| 56133ae981be | 390477e33168 | B1 8d15cad016f9, B2 b5815e7c052a |
| 58b195ba22ac | 2568de80a4aa | B2 b5815e7c052a |
| c72e08b314f1 | a05a2e25614a | A1 9552928a5793, A2 bf633f624e15 |
| 892bf01dcd41 | c248eeb96580 | B1 8d15cad016f9, B2 b5815e7c052a |


Matched call counts and returned bytes per run, including repeated reads. Multiple rows list distinct byte totals observed in the group. Reads cover authoring paths in catalog_io, replies include metadata, packs count compressed bytes. Each certification includes one independent verifier and one rating.

| Group | Solve/cert/verify/rate | Reads/bytes | Replies/bytes | Packs/bytes | Direct/other reopen |
| --- | --- | --- | --- | --- | --- |
| NHI | 41/4/4/4 | 1337/7527522 | 52/216372 | 0/0 | 4/8 |
| NHR | 41/4/4/4 | 1317/7394046 | 162/812817 | 5/20313 | 1/11 |
| NLI | 41/4/4/4 | 1427/8000265 | 0/0 | 0/0 | 4/8 |
| NLR | 41/4/4/4 | 1605/8980078 | 0/0 | 5/20313 | 1/11 |
| NLR | 41/4/4/4 | 1605/8980079 | 0/0 | 5/20313 | 1/11 |
| NLR | 41/4/4/4 | 1605/8980080 | 0/0 | 5/20313 | 1/11 |
| ZHI | 77/9/9/9 | 2519/15219842 | 52/216372 | 0/0 | 4/10 |
| ZHR | 77/9/9/9 | 2563/15417737 | 308/1707787 | 7/35058 | 1/15 |
| ZHR | 77/9/9/9 | 2563/15417738 | 308/1707787 | 7/35058 | 1/15 |
| ZLI | 77/9/9/9 | 2609/15692585 | 0/0 | 0/0 | 4/10 |
| ZLR | 77/9/9/9 | 3131/18757694 | 0/0 | 7/35058 | 1/15 |
| ZLR | 77/9/9/9 | 3131/18757695 | 0/0 | 7/35058 | 1/15 |
| ZLR | 77/9/9/9 | 3131/18757696 | 0/0 | 7/35058 | 1/15 |

Exclusive means per matched instrumented run, seconds. Group by case and side. From left to right, binding and transport callbacks, safe reads, direct reopen and remaining private basis, template intake, Git packs, remaining sweep through sheet on I, solver, remaining certification, verifier, rating, sheet/screening and explicit list plus private answers, other reopens and final status, audits and rest. All 96 instrumented balances close in ns before rounding. Parent CPU excludes children. Synchronous communicate time overlaps wall and includes child execution.

| Case | Bind | Read | Basis | Pair | Git | Sweep | Solve | Cert | Verify | Rate | Judge/list | Open | Other | Wall | CPU | Comm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NHI− | 0.002 | 2.462 | 0.587 | 0.063 | 0.000 | 1.458 | 0.104 | 0.087 | 0.850 | 0.886 | 1.018 | 0.781 | 0.014 | 8.311 | 5.844 | 2.056 |
| NHI+ | 0.002 | 2.435 | 0.588 | 0.061 | 0.000 | 1.416 | 0.097 | 0.082 | 0.843 | 0.884 | 0.995 | 0.754 | 0.013 | 8.169 | 5.723 | 2.048 |
| NHR− | 0.034 | 2.639 | 0.033 | 0.556 | 1.013 | 1.528 | 0.090 | 0.078 | 0.813 | 0.896 | 1.562 | 1.203 | 0.015 | 10.459 | 6.162 | 3.672 |
| NHR+ | 0.035 | 2.811 | 0.038 | 0.599 | 1.086 | 1.661 | 0.094 | 0.085 | 0.862 | 1.016 | 1.441 | 1.215 | 0.017 | 10.961 | 6.781 | 3.700 |
| NLI− | 0.002 | 2.698 | 0.609 | 0.081 | 0.000 | 1.524 | 0.109 | 0.085 | 0.877 | 0.916 | 0.995 | 0.771 | 0.013 | 8.680 | 6.099 | 2.128 |
| NLI+ | 0.001 | 2.692 | 0.598 | 0.074 | 0.000 | 1.435 | 0.099 | 0.083 | 0.845 | 1.002 | 1.008 | 0.794 | 0.014 | 8.645 | 6.130 | 2.071 |
| NLR− | 0.003 | 3.085 | 0.037 | 0.546 | 1.017 | 1.557 | 0.088 | 0.084 | 0.838 | 1.053 | 1.325 | 1.099 | 0.015 | 10.747 | 6.812 | 3.508 |
| NLR+ | 0.003 | 3.088 | 0.035 | 0.543 | 1.013 | 1.549 | 0.087 | 0.084 | 0.835 | 0.919 | 1.322 | 1.119 | 0.015 | 10.612 | 6.625 | 3.488 |
| ZHI− | 0.002 | 4.551 | 0.595 | 0.066 | 0.000 | 2.667 | 0.183 | 0.202 | 1.875 | 2.039 | 1.339 | 1.391 | 0.031 | 14.942 | 10.866 | 3.236 |
| ZHI+ | 0.002 | 4.595 | 0.597 | 0.062 | 0.000 | 2.640 | 0.185 | 0.192 | 1.875 | 2.235 | 1.349 | 1.408 | 0.031 | 15.170 | 11.294 | 3.236 |
| ZHR− | 0.063 | 4.926 | 0.033 | 0.532 | 1.380 | 3.387 | 0.173 | 0.194 | 1.832 | 2.058 | 1.644 | 2.123 | 0.034 | 18.379 | 12.211 | 5.386 |
| ZHR+ | 0.060 | 4.689 | 0.037 | 0.541 | 1.358 | 3.222 | 0.164 | 0.182 | 1.798 | 1.958 | 1.608 | 2.039 | 0.035 | 17.691 | 11.701 | 5.257 |
| ZLI− | 0.002 | 4.830 | 0.606 | 0.073 | 0.000 | 2.626 | 0.183 | 0.192 | 1.818 | 2.028 | 1.366 | 1.459 | 0.032 | 15.215 | 11.301 | 3.187 |
| ZLI+ | 0.002 | 4.925 | 0.625 | 0.078 | 0.000 | 2.640 | 0.176 | 0.192 | 1.792 | 2.059 | 1.394 | 1.436 | 0.031 | 15.348 | 11.219 | 3.211 |
| ZLR− | 0.005 | 5.701 | 0.034 | 0.525 | 1.401 | 3.219 | 0.163 | 0.191 | 1.857 | 2.032 | 1.585 | 2.003 | 0.034 | 18.750 | 12.713 | 5.346 |
| ZLR+ | 0.004 | 5.726 | 0.035 | 0.536 | 1.366 | 3.213 | 0.166 | 0.191 | 1.797 | 2.004 | 1.564 | 1.976 | 0.033 | 18.610 | 12.556 | 5.260 |


No extra normal solve, verification or rating and no systematic increase in calls. Authoring reads vary by up to two bytes within a group. The counts include transient authoring reads and the exact source of the byte spread was not isolated. The largest positive mean shift (NHR, +0.502 s) includes +0.172 s reads, +0.133 s sweep and +0.120 s rating. NHR cold has only two pairs and includes the concurrent test window. NLI warm increased in all three pairs (median +0.025 s), while NLI cold decreased in all three. No additional normal-path I/O was introduced. The variation across unchanged phases and controls prevents attributing a speedup or a general slowdown to the change.

### Controlled move faults

On N run LR, HR, LI, HI. For each run A1, A2, B1 and B2 in order, before then after on fresh copies. Raise `ctypes.WinError(5)` once immediately before the named result move as in B. Snapshot authoring files and Git metadata including the receipt before the target batch, excluding objects and lock files. At a stop compare those bytes again, check the exact attempted SHA and ID, and confirm the candidate and charge counts (2 at A, 4 at B). Then explicitly repeat R's identical call or continue I without PNGs. Require A1/A2/B1/B2 after an A stop or only B1/B2 after a B stop, then the original N sheet and record at readback. The unit tests additionally check a move already completed, staging failure, wrong bindings and sealed recovery.

Milliseconds below. Before columns show the failed raster and the successful replacement under that ID. After columns show the failed raster, elapsed from route start through the stop including earlier saved batches and snapshot, and explicit re-entry through return of the sweep on R or the screening request on I. Resume excludes later R operations and final screening, list and readback. Counts S/C are solves and certifications. Verify and rate equal C. Stop includes already performed work. Total after includes explicit resume. Compare work counts separately from the time of a failed call.

| Route/hit | Before fail/next | Before S/C | Before record | After fail | Stop | Stop S/C | Resume | Total after S/C | Readback |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| LR A1 | 482/441 | 42/5 | 864a75da4a8d | 442 | 2484 | 19/1 | 2140 | 60/5 | N |
| LR A2 | 422/439 | 42/5 | 4a372c7d31ed | 420 | 2673 | 20/2 | 2030 | 61/6 | N |
| LR B1 | 487/450 | 42/5 | 56133ae981be | 449 | 4615 | 40/3 | 2278 | 61/5 | N |
| LR B2 | 415/420 | 42/5 | 58b195ba22ac | 420 | 5042 | 41/4 | 2295 | 62/6 | N |
| HR A1 | 457/425 | 43/6 | c72e08b314f1 | 439/425 | 2155 | 19/1 | – | 39/3 | × |
| HR A2 | 441/417 | 42/5 | 4a372c7d31ed | 412 | 2574 | 20/2 | 2010 | 61/6 | N |
| HR B1 | 457/425 | 42/5 | 56133ae981be | 445 | 4492 | 40/3 | 2269 | 61/5 | N |
| HR B2 | 411/425 | 42/5 | 58b195ba22ac | 408 | 4872 | 41/4 | 2267 | 62/6 | N |
| LI A1 | 448/431 | 42/5 | 864a75da4a8d | 503 | 1746 | 19/1 | 4211 | 60/5 | N |
| LI A2 | 429/427 | 42/5 | 4a372c7d31ed | 417 | 2093 | 20/2 | 4132 | 61/6 | N |
| LI B1 | 417/424 | 42/5 | 56133ae981be | 412 | 3441 | 40/3 | 2458 | 61/5 | N |
| LI B2 | 412/417 | 42/5 | 58b195ba22ac | 412 | 3784 | 41/4 | 2515 | 62/6 | N |
| HI A1 | 490/451 | 43/6 | c72e08b314f1 | 519 | 1636 | 19/1 | 3999 | 60/5 | N |
| HI A2 | 424/429 | 42/5 | 4a372c7d31ed | 404 | 2028 | 20/2 | 4124 | 61/6 | N |
| HI B1 | 420/436 | 42/5 | 56133ae981be | 412 | 3310 | 40/3 | 2893 | 61/5 | N |
| HI B2 | 435/430 | 42/5 | 58b195ba22ac | 416 | 3775 | 41/4 | 2412 | 62/6 | N |
| Repeat 1 HR A1 | 461/427 | 42/5 | 864a75da4a8d | 446/427 | 2167 | 19/1 | – | 39/3 | × |
| Repeat 1 HI A1 | 562/410 | 43/6 | 0bc6b2edfeeb | 557 | 1645 | 19/1 | 5427 | 60/5 | N |
| Repeat 2 HR A1 | 437/425 | 42/5 | 864a75da4a8d | 502 | 2235 | 19/1 | 2020 | 60/5 | N |
| Repeat 2 HI A1 | 509/430 | 42/5 | 864a75da4a8d | 504 | 1649 | 19/1 | 4022 | 60/5 | N |

The 32 initial observations took 313.607 s in total, the eight separate repeats 71.557 s. No normal or fault observation was replaced. The first HR and HI A1 baselines also lost the next A1 move (423 and 408 ms). On the first HI repeat the baseline also lost B1 (425 ms, record `0bc6b2edfeeb`, sheet `eb9d01f1e959`, combined A1 and B1 substitutions above). HR A1 after stopped again on an unforced A2 failure during explicit resume in both the first sample and first repeat (second raster failure after the slash, total elapsed 3526 and 3531 ms). Those two have no successful resume time. Both second repeat pairs isolate the intended A1 injection. These observations cannot establish an operational error rate.

**Outcome.** All 16 initial before cases substituted under the failed ID. At all 16 initial after stops, no further solve, certification, verification or rating ran before returning the error. No silent replacement, new row, receipt, journal, index or payload change or charge from the failed batch. The last confirmed records were `cbce2224f51c` (pair) and `1c257276a797` (A saved). Fifteen initial re-entries and all three successful repeat re-entries recovered N, covering all 16 scenarios. No saved batch was recertified.

A single denied move previously added one replacement solve, certificate, verification and rating without a charge. Stopping avoids that immediate substitution. A clean explicit retry still repeats the failed batch's screening and any provisional work, including rank one on a rank-two failure. That explains the higher cumulative calls versus a clean N (41/4). A stop is no successful offer and the correction makes no time saving claim. The [historical gap](#proposed-action-for-1506) still needs separately authorized correlated measurements. No production, live service or app run was used.
