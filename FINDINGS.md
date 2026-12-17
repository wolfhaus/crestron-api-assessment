# CresNext API findings for Crestron Support

We are evaluating CresNext for a web-based device management gateway. These results were collected with authenticated HTTPS reads on a CP4N running `2.8006.00323` and a TS-1070 running `3.003.0029`. The working firmware read was used as a control. The public SDK baselines cited by Crestron are `2.8003.00056.01` for 4-Series and `3.002.0034.001` for TSW-70 Series. [4-Series reference](https://sdkcon78221.crestron.com/sdk/4-Series-API/Content/Topics/API-Reference.htm) · [70-Series reference](https://sdkcon78221.crestron.com/sdk/TSW-70-API/Content/Topics/API-Reference.htm)

## Reproducible examples

| Case | Observed response |
| --- | --- |
| CP4N `GET /Device/SystemClock/TimeZoneString` | HTTP 200 with `{"Device":{}}`. A control GET to `/Device/DeviceInfo/DeviceVersion` returned `2.8006.00323` in the same session. Reproduced again with the standalone terminal script. |
| `GET /Device/CertificateStore/WebSocket` versus `/Device/CertificateStore/Websocket` | On both models, both spellings returned HTTP 200. Only `Websocket` returned the store. `MaxEntries`, `IsCsrSupported`, and `Certificates` followed the same casing. |
| Root certificate collection versus individual certificate-name read | A parent collection read returned the names. Representative individual name reads omitted the field with encoded and literal colons in the entry key. The CP4N Intermediate collection showed the same behavior for a sampled entry. |

## Assessment coverage

| Outcome | CP4N | TS-1070 |
| --- | ---: | ---: |
| Distinct documented GET paths and templates accounted for | 535 | 473 |
| Expected field returned on the initial direct GET | 222 | 351 |
| Recovered through corrected casing | 4 | 4 |
| Found through a parent response in the follow-up | 24 | 14 |
| Direct response omitted the field and the follow-up found no parent match | 144 | 41 |
| Collection template remained unresolved | 141 | 63 |

An unresolved template means the test client did not obtain a concrete index or dictionary key to use. It leaves support open. The initial resolver sampled a structured entry and did not enumerate all entries. The historical CP4N log did not preserve a verified parent response for every omission. The audit used the fixed lab IPs with self-signed HTTPS and did not establish the minimum account role for each property. The test scope was read-only. Certificate uploads, configuration writes, and WebSocket telemetry remain unverified.

## Questions for support

1. Is `Websocket` the supported `CertificateStore` path on both tested firmware versions? Are property paths case-sensitive across the rest of the API?
2. For `SystemClock/TimeZoneString`, is the documented property supported on the CP4N? If it is unavailable under this path, what is the supported way to read the timezone? Can a caller distinguish unsupported, unavailable, and unset fields when the response is HTTP 200?
3. For certificate collections and other indexed properties, what is the supported way to discover keys and read an individual entry? Should callers read and filter the collection instead?

The [CP4N evidence CSV](evidence/CP4N_API_READBACK_2026-12-17.csv) and [TS-1070 evidence CSV](evidence/TS-1070_API_READBACK_2026-12-17.csv) contain the request paths, statuses, and outcome labels. The [standalone terminal script](reproduce_cp4n_missing_field.py) reproduces the timezone example.
