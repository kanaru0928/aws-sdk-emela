# Smoke tests from the AWS models

Run these tests from the repository root.
They require the Python 3 standard library and the [integration test environment](../../README.md#integration-tests-with-aws-emulator).

```sh
./scripts/integration.sh smoke
```

The tests load the cases of every service that has `smithy.test#smokeTests` from the [pinned AWS models](../../README.md#regeneration).
An Emela app is generated for each service from the test case inputs and the declarations in `src/types.emel` and `src/lib.emel` of each SDK.
Each app runs the cases for its service sequentially.
Set `JOBS` to change how many services run in parallel. The default is 4.

The apps and build logs are written to `target/smoke/services/<service>/`, and the results to `target/smoke/results.json`.
The generated apps are launched through a dedicated communication layer, which checks at runtime that it has been initialized for AWS Emulator.
The development subcommand `scripts/smoke/run.sh` requires `AWS_MODELS`, which contains the model JSON files, and `EMULATOR_DIR`, which points to a running environment dedicated to testing.

## Evaluation

The tests read `expect` as defined in the [Smithy specification](https://github.com/smithy-lang/smithy/blob/1.75.1/smithy-smoke-test-traits/src/main/resources/META-INF/smithy/smithy.test.smithy) and evaluate 228 cases that expect success and 255 cases that expect failure.

- `passed` means an HTTP 2xx response and normal completion of the SDK when success is expected, or an HTTP 4xx response and a service error when failure is expected.
  If `errorId` is present, the error name is also compared.
  Differences in letter case and underscores are ignored to account for name conversion during generation.
- `failed` covers responses that differ from the expectation, decoding failures, and similar cases.
  The official definition allows any error for a failure without `errorId`, but here HTTP 5xx is always a mismatch so that responses such as HTTP 501 from the emulator are not wrongly counted as passed.
- `unsupported` means a condition that cannot be specified in the SDK.
  For the 10 cases with `vendorParams.useDualstack` and the 2 cases with `vendorParams.uri`, the response is recorded using the normal endpoint configuration and excluded from the passed count.
  If no Region is specified, `us-east-1` is used.
- `error` covers build, execution, and communication failures, and cases where exactly one HTTP response cannot be confirmed.

Mismatches also include features the emulator does not support and differences in resources prepared in advance.
The results do not guarantee compatibility with real AWS.

## Regression comparison

By default, the exit code is 0 only when all cases pass.
After reviewing the known differences, save the previous results to another path to detect only regressions.

```sh
cp target/smoke/results.json target/smoke/baseline.json
SMOKE_BASELINE=target/smoke/baseline.json ./scripts/integration.sh smoke
```

The summary and report always record all results of the current run.
Only mismatches and unsupported cases identical to the previous run are tolerated. New mismatches or unsupported cases, changes in failure details, missing cases, and build or communication failures result in a nonzero exit code.

To check only the evaluation and comparison logic, run `python3 -B scripts/smoke/test_smoke.py`.
The emulator is not required.
