<!--
Sync Impact Report
===================
Version change: N/A (template) → 1.0.0
Modified principles: N/A (initial creation)
Added sections:
  - Core Principles (5 principles from docs/basic_rule.md)
  - Quality Assurance Process
  - Development Workflow
  - Governance
Removed sections: None
Templates requiring updates:
  - .specify/templates/plan-template.md — ✅ compatible (Constitution Check section aligns)
  - .specify/templates/spec-template.md — ✅ compatible (requirements/testing sections align)
  - .specify/templates/tasks-template.md — ✅ compatible (test-first workflow aligns)
  - .specify/templates/commands/*.md — N/A (no command files exist)
Follow-up TODOs: None
-->

# cost-quota Constitution

## Core Principles

### I. テスト完全パスによる完了定義（NON-NEGOTIABLE）

実装はすべてのテストにパスした時点で完了とする。テストが1つでも
失敗している状態では、実装完了とみなしてはならない。

- すべてのユニットテスト、統合テスト、E2Eテストにパスすること
  が完了の必須条件である
- テスト未実施の状態で実装完了を宣言してはならない
- 部分的なテストパスは完了とみなさない

### II. E2Eテスト必須検証

implementコマンドを実行した後は、必ずE2Eテストまで実施し、
パスすることを確認しなければならない。

- implement実行後のE2Eテスト実施は省略不可である
- E2Eテストのスキップや後回しは許可しない
- テスト結果を確認し、全項目パスを検証すること

### III. 修正ループの徹底

テストにパスしない場合は実装を修正し、完全にパスするまで
修正ループを繰り返さなければならない。

- テスト失敗時は原因を特定し、実装を修正すること
- 修正後は再度すべてのテストを実行すること
- 全テストがパスするまでこのサイクルを繰り返すこと
- 途中で修正ループを打ち切ってはならない

### IV. 不明点の事前確認

不明点がある場合には、実装を進める前に必ず確認を行わなければ
ならない。

- 仕様に曖昧な点がある場合は、推測で進めず確認すること
- 技術的な判断に迷う場合も、事前に確認を取ること
- 確認なしに独自判断で進めることは許可しない

### V. 日本語ドキュメント

作成するドキュメントはすべて必ず日本語で作成しなければならない。

- 仕様書、設計書、テスト計画書等のすべてのドキュメントが対象
- コード内コメントは対象外とする（コードは英語で記述可）
- READMEやガイド等のユーザー向けドキュメントも日本語で作成する

## 品質保証プロセス

本プロジェクトでは以下の品質保証プロセスを遵守する。

- **テストゲート**: すべての実装変更は、ユニットテスト・統合テスト・
  E2Eテストの全レベルでパスしなければマージできない
- **修正サイクル**: テスト失敗 → 原因特定 → 修正 → 再テスト の
  サイクルを全パスまで繰り返す
- **確認プロセス**: 不明点は実装前に解消する。推測による実装は
  行わない

## 開発ワークフロー

本プロジェクトの開発は以下のワークフローに従う。

1. 仕様を確認し、不明点があれば事前に解消する
2. 実装を行う
3. implementコマンド実行後、E2Eテストを含むすべてのテストを実施する
4. テストが失敗した場合、修正ループを実施し全パスを確認する
5. すべてのテストにパスした時点で実装完了とする
6. ドキュメントは日本語で作成する

## Governance

本Constitutionはプロジェクトのすべての開発プラクティスに優先する。

- **改訂手続き**: Constitutionの変更には、変更内容の文書化、
  レビュー、および承認が必要である
- **バージョニング**: セマンティックバージョニングに従う
  - MAJOR: 原則の削除や根本的な再定義
  - MINOR: 新しい原則やセクションの追加
  - PATCH: 文言の明確化や誤字修正
- **遵守確認**: すべてのPR・レビューにおいてConstitutionへの
  準拠を検証すること

**Version**: 1.0.0 | **Ratified**: 2026-04-03 | **Last Amended**: 2026-04-03
