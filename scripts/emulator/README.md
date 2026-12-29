# AWS Emulator 統合テスト

リポジトリのルートで次を実行します。

```sh
./scripts/integration.sh emulator
```

7 サービス、21 操作を、生成済み SDK をインポートする別の Pome から呼び出します。
各シナリオは独立した Node.js プロセスで動作します。
失敗したシナリオがあっても残りを実行し、失敗が 1 件以上なら終了コードを 1 にします。

| サービス | 操作と検証内容 |
| --- | --- |
| [STS](src/sts.emel) | GetCallerIdentity でエミュレーターのアカウント ID を確認 |
| [S3](src/bucket.emel) | CreateBucket、ListBuckets、PutObject、ListObjectsV2、GetObject、DeleteObject、DeleteBucket で空白を含むキーとバイナリを検証し、削除後の一覧を再確認 |
| [DynamoDB](src/dynamodb.emel) | ListTables、CreateTable、DescribeTable、PutItem、GetItem、DeleteTable で主キーの値を検証 |
| [Secrets Manager](src/secrets_manager.emel) | CreateSecret、GetSecretValue、DeleteSecret を実行し、削除後の再取得で InvalidRequestException または ResourceNotFoundException を確認 |
| [Lambda](src/lambda.emel) | ListFunctions と、存在しない関数の GetFunction が返す ResourceNotFoundException を確認 |
| [CloudWatch](src/cloudwatch.emel) | ListMetrics の応答を復号し、次ページがないことを確認 |
| [EC2](src/ec2.emel) | DescribeInstances の応答を復号し、初期状態の一覧を確認 |

DynamoDB はテーブルが ACTIVE になるまで 250 ms 間隔、最大 40 回の DescribeTable で待機します。
このため HTTP リクエストの総数は変わります。
削除後のシークレットと未作成の関数を照会するときは、HTTP 4xx の復号を意図的に検証します。

## 実行環境

[run.sh](run.sh) は初期状態の専用インスタンスを前提とします。
既存のインスタンスを使い回すと作成済みのリソースや削除待ちのシークレットが残るため、再試行もルートのコマンドから行ってください。

起動スクリプトは一時ディレクトリを `EMULATOR_DIR` で渡します。
この中の `credentials` と `ca.pem` はインスタンスが発行した認証情報と CA 証明書、`port` はホスト側のポート番号です。
同じディレクトリにコピーする [local.mjs](local.mjs) を Node.js の `--import` で先に読み込みます。
SDK はテスト用の認証情報で通常どおり署名します。
HTTP クライアントの `fetch` 呼び出しをテスト用プロセス内で置き換え、署名対象の Host、パス、クエリを保持しながら、TLS の接続先を `127.0.0.1` に固定します。
リダイレクトは追跡しません。
応答ごとに `EMULATOR_HTTP` とステータスコードを標準出力へ記録します。
