# 15 — 環境変数・秘密情報管理

## .env.example

```env
APP_ENV=development

POSTGRES_DB=japan_travel
POSTGRES_USER=travel
POSTGRES_PASSWORD=CHANGE_ME
DATABASE_URL=postgresql://travel:CHANGE_ME@postgres:5432/japan_travel

AI_API_KEY=
MAPS_API_KEY=

SECRET_KEY=CHANGE_ME

FRONTEND_URL=http://localhost:3000
BACKEND_URL=http://localhost:8000
```

## 本番環境

- `.env`をGit管理しない
- 強いランダムパスワード
- DB外部公開禁止
- HTTPS
- Reverse Proxy
- ログ監視
- DBバックアップ
- APIキーのローテーション

## Docker Network

```text
public
  frontend
  backend

private
  postgres
  worker
  collector
```

PostgreSQLはprivate networkのみ。

## Backup

`docker compose up -d` で動く `backup` サービスが、毎日1回データベースを保存する。保存のたびに別のデータベースへ実際に復元し、成功したものだけを残す。

| 内容 | 値 |
|---|---|
| 保存先 | `./backups`（`BACKUP_DIR` で変更） |
| 間隔 | 24時間（`BACKUP_INTERVAL_HOURS`）。止まっていた場合は起動後すぐに実行 |
| 残す数 | 直近2日はすべて、以降は毎日1つを7日分と毎週1つを5週分（`BACKUP_KEEP_DAYS` / `BACKUP_KEEP_WEEKS`） |
| 結果 | `/admin` の「バックアップ」。2日以上成功がないと警告。`docker compose ps` でも `unhealthy` になる |

```bash
./scripts/backup.sh                # いますぐ保存
./scripts/backup.sh list           # 一覧
./scripts/backup.sh verify FILE    # 復元できるか確かめる
./scripts/backup.sh restore FILE   # 復元（確認あり）
```

- 復元は別のデータベースに行い、成功してから入れ替える。失敗しても今のデータは変わらない。
- 復元前のデータは `<DB名>_before_restore_<日時>` として残る。不要と確認できたら削除する:
  `docker compose exec postgres sh -c 'dropdb -U "$POSTGRES_USER" データベース名'`
- **同じディスクの保存だけでは、ディスクの故障に備えられない。**`BACKUP_DIR` を別のディスクにするか、`backups` フォルダを別の機器へ定期的にコピーする。
- バックアップには利用者のメールアドレスとパスワードのハッシュが入る。公開の場所に置かない。
- **`.env` は含まれない。**鍵やパスワードは別に保管する。
- 復元の動作は CI（`tests/backup_restore.sh`）で毎回確認している。
