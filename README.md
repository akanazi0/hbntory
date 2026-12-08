# HBntory
## Run with Docker

```bash
cp backoffice/.env.example backoffice/.env
# Edit backoffice/.env and set JWT_SECRET_KEY
docker compose up --build
docker compose exec backoffice python -m app.database.seed
```

Open http://127.0.0.1:8000/docs
