# Crestron API

- [CresNext API Assessment](#cresnext-api-assessment) covers read-only HTTPS behavior on the CP4N and TS-1070.
- [SSH CLI Reference](ssh-cli/README.md) covers the device console over SSH, starting with 4-Series command discovery.

## CresNext API Assessment

This package contains the [findings](FINDINGS.md), an [independent review brief](INDEPENDENT_REVIEW_BRIEF.md), the [evidence CSVs](evidence/), and the [assessment scripts](scripts/). The evidence copies redact configured hostnames. They contain no session cookies, passwords, certificate entry keys, or full response bodies.

## Reproduce one response in your terminal

From this folder on a machine that can reach the lab CP4N, run the following with Python 3. The password prompt hides input, and the script prints the controller's JSON in the terminal.

```bash
python3 reproduce_cp4n_missing_field.py https://cp4n.example --insecure
```

The first GET checks the running firmware. The second requests `TimeZoneString` and prints whether that field exists in the reply. The script opens and closes an authenticated web session and only reads device properties. `--insecure` is for the isolated lab controller's self-signed HTTPS certificate. Use the controller's HTTPS name and `--ca-file /path/to/trusted-ca.pem` when the certificate can be verified. Use `--username` if needed.

## Run the assessment scripts

The copies under `scripts/` are the current versions of the scripts used in the lab. They include the follow-up improvements to response size handling and diagnostic labels. They use Python's standard library and prompt for the device password. Set `CRESTRON_DEVICE_HOST` to the hostname or IP of your authorized lab target. The batch scripts accept the lab devices' self-signed certificates.

Run this block from the package folder to initialize a fresh results directory. The catalog builder fetches the current public Crestron SDK and writes local catalogs. To use the original snapshot, copy the two `*_CRESNEXT_ENDPOINTS.csv` files from `evidence/` into the new `outputs/` directory instead of running the builder.

```bash
mkdir -p outputs
python3 scripts/build_cresnext_catalog.py
python3 scripts/select_cp4n_post_catalog.py
```

Choose `CP4N` or `TS-1070` and run the four steps in order. The initial readback creates the CSV header and records the model and firmware. The audit verifies the configured target firmware before testing its documented reads. The recheck expects one initial audit per path in the CSV. Use a fresh run directory when repeating a full assessment. The filenames retain the original lab date, and the rows have actual UTC timestamps.

```bash
model=CP4N
export CRESTRON_DEVICE_HOST=cp4n.example
python3 scripts/crestron_api_readback.py "$model"
python3 scripts/cp4n_api_audit.py "$model"
python3 scripts/cp4n_api_recheck.py "$model"
python3 scripts/cp4n_api_alias_probe.py "$model"
```

| Script | Purpose |
| --- | --- |
| `build_cresnext_catalog.py` | Builds the 4-Series and 70-Series property catalogs from the public SDK. |
| `select_cp4n_post_catalog.py` | Selects all POST-capable rows for planning a separate write assessment. |
| `crestron_api_readback.py` | Reads identity, firmware, and selected settings into the device CSV. |
| `cp4n_api_audit.py` | Tests documented GET paths on either model and records field presence and HTTP status. |
| `cp4n_api_recheck.py` | Retries exceptions and checks parent objects for the same fields. |
| `cp4n_api_alias_probe.py` | Compares WebSocket store casing and representative certificate-entry requests. |

Generated outputs go under `outputs/`. The detailed audit rows omit returned values and collection keys. The basic readback rows include selected device values such as hostname, so redact those before sharing new runs externally. The packaged `evidence/` files already have the hostnames redacted.
