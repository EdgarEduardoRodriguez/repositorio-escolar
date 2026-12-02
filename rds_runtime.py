"""RDS connection: secret resolved for every new connection, never logged."""
import json
import os
import logging
from datetime import datetime, timezone
from uuid import uuid4

def connect_rds(*, secret_client=None, connector=None):
    # Only identifiers and the CA path are environment configuration.
    secret_id = os.environ['RDS_SECRET_ARN']
    host = os.environ['RDS_HOST']
    ca_path = os.environ['RDS_CA_BUNDLE']
    if secret_client is None:
        import boto3
        secret_client = boto3.client('secretsmanager', region_name=os.environ['AWS_REGION'])
    client = secret_client
    result = client.get_secret_value(SecretId=secret_id, VersionStage='AWSCURRENT')
    credential = json.loads(result['SecretString'])
    if connector is None:
        import psycopg
        connector = psycopg.connect
    # verify-full checks the issuing CA AND the RDS endpoint name.
    connection = connector(
        host=host, port=int(os.getenv('RDS_PORT', '5432')),
        dbname=os.environ['RDS_DATABASE'],
        user=credential['username'], password=credential['password'],
        sslmode='verify-full', sslrootcert=ca_path, connect_timeout=8,
        options='-c default_transaction_read_only=on -c statement_timeout=5000',
    )
    # Metadata only; never return credentials or the connection string.
    return connection, result['VersionId']


def verify_rds():
    connection, version_id = connect_rds()
    with connection:
        with connection.cursor() as cursor:
            cursor.execute('SELECT current_database(), ssl, version, cipher '
                           'FROM pg_stat_ssl WHERE pid = pg_backend_pid()')
            database, encrypted, tls_version, cipher = cursor.fetchone()
            if not encrypted:
                raise RuntimeError('RDS TLS verification failed')
            cursor.execute("SELECT table_name FROM information_schema.tables "
                           "WHERE table_schema='public' AND table_type='BASE TABLE' ORDER BY table_name")
            tables = [row[0] for row in cursor.fetchall()]
    connection.close()
    return dict(status='ok', database=database, tls=encrypted,
                protocol=tls_version, cipher=cipher, secret_version=version_id,
                tables=tables)


def configure_rds(app):
    """Add a metadata-only diagnostic to the project backend."""
    from flask import jsonify
    app.logger.setLevel(logging.INFO)

    @app.get('/api/rds/estado')
    def rds_status():
        request_id = str(uuid4())
        timestamp = datetime.now(timezone.utc).isoformat()
        try:
            result = verify_rds()
        except Exception as error:
            # Exception messages can contain credentials or a connection string.
            app.logger.warning(json.dumps(dict(event='rds_check_failed',
                               request_id=request_id, time=timestamp,
                               error_type=type(error).__name__)))
            return jsonify(status='unavailable', request_id=request_id), 503
        result.update(request_id=request_id, time=timestamp)
        app.logger.info(json.dumps(dict(event='rds_check_ok', **result)))
        return jsonify(result)
