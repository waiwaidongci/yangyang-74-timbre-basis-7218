import os

DSN = os.environ.get('DATABASE_URL', 'postgresql+psycopg://desk:desk-local@db/desk')
REDIS = os.environ.get('REDIS_URL', 'redis://redis:6379/0')
# 容器/Compose 通过环境变量注入生产密钥；本地与验收环境缺省时使用仅用于
# 演示与测试的固定开发密钥，避免导入期直接 KeyError。
JWT_SECRET = os.environ.get('JWT_SECRET', 'yangyang-74-timbre-basis-local-development-secret')
PROJECT = os.environ.get('PROJECT', 'local')
SEED_DEMO = os.environ.get('SEED_DEMO', 'true').lower() == 'true'
