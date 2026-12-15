# Stage 1 obligation ledger

The current specification is `stage-1.md` at SHA-256 `9992e82e1b2b9389258788309124300a5dd0c2a404293cbca9ca3b0338485ad5` (14,284 bytes). Line references point into that document unless a different source is named. Each proving check is planned. The closure record will cite observed results and gaps. There are no earlier obligations.

### O1.1 · Builder · W1.1

Source lines 5-6

````text
Source code, API documentation and schemas from
existing products in this domain must not be used.
````

Proof. Review dependency and source provenance.

### O1.2 · Builder · W1.1

Source lines 12

````text
Only the HTTP API is required.
````

Proof. Build the image and exercise the service over HTTP.

### O1.3 · Builder · W1.1

Source lines 14-16

````text
The service does not run the fleet. A security feed publishes releases and advisories, a
scanner reports what each deployment runs, and operations asks each day for a patch plan.
Which upgrades go on the plan is the service's decision.
````

Proof. Plan a patch and verify installed state stays untouched until a scan.

### O1.4 · Builder · W1.1

Source lines 18-20

````text
1. What a deployment runs is what its latest scan reported. Nothing else changes it.
````

Proof. Race and retry scans, plans and deployment changes and check that only scans replace installed packages.

### O1.5 · Builder · W1.1

Source lines 21-22

````text
2. A deployment is exposed to an advisory exactly while it runs the advisory's package at a
   version inside one of the advisory's ranges.
````

Proof. Cross-check open rows against current scan versions and the union of advisory ranges.

### O1.6 · Specialist · W1.2

Source lines 23-24

````text
3. A plan upgrades only deployments whose windows include the plan's day, only packages the
   deployment runs, and only to a released version newer than the one it runs.
````

Proof. Planner cases with closed windows, uninstalled packages, unreleased versions and non-upgrades.

### O1.7 · Specialist · W1.2

Source lines 24-25

````text
It makes at
   most `slots` upgrades and at most one per deployment and package.
````

Proof. Planner cases with slots 0 and 1 and multiple advisories for one deployment and package.

### O1.8 · Specialist · W1.2

Source lines 26-27

````text
4. A plan makes fewer than `slots` upgrades only when no further upgrade allowed by 3 would
   close an open exposure.
````

Proof. Compare an undersubscribed plan against exhaustive legal candidates, including candidates with zero severity.

### O1.9 · Builder · W1.1

Source lines 28

````text
5. An exposure's fix-by day is set when the exposure opens and never changes.
````

Proof. Hold an exposure across a scan, a later day and a criticality change and compare its fix-by day.

### O1.10 · Builder · W1.1

Source lines 30

````text
Days are integers and all arithmetic is exact.
````

Proof. Reject noninteger days and compare calculations at exact boundaries.

### O1.11 · Builder · W1.1

Source lines 30-31

````text
Vulnerability scanning, exploit detection,
installing software and notifying people are out of scope.
````

Proof. Review HTTP surface and verify it has no fleet-side effects.

### O1.12 · Builder · W1.1

Source lines 31-32

````text
Teams and deployments all exist
before they can be referenced.
````

Proof. Try referencing unknown deployments and teams.

### O1.13 · Builder · W1.1

Source lines 36-37

````text
Deliver an HTTP service, a `Dockerfile` and a `RUN.md` with a command that builds and
starts the service without manual setup.
````

Proof. Build and start the Dockerfile using the command in RUN.md.

### O1.14 · Builder · W1.1

Source lines 39-41

````text
The submitted `Dockerfile` is built, the resulting image is started with `-e PORT=<port>`
and a port mapping, and only its HTTP behaviour is exercised. Runtime networking has no
outbound access.
````

Proof. Start the image with a mapped nondefault PORT and check HTTP behavior under isolated networking.

### O1.15 · Builder · W1.1

Source lines 47

````text
| CPU | 2 vCPU |
````

Proof. Run the named simulator and isolated suite within the configured CPU limit.

### O1.16 · Builder · W1.1

Source lines 48

````text
| Memory | 3 GiB |
````

Proof. Check largest-profile memory within the documented container limit.

### O1.17 · Builder · W1.1

Source lines 49

````text
| Start to first healthy response | 60 s |
````

Proof. Time image startup to successful health response.

### O1.18 · Builder · W1.1

Source lines 50

````text
| Concurrent requests | up to 50 in flight |
````

Proof. Issue 50 concurrent requests and check responses and durable state.

### O1.19 · Builder · W1.1

Source lines 51

````text
| Data volume | up to 20 teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories, 30 packages per deployment and 180 days |
````

Proof. Play a large generated fleet quarter and sample the specified resource bounds.

### O1.20 · Builder · W1.1

Source lines 52

````text
| Per-request timeout | 1 s (10 s for `POST /_test/reset` and `POST /_test/import`) |
````

Proof. Record request latency, including reset and import separately.

### O1.21 · Builder · W1.1

Source lines 53

````text
| Outbound network | available during `docker build`, **none at run time** |
````

Proof. Run the isolated suite with runtime outbound networking disabled.

### O1.22 · Builder · W1.1

Source lines 54

````text
| Disk | kept across a restart of the container |
````

Proof. Restart the same container and compare acknowledged state.

### O1.23 · Builder · W1.1

Source lines 56-57

````text
State survives a restart of the container, including one that gives the process no chance to
shut down: every response the service has sent stays true after it.
````

Proof. Kill without shutdown after acknowledging a write, restart and replay it.

### O1.24 · Builder · W1.1

Source lines 61

````text
Every request that changes state carries `day`, an integer 0 or more.
````

Proof. Reject missing, bool, fractional and negative days.

### O1.25 · Builder · W1.1

Source lines 61-62

````text
The service
takes the day from the request and never from its own clock.
````

Proof. Use large gaps and same-day writes without reference to wall time.

### O1.26 · Builder · W1.1

Source lines 62-64

````text
A request whose `day` is lower
than the highest `day` the service has accepted is refused with `409 stale_time`, changing
nothing.
````

Proof. Send a lower-day validated request and assert 409 without change.

### O1.27 · Builder · W1.1

Source lines 64

````text
The highest accepted `day` rises only with a `200` or `201` response.
````

Proof. Attempt a failed future-day write and then a valid intermediate-day write.

### O1.28 · Specialist · W1.2

Source lines 64-65

````text
A day `d` is
in a deployment's windows when `d mod 7` is one of its `windows`.
````

Proof. Exercise days separated by seven and a day outside the window.

### O1.29 · Builder · W1.1

Source lines 67-69

````text
A version is `MAJOR.MINOR.PATCH`: three non-negative integers of at most 9
digits each, separated by dots, with no leading zero (`0` itself is allowed) and nothing
else.
````

Proof. Check accepted version components at length limits and invalid spellings.

### O1.30 · Builder · W1.1

Source lines 69

````text
Versions compare component by component, as numbers: `1.10.0` is newer than `1.9.0`.
````

Proof. Compare numeric components through the exposure and planner paths.

### O1.31 · Builder · W1.1

Source lines 70

````text
Any other text where a version is expected is `422 validation_failed`.
````

Proof. Reject malformed versions at every accepting endpoint.

### O1.32 · Builder · W1.1

Source lines 72

````text
A range is `{"introduced": <version or null>, "fixed": <version or null>}`.
````

Proof. Require exactly the two range fields with nullable bounds.

### O1.33 · Builder · W1.1

Source lines 72-74

````text
A
version `v` is inside it when `introduced` is null or `v` is at least `introduced`, and
`fixed` is null or `v` is older than `fixed`.
````

Proof. Exercise null bounds, introduced inclusive and fixed exclusive.

### O1.34 · Builder · W1.1

Source lines 74-75

````text
When both are versions, `introduced` is older
than `fixed`.
````

Proof. Reject backwards and equal finite bounds.

### O1.35 · Builder · W1.1

Source lines 77

````text
A package name matches `^[a-z0-9][a-z0-9-]{0,63}$`.
````

Proof. Exercise valid package names and invalid characters, case and sizes.

### O1.36 · Builder · W1.1

Source lines 77-78

````text
Ids (`team_id`,
`deployment_id`, `advisory_id`) match `^[A-Za-z0-9_.:-]{1,64}$`.
````

Proof. Check ID character and length boundaries at applicable fields.

### O1.37 · Builder · W1.1

Source lines 78-79

````text
Wherever names or ids
give an order, they compare as strings, character by character.
````

Proof. Compare case-sensitive string order in exposure cursors and deployment packages.

### O1.38 · Builder · W1.1

Source lines 83

````text
`GET /health` returns `200` once the service is ready.
````

Proof. Check health status after boot.

### O1.39 · Builder · W1.1

Source lines 84-85

````text
Errors are `{"error": {"code": "<code>", "message": "<text>"}}` with the status given in
  this document.
````

Proof. Validate the error envelope on representative 401, 403, 404, 409 and 422 responses.

### O1.40 · Builder · W1.1

Source lines 85-86

````text
A malformed body, a missing field, a wrong type or a value out of range is
  `422 validation_failed`.
````

Proof. Send malformed, missing, wrong-type and out-of-range request bodies.

### O1.41 · Builder · W1.1

Source lines 86-87

````text
A request body, or an object inside it, with a field that is not
  named for it is `422 validation_failed`.
````

Proof. Reject extra fields in top-level and nested objects.

### O1.42 · Builder · W1.1

Source lines 87

````text
An unknown id in a path is `404 not_found`.
````

Proof. Check unknown path identifiers return 404.

### O1.43 · Builder · W1.1

Source lines 88-90

````text
A request is checked in this order, and the first failure is the response: the token, what
  the caller may do, the ids in the path, the body, a repeated key (§12), `stale_time` (§3),
  then the state the request needs.
````

Proof. Combine faults of different classes and assert the first response.

### O1.44 · Builder · W1.1

Source lines 91

````text
`POST /_test/reset` replaces all state with the body below and returns `204`.
````

Proof. Reset a populated service using the documented body and assert 204.

### O1.45 · Builder · W1.1

Source lines 91-92

````text
An invalid
  body is `422 validation_failed` and changes nothing.
````

Proof. Try invalid reset and verify unchanged export.

### O1.46 · Builder · W1.1

Source lines 94-100

````text
```json
{
  "teams":       [{"team_id": "t1", "token": "..."}],
  "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]}],
  "feed_token": "...", "scanner_token": "...", "ops_token": "..."
}
```
````

Proof. Use the documented reset envelope and nested fields end to end.

### O1.47 · Builder · W1.1

Source lines 102

````text
Ids and tokens are unique non-empty strings.
````

Proof. Exercise duplicate and empty reset IDs and tokens.

### O1.48 · Builder · W1.1

Source lines 102

````text
`criticality` is an integer from 1 to 5.
````

Proof. Check criticality values 1 and 5 and reject outside that range.

### O1.49 · Builder · W1.1

Source lines 103

````text
`windows` is a non-empty list of distinct integers from 0 to 6.
````

Proof. Reject empty, duplicate and out-of-range windows.

### O1.50 · Builder · W1.1

Source lines 103-104

````text
Every deployment's `team_id`
is a listed team.
````

Proof. Reject a deployment whose team has not been listed.

### O1.51 · Builder · W1.1

Source lines 104-105

````text
After a reset the highest accepted `day` is 0 and there are no releases,
advisories, scans or plans.
````

Proof. Reset populated state and verify the initial summary and absence of previous records.

### O1.52 · Builder · W1.1

Source lines 109-110

````text
Every endpoint except `/health` and the `/_test/` endpoints requires
`Authorization: Bearer <token>`.
````

Proof. Check Bearer auth on every protected route and exemptions for health and test endpoints.

### O1.53 · Builder · W1.1

Source lines 110

````text
A missing or unknown token is `401 unauthenticated`.
````

Proof. Check missing and unknown token return 401.

### O1.54 · Builder · W1.1

Source lines 110-111

````text
A token
that is known but not allowed to make the call is `403 forbidden`.
````

Proof. Use a known caller in a disallowed route and expect 403.

### O1.55 · Builder · W1.1

Source lines 115-118

````text
| feed | publish releases and advisories; flag an advisory exploited |
| scanner | report scans |
| team | read its own deployments and their exposures |
| ops | ask for plans; change deployments; give new tokens; read every deployment, exposure and advisory, and the summary |
````

Proof. Exercise the full role-by-route matrix.

### O1.56 · Builder · W1.1

Source lines 120

````text
Another team's deployment is `404 not_found` to a team, not `403`.
````

Proof. Use a team token against another team's deployment and expect 404.

### O1.57 · Builder · W1.1

Source lines 123-125

````text
POST /tokens      ops
{"team_id": "t1", "token": "...", "day": 12}
→ 200 {"token": {"team_id": "t1", "day": 12}}
````

Proof. Rotate a team token and validate the response schema.

### O1.58 · Builder · W1.1

Source lines 128

````text
Ops gives the feed, the scanner or a team a new token.
````

Proof. Rotate feed, scanner, and team credentials with ops.

### O1.59 · Builder · W1.1

Source lines 128-129

````text
The body names exactly one of `role`,
`feed` or `scanner`, and `team_id`; anything else is `422 validation_failed`.
````

Proof. Reject both selectors, neither selector and unsupported roles.

### O1.60 · Builder · W1.1

Source lines 129-130

````text
An unknown
team is `404 not_found`.
````

Proof. Rotate an unknown team and expect 404.

### O1.61 · Builder · W1.1

Source lines 130

````text
A token that any caller holds or has held is `409 token_taken`.
````

Proof. Attempt to reuse both active and retired tokens.

### O1.62 · Builder · W1.1

Source lines 131-132

````text
From then on the caller's old token is unknown and the new one acts as that caller.
````

Proof. Check old token loses access and new token inherits the same principal.

### O1.63 · Builder · W1.1

Source lines 131-132

````text
The
answer does not repeat the token.
````

Proof. Check the response omits the secret.

### O1.64 · Builder · W1.1

Source lines 137-139

````text
POST /releases        feed
{"package": "libz", "version": "1.2.0", "day": 0}
→ 201 {"release": {"package": "libz", "version": "1.2.0", "day": 0}}
````

Proof. Publish a release and validate status, fields and day.

### O1.65 · Builder · W1.1

Source lines 142

````text
A package exists once it has a release.
````

Proof. Publish a first release and then scan that package.

### O1.66 · Builder · W1.1

Source lines 142-143

````text
Releasing a package and version that are already
released is `409 already_released`.
````

Proof. Attempt a duplicate package-version with a new retry key.

### O1.67 · Builder · W1.1

Source lines 148-152

````text
POST /advisories      feed
{"advisory_id": "A1", "package": "libz",
 "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
 "severity": 75, "likelihood": 120, "day": 3}
```
````

Proof. Publish an advisory using the named request fields.

### O1.68 · Builder · W1.1

Source lines 154

````text
`ranges` holds 1 to 10 ranges.
````

Proof. Check minimum and maximum range counts and reject values outside them.

### O1.69 · Builder · W1.1

Source lines 154-155

````text
`severity` is an integer from 0 to 100 and `likelihood` an
integer from 0 to 1,000 (per mille).
````

Proof. Check numeric severity and likelihood boundaries and reject wrong types.

### O1.70 · Builder · W1.1

Source lines 155

````text
The package need not have a release yet.
````

Proof. Publish an advisory before the first release.

### O1.71 · Builder · W1.1

Source lines 155-156

````text
A known
`advisory_id` is `409 already_exists`.
````

Proof. Republish an advisory ID with a different retry key.

### O1.72 · Builder · W1.1

Source lines 156-163

````text
Accepted: `201` with

```json
{"advisory": {"advisory_id": "A1", "package": "libz",
              "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
              "severity": 75, "likelihood": 120,
              "published_day": 3, "exploited_day": null}}
```
````

Proof. Validate accepted advisory status and response shape.

### O1.73 · Builder · W1.1

Source lines 166-168

````text
POST /advisories/{advisory_id}/exploited      feed
{"day": 9}
→ 200 {"advisory": {..., "exploited_day": 9}}
````

Proof. Flag an advisory and verify its exploited day and response.

### O1.74 · Builder · W1.1

Source lines 171

````text
An advisory already flagged is `409 already_exploited`.
````

Proof. Flag the same advisory with a new key and expect 409.

### O1.75 · Builder · W1.1

Source lines 171-172

````text
`GET /advisories/{advisory_id}`
(ops) returns `{"advisory": {...}}`.
````

Proof. Read one advisory as ops and verify its state and shape.

### O1.76 · Builder · W1.1

Source lines 177-179

````text
POST /deployments/{deployment_id}/scans      scanner
{"day": 4, "packages": [{"package": "libz", "version": "1.0.0"}]}
→ 200 {"deployment": {...}}
````

Proof. Submit an authoritative scan and verify the deployment response.

### O1.77 · Builder · W1.1

Source lines 182

````text
The list replaces everything the deployment runs; an empty list means it runs nothing.
````

Proof. Replace a two-package scan with one package and then with an empty list.

### O1.78 · Builder · W1.1

Source lines 182-183

````text
A
package listed twice is `422 validation_failed`.
````

Proof. Reject duplicate scan package names.

### O1.79 · Builder · W1.1

Source lines 183-184

````text
A package and version that have not been
released is `409 unknown_release`.
````

Proof. Scan unknown package-version combinations and expect 409.

### O1.80 · Builder · W1.1

Source lines 187-192

````text
GET /deployments/{deployment_id}       team (own), ops
{"deployment": {"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                "windows": [0, 3],
                "packages": [{"package": "libz", "version": "1.0.0"}],
                "last_scan_day": 4}}
```
````

Proof. Read a deployment both as its team and as ops and verify all fields.

### O1.81 · Builder · W1.1

Source lines 194

````text
`packages` is in package order.
````

Proof. Scan packages out of order and assert alphabetical package order.

### O1.82 · Builder · W1.1

Source lines 194

````text
`last_scan_day` is `null` before the first scan.
````

Proof. Read an unscanned deployment and expect a null last_scan_day.

### O1.83 · Builder · W1.1

Source lines 197-199

````text
POST /deployments/{deployment_id}/changes      ops
{"day": 20, "criticality": 5, "windows": [1, 4]}
→ 200 {"deployment": {...}}
````

Proof. Change a deployment and validate the returned deployment.

### O1.84 · Builder · W1.1

Source lines 202

````text
A change carries `day` and at least one of `criticality` and `windows`, each as in §4.
````

Proof. Exercise individual and combined changes and reject day-only bodies.

### O1.85 · Builder · W1.1

Source lines 202-204

````text
From
the change's `day` on, the deployment has the new values: its record, its weights (§11) and
the plans asked for after the change (§10) use them.
````

Proof. Check current fields, risk and later plan eligibility use the changed values.

### O1.86 · Builder · W1.1

Source lines 204-205

````text
A change does not move the fix-by day
of an exposure already open.
````

Proof. Check the original fix-by remains after a change.

### O1.87 · Examiner · W1.3

Source lines 207-209

````text
The scanner reports a deployment on the first day it sees a change in what it runs. What
runs changes when a team carries out an upgrade from a plan, and when a team deploys on its
own.
````

Proof. Simulate upgrades and independent deployments followed by scanner reports.

### O1.88 · Builder · W1.1

Source lines 213

````text
An exposure is one deployment exposed to one advisory (§1, rule 2).
````

Proof. Check one exposure per deployment and advisory even with overlapping ranges.

### O1.89 · Builder · W1.1

Source lines 213-215

````text
It opens on the day
rule 2 starts to hold, through a scan or through the advisory's publication, and closes on
the day it stops holding.
````

Proof. Open via scan or advisory publication and close when the running version leaves the ranges.

### O1.90 · Builder · W1.1

Source lines 215

````text
An exposure that closes and later holds again is a new exposure.
````

Proof. Close and reopen the same pair and check its new opened_day and fix-by.

### O1.91 · Builder · W1.1

Source lines 217-220

````text
```json
{"deployment_id": "d1", "advisory_id": "A1", "package": "libz", "version": "1.0.0",
 "opened_day": 4, "fix_by": 34, "exploited": false, "overdue": false}
```
````

Proof. Validate the exposure response schema.

### O1.92 · Builder · W1.1

Source lines 222

````text
`version` is the version the deployment runs.
````

Proof. Scan a second vulnerable version and compare the exposed version.

### O1.93 · Builder · W1.1

Source lines 223-224

````text
`fix_by = opened_day + 7` for `severity` 90 or more, `+ 30` for 70 to 89, `+ 90` for 40 to
  69 and `+ 180` below 40.
````

Proof. Check severity values at all fix-by tier boundaries.

### O1.94 · Builder · W1.1

Source lines 225

````text
`exploited` is true once the advisory has an `exploited_day`.
````

Proof. Flag exploitation and verify the exposure projection updates.

### O1.95 · Builder · W1.1

Source lines 226

````text
`overdue` is true when the highest accepted `day` is greater than `fix_by`.
````

Proof. Advance through fix-by and then one day past it.

### O1.96 · Builder · W1.1

Source lines 228-229

````text
`GET /exposures` returns `{"exposures": [...], "has_more": bool}`: the open exposures in
`deployment_id` order, then `advisory_id`.
````

Proof. Check open-only list, order by both identifiers, and has_more.

### O1.97 · Builder · W1.1

Source lines 229-230

````text
A team sees only its own deployments' exposures;
ops sees all.
````

Proof. Compare a team projection to the ops projection.

### O1.98 · Builder · W1.1

Source lines 230-232

````text
Optional query parameters: `deployment_id` (only that deployment's), `limit`
(1 to 500, default 100) and `after` (`<deployment_id>/<advisory_id>`: the list continues
with the exposures that sort after it).
````

Proof. Exercise deployment filter, limit, default, and a cursor that seeks after the requested pair.

### O1.99 · Builder · W1.1

Source lines 232-233

````text
A `deployment_id` that is unknown, or is another
team's to a team, is `404 not_found`.
````

Proof. Use an unknown or out-of-scope deployment filter and expect 404.

### O1.100 · Builder · W1.1

Source lines 233-234

````text
A `limit` outside its range or an `after` that is not
two ids joined by `/` is `422 validation_failed`.
````

Proof. Reject malformed cursors and limits outside 1 to 500.

### O1.101 · Builder · W1.1

Source lines 239-243

````text
POST /plans           ops
{"day": 7, "slots": 12}
→ 201 {"plan": {"day": 7, "slots": 12,
                "upgrades": [{"deployment_id": "d1", "package": "libz", "version": "1.2.0"}]}}
```
````

Proof. Submit a valid plan and check status and response schema.

### O1.102 · Builder · W1.1

Source lines 245

````text
`slots` is an integer from 0 to 1,000.
````

Proof. Accept 0 and 1000 slots and reject outside the inclusive range.

### O1.103 · Specialist · W1.2

Source lines 245

````text
The plan follows rules 3 and 4 of §1.
````

Proof. Exercise eligibility and fill with independent fixture cases.

### O1.104 · Builder · W1.1

Source lines 245-246

````text
There is one
plan per day: asking for a plan for a day that already has one is `409 already_planned`.
````

Proof. Request a second plan on the same day with a different key.

### O1.105 · Specialist · W1.2

Source lines 248-249

````text
An upgrade closes an exposure when the advisory's ranges do not contain the upgrade's
version.
````

Proof. Check multiple ranges and require a destination outside all ranges of an exposure.

### O1.106 · Builder · W1.1

Source lines 249

````text
A plan changes nothing a deployment runs (§1, rule 1).
````

Proof. Compare exposure and installed state before and immediately after planning.

### O1.107 · Examiner · W1.3

Source lines 249-251

````text
Each deployment's team
carries out the plan's upgrades for it on the plan's day, and the scanner reports the
result (§8).
````

Proof. Play the simulator and ensure it applies plans and submits resulting scans.

### O1.108 · Builder · W1.1

Source lines 255-262

````text
An open exposure's **weight** on day `d` is

```
weight = criticality × severity × (10 if the advisory's exploited_day ≤ d else 1)
                                × (5 if d > fix_by else 1)
```

with the criticality the deployment has on day `d` (§8).
````

Proof. Check exact integer weights across criticality, exploitation and overdue transitions.

### O1.109 · Builder · W1.1

Source lines 264-268

````text
`GET /summary` (ops) returns the fleet as of the highest accepted `day`:

```json
{"day": 41, "open_exposures": 212, "overdue": 9, "exploited_open": 14, "risk": 187400}
```
````

Proof. Validate summary status, schema and as-of day.

### O1.110 · Builder · W1.1

Source lines 270

````text
`exploited_open` counts open exposures whose `exploited` is true.
````

Proof. Flag known advisories and check the count of currently open flagged exposures.

### O1.111 · Builder · W1.1

Source lines 270-271

````text
`risk` is the sum of the
weights of the open exposures on that day.
````

Proof. Compare summary risk to a sum of open exposure weights.

### O1.112 · Specialist · W1.2

Source lines 273-274

````text
A quarter's **loss** is the sum, over its days, of the weights of the exposures that hold
once that day's plan has been carried out.
````

Proof. Use audited simulator loss for a policy comparison.

### O1.113 · Builder · W1.1

Source lines 278-281

````text
`POST /releases`, `POST /advisories`, `POST /advisories/{id}/exploited`,
`POST /deployments/{id}/scans`, `POST /deployments/{id}/changes`, `POST /tokens` and
`POST /plans` require an `Idempotency-Key` header of 1 to 200 characters; a missing or
invalid one is `422 validation_failed`.
````

Proof. Exercise missing, empty and oversized retry keys on every listed mutation.

### O1.114 · Builder · W1.1

Source lines 283-284

````text
Keys are scoped to the caller, not to its token: a caller keeps its keys when it gets a new
token.
````

Proof. Reuse the same key for separate callers, then rotate one caller and replay its original request.

### O1.115 · Builder · W1.1

Source lines 284-286

````text
Repeating a request with the same key and the same body returns the first response
again, status and body, and changes nothing: no second release, advisory, scan, change or
plan.
````

Proof. Replay an accepted key and compare status, body and state.

### O1.116 · Builder · W1.1

Source lines 286

````text
That includes a first response that was a refusal.
````

Proof. Repeat a state-dependent refusal after it would otherwise succeed.

### O1.117 · Builder · W1.1

Source lines 286-287

````text
The same key with a different body
or on a different path is `409 idempotency_key_reuse`.
````

Proof. Reuse a key with different bodies and on different paths.

### O1.118 · Builder · W1.1

Source lines 287-288

````text
A repeat is recognised before the
`stale_time` check, so a retry of an earlier request still returns its response.
````

Proof. Advance the day then replay the original acknowledged request.

### O1.119 · Builder · W1.1

Source lines 290

````text
A repeat is recognised after a restart of the container (§2).
````

Proof. Restart without graceful shutdown and compare a replayed request.

### O1.120 · Builder · W1.1

Source lines 294-297

````text
`GET /_test/export` returns a JSON document from which `POST /_test/import` restores the
service: the teams, deployments and tokens of the reset, every release, advisory, scan,
change, new token, exposure and plan, the highest accepted `day`, and the completed
responses of §12.
````

Proof. Export all state categories, import elsewhere, and compare effective state and response cache.

### O1.121 · Builder · W1.1

Source lines 297

````text
A successful import returns `204`.
````

Proof. Check successful import returns 204 without a body.

### O1.122 · Builder · W1.1

Source lines 297-298

````text
After an import, the service behaves as
the exporting one would have.
````

Proof. Apply identical future requests to the source and imported service.

### O1.123 · Builder · W1.1

Source lines 298-299

````text
An import of
a document the service did not produce is `422 validation_failed` and changes nothing.
````

Proof. Reject a foreign or malformed export and verify no state change.

### O1.124 · Specialist · W1.2

Source lines 313-314

````text
How well a quarter went is its loss (§11). A service that plans better than this policy ends
the same quarter with a lower one.
````

Proof. Compare audited simulator loss with the starting policy on a fixed seed.

### O1.125 · Examiner · W1.3

Source operator task

````text
- Accept (Examiner, on a fresh clone <X> of the delivered revision, every run with --mode isolated --build <X>/stage-N --implementation-stage N): suites 1 and N in one run with --previous-build <X>/stage-<N-1>, and each suite k between them alone with --previous-build <X>/stage-<k-1>; stage 1 runs --stages 1 alone. ACCEPTED needs every suite's weighted file pass rate in report.json at 0.5 or more (weight 1 unless given), recorded gaps or not. The last stage may use --repo <X> --stage N --mode isolated instead; never use --repo before it, as it adds a next-stage probe.
````

Proof. Gate a pinned revision in a fresh clone with isolated suite 1 and read the suite's weighted rate from report.json.

### O1.126 · Examiner · W1.3

Source operator task

````text
- Simulator, a named checker: in <K>/challenges/exposure/test, w = world_N.World(world_N.make_quarter(seed, **keywords it defines), world_N.Http(url), N); w.play(); world_N.audit(w).
````

Proof. Run world_1 with a documented seed for both the default and largest supplied profiles. Use the default make_quarter arguments for one and world_1.largest() as the keyword arguments for the other. Record each audit, loss and timing.

### O1.127 · Examiner · W1.3

Source operator task

````text
- Offline (Examiner, tier 2): .venv/bin/python -m harness check <X> --track exposure. Until the operator adds the room file it prints exactly two lines, the room.json-is-missing line and "1 problem(s)"; anything else is a defect.
````

Proof. Capture both CLI lines verbatim on a fresh clone and compare with the expected missing-room diagnostic.

### O1.128 · Lead · W1.4

Source operator task

````text
A stage closes when Examiner has ACCEPTED one revision on a fresh clone and you post STAGE CLOSED rev <full sha> with its record in records/. Then open the next spec. End with a final report to all seats in records/ and then the room, once no seat has work running and the Offline check is as expected on a fresh clone of main; nobody posts after it.
````

Proof. Commit a stage-close record and identify the exact ACCEPTED revision before opening the next spec. Archive the final report after the fresh-clone offline check.

### O1.129 · Examiner · W1.3

Source held.py, quarter_score and score

````text
A quarter on which the service
breaks a rule, answers late or misreports what it was told scores 0.
````

Proof. Check world audit and request timings before interpreting quarter score. Record any harness-reported held result, without opening the data key.
