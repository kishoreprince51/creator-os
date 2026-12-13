# Environment setup

Copy `backend/.env.example` to `backend/.env` and adjust values.

Key variables:
- DATABASE_URL: database connection string.
- REDIS_URL: Redis connection.
- SECRET_KEY: JWT signing secret. Change in production.
- CORS_ORIGINS: comma-separated allowed origins.
- ACCESS_TOKEN_EXPIRE_MINUTES: token lifetime.
