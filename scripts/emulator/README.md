# AWS Emulator integration tests

Run the following from the repository root.

```sh
./scripts/integration.sh emulator
```

The tests call 21 operations across 7 services from a separate Pome that imports the generated SDK.
Each scenario runs in its own Node.js process.
If a scenario fails, the remaining ones still run, and the exit code is 1 if there is at least one failure.

| Service | Operations and checks |
| --- | --- |
| [STS](src/sts.emel) | Checks the emulator's account ID with GetCallerIdentity |
| [S3](src/bucket.emel) | Tests a key containing spaces and binary data with CreateBucket, ListBuckets, PutObject, ListObjectsV2, GetObject, DeleteObject, and DeleteBucket, and checks the list again after deletion |
| [DynamoDB](src/dynamodb.emel) | Tests the primary key value with ListTables, CreateTable, DescribeTable, PutItem, GetItem, and DeleteTable |
| [Secrets Manager](src/secrets_manager.emel) | Runs CreateSecret, GetSecretValue, and DeleteSecret, and checks that getting the secret again after deletion returns InvalidRequestException or ResourceNotFoundException |
| [Lambda](src/lambda.emel) | Checks ListFunctions and the ResourceNotFoundException that GetFunction returns for a function that does not exist |
| [CloudWatch](src/cloudwatch.emel) | Decodes the ListMetrics response and checks that there is no next page |
| [EC2](src/ec2.emel) | Decodes the DescribeInstances response and checks the list in its initial state |

For DynamoDB, the test waits for the table to become ACTIVE by calling DescribeTable up to 40 times at 250 ms intervals.
The total number of HTTP requests therefore varies.
The queries for a deleted secret and a function that was never created intentionally test decoding of HTTP 4xx responses.

## Environment

[run.sh](run.sh) assumes a dedicated instance in its initial state.
Reusing an existing instance leaves behind created resources and secrets pending deletion, so use the command from the repository root for retries as well.

The launch script passes a temporary directory in `EMULATOR_DIR`.
In this directory, `credentials` and `ca.pem` are the credentials and CA certificate issued by the instance, and `port` is the port number on the host.
[local.mjs](local.mjs), which is copied to the same directory, is loaded first with the Node.js `--import` option.
The SDK signs requests as usual with the test credentials.
Within the test process, the HTTP client's `fetch` calls are replaced so that the TLS connection is pinned to `127.0.0.1` while the signed Host, path, and query are preserved.
Redirects are not followed.
For each response, `EMULATOR_HTTP` and the status code are written to standard output.
