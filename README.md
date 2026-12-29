# aws-sdk-emela

[固定版の AWS モデル](https://github.com/aws/api-models-aws/tree/2db75858fb106a3570a7f936172e785c7b2f12c1/models) から生成した Emela 用 SDK です。
459 サービスを個別の Pome として収録し、20,985 操作の型と `effect` を提供します。
このうち EventStream を使う操作の HTTP handler は送信前に失敗します。

[サービス一覧](scripts/services.txt) には、各行にディレクトリ名、インポートするモジュール名、操作数を記載しています。
例えば `s3 AwsS3 115` は [s3](s3) の `AwsS3` に 115 操作があることを示します。
操作は各サービスの `src/lib.emel` の `pub effect`、入出力型とエラーは `src/types.emel` で確認できます。

## 利用方法

Emela 0.29.2 の JS ターゲットと Node.js 26.13.1 で検証しています。
リポジトリのルートで次を実行すると、認証済みの GitHub CLI で固定版のランタイムを取得し、[STS のサンプル](examples/identity/src/main.emel) をビルドします。
この手順では AWS に接続しません。

```sh
./scripts/runtime.sh
cd examples/identity
emela pome install
emela check
emela build
```

実際に AWS に接続する場合だけ、認証情報を設定してサンプルのディレクトリで `emela run` を実行します。
東京リージョンの STS で呼び出し元のアカウント ID を取得して表示します。

### 依存関係

[aws-emela-runtime の固定コミット](https://github.com/kanaru0928/aws-emela-runtime/tree/fbce9ced49d9afee1fd0037133d9f98939022ca5) と同梱の `sigv4` を使います。
両方のマニフェストに合わせて依存バージョンを `v0.1.0` としていますが、公開タグの同版には必要な API がありません。
`scripts/runtime.sh` は両方を `target/aws-emela-runtime` に展開します。
手元の Git リポジトリから同じコミットを取り出すには、初回に `AWS_EMELA_RUNTIME=/path/to/aws-emela-runtime ./scripts/runtime.sh` と指定します。

利用側の [Pome.toml の例](examples/identity/Pome.toml) に従い、必要なサービスの依存と `[replace]` のパスを利用側のディレクトリに合わせてください。
依存先の置換は引き継がれないため、アプリ側にもランタイムと `sigv4` の両方の置換が必要です。
`[external]` では署名処理と HTTP 通信に使う外部関数を許可します。

### リクエストの例

| サービス | モジュール | テストでの使用例 |
| --- | --- | --- |
| S3 | `AwsS3` | [ListObjectsV2](s3/test/signed_request.emel)、[GetObject と SelectObjectContent](s3/test/additional_operations.emel) |
| DynamoDB | `AwsDynamoDb` | [GetItem](dynamodb/test/signed_request.emel) |
| Lambda | `AwsLambda` | [GetFunction](lambda/test/signed_request.emel) |
| Secrets Manager | `AwsSecretsManager` | [GetSecretValue](secrets-manager/test/signed_request.emel) |
| STS | `AwsSts` | [GetCallerIdentity と AssumeRoleWithWebIdentity](sts/test/additional_operations.emel) |
| EC2 | `AwsEc2` | [DescribeInstances](ec2/test/signed_request.emel) |
| CloudWatch | `AwsCloudWatch` | [ListMetrics](cloudwatch/test/signed_request.emel) |
| Account Access Runtime | `AwsAccountAccessRuntime` | [ListRoles](account-access-runtime/test/bearer.emel) |

テスト内の `Lib` と `Types` は同じ Pome 内のモジュールです。
別のアプリから S3 を使う場合は `AwsS3` と `AwsS3.Types` をインポートします。
SigV4 用の `make_config` はリージョンと認証情報プロバイダーを受け取ります。
`AwsRuntime.default_provider()` は環境変数、共有ファイルの静的プロファイル、ECS、EC2 IMDSv2 の順に探索します。
認証情報の期限が切れた場合は設定を作り直してください。

## 検証

```sh
./scripts/check.sh
```

ランタイムを準備し、一覧と Pome の件数の一致、サービス名とモジュール名の重複、各サービスの操作数を検査します。
全 Pome で `emela pome install` と `emela check` を実行し、テストがあるサービスでは `emela test` も実行します。
最後に STS サンプルを型チェックしてビルドします。
サービス別のログは `target/check/` に残ります。
既定の並列数は 4 で、メモリが限られる場合は `JOBS=1 ./scripts/check.sh` と指定できます。
テストは `TestHttp` とダミーの認証情報を使い、実 AWS には送信しません。

### AWS Emulator を使った統合テスト

[公式のコンテナ手順](https://docs.aws.amazon.com/emulator/latest/userguide/getting-started-docker.html) に沿って、実行ごとに空の AWS Emulator を起動します。
Podman を起動して、リポジトリのルートで次のコマンドを実行します。
Docker を使う場合は `CONTAINER_ENGINE=docker` を指定します。

| コマンド | 検証範囲 |
| --- | --- |
| `./scripts/integration.sh emulator` | [7 サービスの統合テスト](scripts/emulator/README.md) で 21 操作を組み合わせ、書き込んだ値の読み戻しやエラー型を確認 |
| `./scripts/integration.sh smoke` | [Smoke Tests](scripts/smoke/README.md) で固定モデルにある全ケースを集計 |

初回は Arm64 または x86_64 用の公式 LTS パッケージからイメージをビルドし、以降はローカルの `localhost/aws-sdk-emela-test:lts` を再利用します。
同じバージョンで比較する場合は `EMULATOR_IMAGE` にビルド済みの互換イメージを指定します。
起動時に実際のバージョンを表示します。
コンテナのメモリ上限は 2 GiB です。

テストではエミュレーターが発行する一時認証情報と CA 証明書を使います。
Node.js のテスト用モジュールが署名したリクエストの Host を保持し、TLS の接続先を `127.0.0.1` の一時ポートに固定します。
実 AWS の認証情報は不要です。
テレメトリを無効にし、終了時にコンテナと一時認証情報を削除します。

Smoke Tests では Python 3 と GitHub CLI を使います。
取得済みの固定モデルを使う場合は `AWS_MODELS` にサービスごとの `<サービス名>.json` を直接配置したディレクトリを指定できます。
結果は `target/smoke/results.json` に保存します。
実 AWS 向けの期待値とエミュレーターの動作が異なる場合も不一致として報告するため、失敗したケースは HTTP ステータスと SDK のエラー型を確認してください。

## AWS モデルと生成器の自動更新

[更新ワークフロー](.github/workflows/update-models.yml) は毎日 09:17（日本時間）と手動実行時に、上流の `main` で最後に `models/` を変更したコミットを確認します。
[Dependabot](.github/dependabot.yml) は毎日 `smithy-emela` のタグを確認し、新しいバージョンがあればワークフローの更新を提案します。
ワークフローの変更が `main` に入ったときも更新を確認します。

[モデルのコミット](scripts/aws-models.rev) または [生成器のバージョン](scripts/smithy-emela.rev) が前回の生成時と異なる場合は SDK を再生成し、`./scripts/check.sh` が成功したら専用ブランチ `automation/aws-models` の PR を作成または更新します。
このブランチは自動更新時に上書きされます。
既存サービスのモデルが見つからなければ、サービス名をログに出して更新を停止します。
既に削除されている `lookoutequipment` と `proton` には引き続き旧モデルを使います。

実行にはリポジトリの Settings → Actions → General で「Allow GitHub Actions to create and approve pull requests」を有効にします。
ワークフローは承認やマージを行いません。

## 再生成

生成済みの SDK を使うだけなら再生成は不要です。
再生成には JDK 25、sbt 2.1.4、Bash、tar、認証済みの GitHub CLI、Emela 0.29.2 を使用します。
`SMITHY_EMELA` に `sdk/generate` タスクを備えた [smithy-emela](https://github.com/kanaru0928/smithy-emela/tree/v0.1.0) のチェックアウト先を指定します。
`SMITHY_EMELA` を省略すると、リポジトリ内の `.context/tmp/smithy-emela` を使用します。

```sh
SMITHY_EMELA=/path/to/smithy-emela ./scripts/generate.sh
./scripts/check.sh
```

[生成スクリプト](scripts/generate.sh) は固定版の AWS モデルと Smithy 1.75.1 のトレイトを取得します。
[モデル取得スクリプト](scripts/aws-models.sh) は [aws/api-models-aws](https://github.com/aws/api-models-aws/tree/2db75858fb106a3570a7f936172e785c7b2f12c1/models) のサービスに、[削除前の同リポジトリ](https://github.com/aws/api-models-aws/tree/b62fee37db08daa9e8155b8217b59c755bf40ea0/models) から `lookoutequipment` と `proton` を加えます。
取得済みの同一入力を使う場合は `AWS_MODELS` にサービスごとの `<サービス名>.json` を直接配置したディレクトリ、`SMITHY_TRAITS` に [指定のトレイト](https://github.com/kanaru0928/smithy-emela/blob/v0.1.0/scripts/verify-aws.sh) を集めたディレクトリを指定します。

`sbt sdk/generate` がサービスごとに Smithy Build の設定を組み立て、`emela` プラグインで各 Pome を直接生成します。
一時ディレクトリで生成と `emela fmt` が成功した後、各サービスの `Pome.toml`、`src/lib.emel`、`src/types.emel` と [サービス一覧](scripts/services.txt) だけを更新します。
テストやサンプル、`Pome.lock` は再生成時に上書きしません。
生成器が複数の対応プロトコルから ID の昇順で選択するため、CloudWatch は旧サンプルの RPC v2 CBOR から AWS JSON 1.0 に変わりました。

## 制約

- [生成器の集計](https://github.com/kanaru0928/smithy-emela/blob/v0.1.0/docs/aws-generation.md) によると、初回生成時は SigV4 が 20,896 操作、HTTP Bearer が 40 操作、匿名が 49 操作です。
  全操作について実サービスとの互換性を検証したものではありません。
- EventStream を使う操作は `ClientError` の `Input` を返し、送信しません。
  通常のストリーミング blob は全体を `Bytes` としてメモリに保持します。
- AppConfig Cloud Extension のローカル HTTP 接続、CloudFront KeyValueStore の ARN と SigV4a が必須の経路、カスタム URL や追加ヘッダーを必要とする一部の接続先は未対応です。
  接続先を解決できない場合は送信前に失敗します。
- ページ分割された API は呼び出しごとに 1 ページを返します。
