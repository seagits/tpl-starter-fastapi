# FastAPI starter for Seagit

A small guestbook built with [FastAPI](https://fastapi.tiangolo.com/). Use it as the first version of your own Python app.

It runs with no database. Add Postgres to keep the messages, and Valkey (Redis-compatible) to cache them. The page shows which ones are in use.

## Run it on your computer

You need Docker. This starts the app with Postgres and Valkey:

```sh
docker compose up --build
```

Open <http://localhost:8000>. If port 8000 is taken, use `HOST_PORT=8080 docker compose up --build`.

To stop it, run `docker compose down`. Add `-v` to delete the saved messages too.

## Deploy it on Seagit

You need a [Seagit](https://seagit.com) account with a running cluster, an environment with a domain, and GitHub connected. If you don't have those yet, follow [Getting started](https://seagit.com/docs/guides/getting-started).

1. On GitHub, choose **Use this template** to make your own copy.
2. In Seagit, open **Applications** and add a new application.
   - **Type:** Source Code
   - **Repository:** your copy. If it isn't listed, press **Refetch**.
   - Keep the defaults for the branch (`main`), Docker filename (`Dockerfile`) and Docker file path (`.`).
3. On the network step, choose to expose the application. The defaults already match this app:

   | Field | Value |
   | --- | --- |
   | Application Port | `3000` |
   | External Port | `443` |
   | Health Check Path | `/healthz` |

4. Create an instance of the application in your environment. Tick **Create New Blank Repository for this instance in AWS ECR?** so there is a place to store the image.
5. Push a commit to `main`. This starts the first build, and Seagit deploys the app when the build finishes.

Every later push gets its own preview address. Your main deployment changes only when you promote a preview to main.

## Add Postgres

Without a database, messages are kept in memory and disappear on restart.

The Database template needs a paid Seagit plan and a cluster with the EBS CSI add-on.

1. In Seagit, open **Applications**, then **Browse templates**. Find **Database** and choose **Deploy**.
2. Pick the **same cluster** your app runs in and keep these settings:

   | Field | Value |
   | --- | --- |
   | Engine | PostgreSQL 17 |
   | Database name | `app` |
   | App user | `app` |
   | Storage (GiB) | `20`, or as little as `5` for a test |
   | Reachable from | This cluster only |

3. When it is running, open its **Stack** tab. Next to **URL**, press **Reveal** and copy the value. It starts with `postgresql://`.
4. Open your app's instance, go to **Secrets**, and add `DATABASE_URL` with that value.
5. In **Deployments**, choose **Redeploy** and tick **Apply current instance settings**, so the app receives the new secret.

The page now shows **Storage: Postgres**. The app creates its own table the first time it is used.

You can use any other Postgres database instead: set `DATABASE_URL` to its connection URL.

## Add Valkey

Valkey is an open-source, Redis-compatible store. This app uses it to cache the message list for 30 seconds.

The Redis template has the same requirements as the Database template.

1. Open **Applications**, then **Browse templates**. Find **Redis** and choose **Deploy**.
2. Pick the **same cluster** your app runs in and use these settings:

   | Field | Value |
   | --- | --- |
   | Engine | Valkey 8.1 |
   | Size | Small |
   | When memory is full | Evict least recently used keys (`allkeys-lru`) |
   | Reachable from | This cluster only |

3. When it shows **Ready**, open its **Stack** tab. Next to **URL**, press **Reveal** and copy the value. It starts with `redis://`.
4. Open your app's instance, go to **Secrets**, and add `REDIS_URL` with that value.
5. In **Deployments**, choose **Redeploy** and tick **Apply current instance settings**.

The page now shows **Cache: Redis**. If the cache goes down, the app reads from its normal storage instead.

## Settings

All are optional environment variables.

| Name | What it does | Default |
| --- | --- | --- |
| `DATABASE_URL` | Postgres connection URL. Add it as a secret. | memory storage |
| `REDIS_URL` | Valkey or Redis connection URL. Add it as a secret. | no cache |
| `APP_NAME` | Title on the page | `Guestbook` |
| `PORT` | Port the app listens on | `3000` |

## Make it yours

| File | What is in it |
| --- | --- |
| `app.py` | Pages, API and caching |
| `store.py` | Saving and reading messages, and the table definition |
| `templates/index.html` | The page and its styles |
| `requirements.txt` | Python packages |

Run the tests:

```sh
pip install -r requirements-dev.txt
python -m pytest
```

## Before you use it for real

- **Anyone with the address can post.** There is no sign-in and no spam protection.
- **Use one replica until you add Postgres.** In memory, each replica has its own messages.
- **The health check doesn't test the database.** If Postgres is down, the app keeps running and the page shows an error.

## License

[MIT](LICENSE)
