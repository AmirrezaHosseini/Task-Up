-- The official PostgreSQL image runs this once on a fresh data volume.
\getenv app_password TASKUP_DB_PASSWORD
CREATE ROLE taskup LOGIN PASSWORD :'app_password';
ALTER DATABASE taskup OWNER TO taskup;
