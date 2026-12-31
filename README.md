# aws-sdk-emela

An unofficial AWS SDK for [Emela](https://docs.emela.dev).
It is generated with [smithy-emela](https://github.com/kanaru0928/smithy-emela/tree/v0.1.1) from the [Smithy models published by AWS](https://github.com/aws/api-models-aws/tree/88ab1a994561feb7bb5b19a15c159646b392e552/models).

It provides 460 services as individual Pomes, with types and effects for 21,003 operations.
Add only the Pomes for the services you need to your dependencies.

The SDK is tested with the JS target of Emela 0.29.2 and Node.js 26.13.1.
Some features, such as operations that use EventStream, are not supported. See [Limitations](#limitations).

## Quick start

This guide builds an app that lists your DynamoDB table names.
You need Emela and Node.js.

### 1. Create an app and add the SDK

```sh
emela new hello-aws
cd hello-aws
emela pome add --allow-external github.com/kanaru0928/aws-sdk-emela/dynamodb
emela pome add --allow-external github.com/kanaru0928/aws-emela-runtime
emela pome add --allow-external github.com/kanaru0928/http-client-emela
```

Each service is a separate Pome. To use another service, replace `dynamodb` with its directory name in this repository.
[aws-emela-runtime](https://github.com/kanaru0928/aws-emela-runtime) provides credentials, and [http-client-emela](https://github.com/kanaru0928/http-client-emela) provides HTTP communication.
`--allow-external` allows the external functions used for signing and HTTP communication.

### 2. Send a request

Replace the contents of `src/main.emel` with the following.

```emela
import AwsDynamoDb.{DynamoDb20120810, DynamoDb20120810Client}
import AwsDynamoDb.Types.{ListTablesInput}
import AwsRuntime
import Client.Node.{SystemHttp}
import Std.Clock.{SystemClock}
import Std.Console.{Console, SystemConsole}

fn main() {
  config = AwsDynamoDb.make_config("ap-northeast-1", AwsRuntime.default_provider())
  with (
    SystemConsole,
    SystemClock,
    SystemHttp(max_request: 65536, max_response: 1048576),
    DynamoDb20120810Client(config:),
  ) {
    console <- Console
    client <- DynamoDb20120810
    result = client.list_tables(ListTablesInput(exclusive_start_table_name: None, limit: None))
    result.table_names.or([]).each(|table| console.print_line(table.value))
  }
}
```

Set up your [credentials](#credentials) and run the app.
`emela run` sends a real request to AWS.

```sh
emela run
```

This repository also includes an [example](examples/identity/src/main.emel) that calls STS in the Tokyo Region and prints the caller's account ID.
To run it, clone this repository and run `emela pome install` and `emela run` in `examples/identity`.

## Usage

### Find services and operations

Each line of the [service list](scripts/services.txt) contains a directory name, the module name to import, and the number of operations.
For example, `s3 AwsS3 115` means that `AwsS3` in [s3](s3) has 115 operations.

For each service, see `pub effect` in `src/lib.emel` for the operations, and `src/types.emel` for the input and output types and errors.
Running `emela doc` in a service directory generates API documentation at `target/emela/doc/index.html`.

The tests for the following services contain example requests.

| Service | Module | Examples in tests |
| --- | --- | --- |
| S3 | `AwsS3` | [ListObjectsV2](s3/test/signed_request.emel), [GetObject and SelectObjectContent](s3/test/additional_operations.emel) |
| DynamoDB | `AwsDynamoDb` | [GetItem](dynamodb/test/signed_request.emel) |
| Lambda | `AwsLambda` | [GetFunction](lambda/test/signed_request.emel) |
| Secrets Manager | `AwsSecretsManager` | [GetSecretValue](secrets-manager/test/signed_request.emel) |
| STS | `AwsSts` | [GetCallerIdentity and AssumeRoleWithWebIdentity](sts/test/additional_operations.emel) |
| EC2 | `AwsEc2` | [DescribeInstances](ec2/test/signed_request.emel) |
| CloudWatch | `AwsCloudWatch` | [ListMetrics](cloudwatch/test/signed_request.emel) |
| Account Access Runtime | `AwsAccountAccessRuntime` | [ListRoles](account-access-runtime/test/bearer.emel) |

`Lib` and `Types` in the tests are modules within the same Pome.
To use S3 from another app, import `AwsS3` and `AwsS3.Types`.

### Configure a client

For services that use SigV4, `make_config` takes a Region and a credentials provider.
Always pass the Region as an argument. The `AWS_REGION` environment variable is not read.

`max_request` and `max_response` of `SystemHttp` set the maximum request and response body sizes in bytes.
Adjust them to the size of your data when you handle large payloads such as S3 objects.

### Credentials

`AwsRuntime.default_provider()` looks for credentials in the following order.

1. The environment variables `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and `AWS_SESSION_TOKEN`
2. A static profile in the shared files (`~/.aws/config` and `~/.aws/credentials`), selected with `AWS_PROFILE`
3. ECS container credentials
4. EC2 IMDSv2

SSO, assuming roles, and obtaining credentials from external commands are not supported.
To pass values directly, use `AwsRuntime.credentials` and `Auth.fixed` ([example](dynamodb/test/signed_request.emel)).

Credentials are obtained when you call `make_config` and are not refreshed automatically.
Create a new config when they expire.

### Handle errors

Each operation fails with either a service-specific error defined in the AWS model or `ClientError`, which is common to the whole SDK.
To handle `ClientError`, run `emela pome add github.com/kanaru0928/smithy-emela-runtime` and import `SmithyEmelaRuntime.{ClientError}`.
The following example handles a missing table separately from other failures.

```emela
message = {
  _ = client.describe_table(DescribeTableInput(table_name: Some(TableArn(value: "demo"))))
  "found"
} escape {
  ResourceNotFoundException(_) -> "not found"
  ClientError(operation, _)    -> "#{operation} failed"
  _                            -> "other error"
}
```

The second value of `ClientError` is the kind of failure.

| Kind | Meaning |
| --- | --- |
| `Input` | The request could not be built, the endpoint could not be resolved, or the operation is not supported |
| `Auth` | The request could not be signed, for example because the credentials have expired |
| `Transport` | HTTP communication failed |
| `Decode` | The response could not be decoded |
| `UnknownServiceError` | The service returned an error that is not defined in the model |

### Versioning

Each service has its own version, published as a Git tag such as `s3/v0.1.0`.
A model update releases only the services whose generated code has changed, and raises their minor version.
Such an update can break existing code, for example when a field is added to an input type.

## Limitations

- According to the [smithy-emela statistics](https://github.com/kanaru0928/smithy-emela/blob/v0.1.1/docs/aws-generation.md), the initial generation contained 20,896 SigV4 operations, 40 HTTP Bearer operations, and 49 anonymous operations.
  Not all operations have been tested for compatibility with the actual services.
- Operations that use EventStream return `Input` of `ClientError` and send nothing.
  Regular streaming blobs are held in memory in full as `Bytes`.
- The following are not supported: local HTTP connections for AppConfig Cloud Extension, CloudFront KeyValueStore paths that require an ARN and SigV4a, and some endpoints that require a custom URL or additional headers.
  If an endpoint cannot be resolved, the operation fails before sending.
- Paginated APIs return one page per call.

## Development

This section describes how to verify, update, and regenerate the SDK.
You do not need it if you only use the generated SDK.

### Verification

```sh
./scripts/check.sh
```

This script checks that the service list matches the number of Pomes, that service and module names are unique, and that each service has the expected number of operations.
It runs `emela pome install` and `emela check` for every Pome, and `emela test` for services that have tests.
Finally, it type-checks and builds the STS example.
Logs for each service are kept in `target/check/`.
The default parallelism is 4. If memory is limited, run `JOBS=1 ./scripts/check.sh`.
The tests use `TestHttp` and dummy credentials, and send nothing to AWS.

#### Integration tests with AWS Emulator

Each run starts an empty AWS Emulator, following the [official container instructions](https://docs.aws.amazon.com/emulator/latest/userguide/getting-started-docker.html).
Start Podman and run the following commands from the repository root.
To use Docker, set `CONTAINER_ENGINE=docker`.

| Command | Scope |
| --- | --- |
| `./scripts/integration.sh emulator` | Runs [integration tests for 7 services](scripts/emulator/README.md) that combine 21 operations, reading back written values and checking error types |
| `./scripts/integration.sh smoke` | Runs every case in the pinned models as [smoke tests](scripts/smoke/README.md) and summarizes the results |

The first run builds an image from the official LTS package for Arm64 or x86_64. Later runs reuse the local `localhost/aws-sdk-emela-test:lts`.
To compare results on the same version, set `EMULATOR_IMAGE` to a compatible image that is already built.
The actual version is printed at startup.
The container memory limit is 2 GiB.

The tests use temporary credentials and a CA certificate issued by the emulator.
A Node.js test module preserves the Host of the signed request and pins the TLS connection to a temporary port on `127.0.0.1`.
Real AWS credentials are not required.
Telemetry is disabled, and the container and temporary credentials are deleted on exit.

The smoke tests require Python 3 and the GitHub CLI.
To use pinned models you have already downloaded, set `AWS_MODELS` to a directory that directly contains a `<service>.json` file for each service.
Results are saved to `target/smoke/results.json`.
Differences between the expectations for real AWS and the emulator's behavior are also reported as mismatches, so check the HTTP status and the SDK error type of failed cases.

### Automatic updates of AWS models and the generator

The [update workflow](.github/workflows/update-models.yml) runs daily at 09:17 JST and on manual dispatch, and looks up the latest commit that changed `models/` on the upstream `main` branch.
[Dependabot](.github/dependabot.yml) checks the `smithy-emela` tags daily and proposes a workflow update when a new version is available.
The update workflow also runs when a change to it lands on `main`.

If the [model commit](scripts/aws-models.rev) or the [generator version](scripts/smithy-emela.rev) differs from the previous generation, the workflow regenerates the SDK. If `./scripts/check.sh` succeeds, it creates or updates a PR from the dedicated `automation/aws-models` branch.
Automatic updates overwrite this branch.
If the model for an existing service is missing, the workflow logs the service name and stops the update.
`lookoutequipment` and `proton`, which have already been removed upstream, continue to use their old models.

To run the workflow, enable "Allow GitHub Actions to create and approve pull requests" under Settings → Actions → General in the repository.
The workflow does not approve or merge PRs.

### Releases

When a change to a service's `Pome.toml` lands on `main`, the [tag workflow](.github/workflows/tag.yml) creates a `<service>/v<version>` tag for each version that does not have one yet.
Published versions cannot be changed, so raise `version` whenever you change a service by hand.

### Regeneration

Regeneration requires JDK 25, sbt 2.1.4, Bash, tar, an authenticated GitHub CLI, and Emela 0.29.2.
Set `SMITHY_EMELA` to a checkout of [smithy-emela](https://github.com/kanaru0928/smithy-emela/tree/v0.1.1) that has the `sdk/generate` task.
If `SMITHY_EMELA` is omitted, `.context/tmp/smithy-emela` in this repository is used.

```sh
SMITHY_EMELA=/path/to/smithy-emela ./scripts/generate.sh
./scripts/check.sh
```

The [generation script](scripts/generate.sh) downloads the pinned AWS models and the Smithy 1.75.1 traits.
The [model download script](scripts/aws-models.sh) takes the services in [aws/api-models-aws](https://github.com/aws/api-models-aws/tree/88ab1a994561feb7bb5b19a15c159646b392e552/models) and adds `lookoutequipment` and `proton` from [the same repository before their removal](https://github.com/aws/api-models-aws/tree/b62fee37db08daa9e8155b8217b59c755bf40ea0/models).
To use identical inputs you have already downloaded, set `AWS_MODELS` to a directory that directly contains a `<service>.json` file for each service, and `SMITHY_TRAITS` to a directory containing the [specified traits](https://github.com/kanaru0928/smithy-emela/blob/v0.1.1/scripts/verify-aws.sh).

`sbt sdk/generate` assembles a Smithy Build configuration for each service and generates each Pome directly with the `emela` plugin.
After generation and `emela fmt` succeed in a temporary directory, only `Pome.toml`, `src/lib.emel`, and `src/types.emel` of each service and the [service list](scripts/services.txt) are updated.
Tests, examples, and `Pome.lock` are not overwritten by regeneration.
If the generated `Pome.toml` or `src/` of a service differs from the current commit, the minor version of that service is raised.
New services start at `0.1.0`.
When a service supports multiple protocols, the generator selects one in ascending order of ID, so CloudWatch changed from RPC v2 CBOR in the old sample to AWS JSON 1.0.
