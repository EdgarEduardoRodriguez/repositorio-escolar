"""Verify rotation handling and fail-closed TLS without live credentials."""
import json
import os
import unittest
from unittest.mock import Mock, patch

from rds_runtime import connect_rds


class RuntimeTests(unittest.TestCase):
    def test_rotation_reads_current_for_each_new_connection(self):
        client, connector = Mock(), Mock()
        client.get_secret_value.side_effect = [
            dict(SecretString=json.dumps(dict(username='test_only', password='synthetic_before')), VersionId='version-before'),
            dict(SecretString=json.dumps(dict(username='test_only', password='synthetic_after')), VersionId='version-after'),
        ]
        env = dict(RDS_SECRET_ARN='arn:test:secret', RDS_HOST='db.test',
                   RDS_CA_BUNDLE='/ca/test.pem', AWS_REGION='us-east-1', RDS_DATABASE='test')
        with patch.dict(os.environ, env):
            _, first = connect_rds(secret_client=client, connector=connector)
            _, second = connect_rds(secret_client=client, connector=connector)
        self.assertNotEqual(first, second)
        self.assertEqual(client.get_secret_value.call_count, 2)
        for call in client.get_secret_value.call_args_list:
            self.assertEqual(call.kwargs['VersionStage'], 'AWSCURRENT')
        self.assertNotEqual(connector.call_args_list[0].kwargs['password'], connector.call_args_list[1].kwargs['password'])
        self.assertEqual(connector.call_args.kwargs['sslmode'], 'verify-full')
        self.assertEqual(connector.call_args.kwargs['sslrootcert'], '/ca/test.pem')

    def test_denied_secret_never_opens_database(self):
        client, connector = Mock(), Mock()
        client.get_secret_value.side_effect = PermissionError('Denied')
        env = dict(RDS_SECRET_ARN='arn:test:secret', RDS_HOST='db.test',
                   RDS_CA_BUNDLE='/ca/test.pem', AWS_REGION='us-east-1', RDS_DATABASE='test')
        with patch.dict(os.environ, env), self.assertRaises(PermissionError):
            connect_rds(secret_client=client, connector=connector)
        connector.assert_not_called()


if __name__ == '__main__':
    unittest.main()
