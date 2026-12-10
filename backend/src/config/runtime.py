import os

DSN = os.environ.get('DATABASE_URL', 'postgresql+psycopg://desk:desk-local@db/desk')
REDIS = os.environ.get('REDIS_URL', 'redis://redis:6379/0')
JWT_SECRET = os.environ['JWT_SECRET']
PROJECT = os.environ.get('PROJECT', 'local')
SEED_DEMO = os.environ.get('SEED_DEMO', 'true').lower() == 'true'
