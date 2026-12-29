# AWS モデルの Smoke Tests

リポジトリのルートから実行します。
Python 3 の標準ライブラリと、[統合テストの実行環境](../../README.md) が必要です。

```sh
./scripts/integration.sh smoke
```

[固定した AWS モデル](https://github.com/aws/aws-sdk-go-v2/tree/f2a16bcdd62fa0e69a1c2a386c68e54150b63c9d/codegen/sdk-codegen/aws-models) から `smithy.test#smokeTests` がある 157 サービス、483 ケースを読み込みます。
テストケースの入力と各 SDK の `src/types.emel`、`src/lib.emel` の宣言からサービス別の Emela アプリを生成します。
各アプリは同じサービス内のケースを順に実行します。
サービス間の並列数は `JOBS` で変更でき、既定は 4 です。

実行用のアプリとビルドログは `target/smoke/services/<サービス名>/`、判定結果は `target/smoke/results.json` に出力します。
生成アプリは専用の通信処理を通して起動し、実行時に AWS Emulator 向けの初期化を確認します。
開発用の下位コマンド `scripts/smoke/run.sh` には、モデルの JSON を含む `AWS_MODELS` と、起動済みのテスト専用環境を指す `EMULATOR_DIR` が必要です。

## 判定

[Smithy の定義](https://github.com/smithy-lang/smithy/blob/1.75.1/smithy-smoke-test-traits/src/main/resources/META-INF/smithy/smithy.test.smithy) の `expect` を読み、成功を期待する 228 件と失敗を期待する 255 件を判定します。

- `passed` は成功の期待に対する HTTP 2xx と SDK の正常終了、または失敗の期待に対する HTTP 4xx とサービスエラーの組み合わせです。
  `errorId` があればエラー名も照合します。
  生成時の命名変換を考慮して大文字小文字とアンダースコアの違いを無視します。
- `failed` は期待と異なる応答、デコード失敗などです。
  公式定義は `errorId` を省略した失敗に任意のエラーを許しますが、ここではエミュレーターの HTTP 501 などを誤って合格としないよう、HTTP 5xx は常に不一致にします。
- `unsupported` は SDK で指定できない条件です。
  `vendorParams.useDualstack` の 10 件と `vendorParams.uri` の 2 件は通常の接続先設定で応答を記録し、合格数から除外します。
  リージョンの指定がない場合は `us-east-1` を使用します。
- `error` はビルドや実行、通信の障害、HTTP 応答を 1 件確認できない場合などです。

不一致にはエミュレーター側の未対応やリソースの事前準備の違いも含まれます。
実 AWS に対する互換性を保証するものではありません。

## 回帰の比較

既定では全件が合格した場合のみ終了コードが 0 になります。
既知の差を確認した後で、前回の結果を別のパスに保存すると、回帰だけを検知できます。

```sh
cp target/smoke/results.json target/smoke/baseline.json
SMOKE_BASELINE=target/smoke/baseline.json ./scripts/integration.sh smoke
```

集計とレポートには常に当回の全結果を記録します。
前回と同じ不一致または未対応だけを許容し、新たな不一致や未対応、失敗内容の変化、ケースの欠落、ビルドや通信の障害は非ゼロで終了します。

判定ロジックと比較処理だけを確認する場合は `python3 -B scripts/smoke/test_smoke.py` を実行します。
エミュレーターは不要です。
