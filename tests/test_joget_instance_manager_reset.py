#!/usr/bin/env python3
"""
Unit tests for Joget Instance Manager reset functionality
"""

import unittest
from unittest.mock import Mock, MagicMock, patch, mock_open, call
import sys
import os
from pathlib import Path
import tempfile
import shutil

# Add parent directory to path to import the module
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from scripts.joget_instance_manager import JogetInstanceManager


class TestResetInstance(unittest.TestCase):
    """Test cases for reset_instance() method"""

    def setUp(self):
        """Set up test fixtures"""
        # Mock config for testing
        self.mock_config = {
            'joget_instances': {
                'joget_instance_4': {
                    'directory': '/tmp/test_joget',
                    'database': {
                        'mysql_instance': 'mysql4',
                        'name': 'jwdb4',
                        'user': 'joget',
                        'password': 'test_password'
                    },
                    'tomcat': {
                        'http_port': 8080,
                        'shutdown_port': 8005,
                        'ajp_port': 8009
                    },
                    'glowroot': {
                        'enabled': True,
                        'port': 4000
                    }
                }
            },
            'mysql_instances': {
                'mysql4': {
                    'port': 3309,
                    'socket': '/tmp/mysql4.sock',
                    'path': '/usr/local/mysql-4',
                    'root_password': 'root_pass'
                }
            },
            'database_defaults': {
                'charset': 'utf8mb4',
                'collation': 'utf8mb4_unicode_ci',
                'user_hosts': ['localhost', '%']
            },
            'joget_defaults': {
                'sql_schema_file': 'data/jwdb-empty.sql',
                'admin': {
                    'username': 'admin',
                    'password': 'admin'
                }
            },
            'backup_settings': {
                'backup_dir': '/tmp/joget_backups'
            },
            'verification': {
                'min_table_count': 100
            }
        }

    @patch('scripts.joget_instance_manager.os.path.exists')
    @patch('scripts.joget_instance_manager.os.access')
    @patch('scripts.joget_instance_manager.os.makedirs')
    def test_reset_instance_successful_with_backup(self, mock_makedirs, mock_access, mock_exists):
        """Test successful reset with backup"""
        # Setup
        mock_exists.return_value = True  # SQL file exists
        mock_access.return_value = True  # Backup dir writable

        manager = JogetInstanceManager.__new__(JogetInstanceManager)
        manager.config = self.mock_config
        manager.log_entries = []
        manager.log = Mock()

        # Mock dependencies with proper responses for verification checks
        def mock_mysql_command(mysql_instance, command):
            if 'SELECT 1' in command:
                return (True, '1')
            elif 'DROP DATABASE' in command:
                return (True, '')
            elif 'CREATE DATABASE' in command:
                return (True, '')
            elif 'GRANT ALL' in command or 'FLUSH PRIVILEGES' in command:
                return (True, '')
            elif 'COUNT(*)' in command and 'information_schema.tables' in command:
                return (True, 'COUNT(*)\n114')  # Table count check
            elif 'SELECT username' in command:
                return (True, 'username\nadmin')  # Admin user check
            else:
                return (True, '')

        manager._execute_mysql_command = Mock(side_effect=mock_mysql_command)
        manager.backup_database_for_reset = Mock(return_value='/tmp/joget_backups/jwdb4_20251117_143022.sql')
        manager.initialize_database_schema = Mock(return_value=True)

        # Execute
        success, backup_file = manager.reset_instance('joget_instance_4', backup=True, dry_run=False)

        # Verify
        self.assertTrue(success)
        self.assertEqual(backup_file, '/tmp/joget_backups/jwdb4_20251117_143022.sql')
        manager.backup_database_for_reset.assert_called_once_with('joget_instance_4')
        manager.initialize_database_schema.assert_called_once()

        # Verify MySQL commands were called (DROP, CREATE)
        calls = manager._execute_mysql_command.call_args_list
        self.assertTrue(any('DROP DATABASE' in str(call) for call in calls))
        self.assertTrue(any('CREATE DATABASE' in str(call) for call in calls))

    @patch('scripts.joget_instance_manager.os.path.exists')
    @patch('scripts.joget_instance_manager.os.access')
    @patch('scripts.joget_instance_manager.os.makedirs')
    def test_reset_instance_no_backup(self, mock_makedirs, mock_access, mock_exists):
        """Test reset without backup (--no-backup flag)"""
        # Setup
        mock_exists.return_value = True

        manager = JogetInstanceManager.__new__(JogetInstanceManager)
        manager.config = self.mock_config
        manager.log_entries = []
        manager.log = Mock()

        # Mock dependencies with proper responses for verification checks
        def mock_mysql_command(mysql_instance, command):
            if 'SELECT 1' in command:
                return (True, '1')
            elif 'DROP DATABASE' in command:
                return (True, '')
            elif 'CREATE DATABASE' in command:
                return (True, '')
            elif 'GRANT ALL' in command or 'FLUSH PRIVILEGES' in command:
                return (True, '')
            elif 'COUNT(*)' in command and 'information_schema.tables' in command:
                return (True, 'COUNT(*)\n114')  # Table count check
            elif 'SELECT username' in command:
                return (True, 'username\nadmin')  # Admin user check
            else:
                return (True, '')

        manager._execute_mysql_command = Mock(side_effect=mock_mysql_command)
        manager.backup_database_for_reset = Mock()
        manager.initialize_database_schema = Mock(return_value=True)

        # Execute
        success, backup_file = manager.reset_instance('joget_instance_4', backup=False, dry_run=False)

        # Verify
        self.assertTrue(success)
        self.assertIsNone(backup_file)
        manager.backup_database_for_reset.assert_not_called()  # Should not backup

    @patch('scripts.joget_instance_manager.os.path.exists')
    @patch('scripts.joget_instance_manager.os.access')
    @patch('scripts.joget_instance_manager.os.makedirs')
    def test_reset_instance_dry_run(self, mock_makedirs, mock_access, mock_exists):
        """Test dry run mode (preview only, no changes)"""
        # Setup
        mock_exists.return_value = True

        manager = JogetInstanceManager.__new__(JogetInstanceManager)
        manager.config = self.mock_config
        manager.log_entries = []
        manager.log = Mock()

        # Mock dependencies
        manager._execute_mysql_command = Mock(return_value=(True, '1'))
        manager.backup_database_for_reset = Mock()
        manager.initialize_database_schema = Mock()

        # Execute
        success, backup_file = manager.reset_instance('joget_instance_4', backup=True, dry_run=True)

        # Verify
        self.assertTrue(success)
        self.assertIsNone(backup_file)

        # Ensure no actual operations were performed
        manager.backup_database_for_reset.assert_not_called()
        manager.initialize_database_schema.assert_not_called()

        # Verify dry run messages were logged
        log_calls = [str(call) for call in manager.log.call_args_list]
        self.assertTrue(any('[DRY RUN]' in call for call in log_calls))

    def test_reset_instance_invalid_instance_name(self):
        """Test error handling for invalid instance name"""
        manager = JogetInstanceManager.__new__(JogetInstanceManager)
        manager.config = self.mock_config
        manager.log_entries = []
        manager.log = Mock()

        # Execute and verify exception
        with self.assertRaises(ValueError) as context:
            manager.reset_instance('invalid_instance')

        self.assertIn("Instance 'invalid_instance' not found", str(context.exception))

    @patch('scripts.joget_instance_manager.os.path.exists')
    @patch('scripts.joget_instance_manager.os.access')
    @patch('scripts.joget_instance_manager.os.makedirs')
    def test_reset_instance_backup_failure_aborts(self, mock_makedirs, mock_access, mock_exists):
        """Test that backup failure aborts reset (no DROP DATABASE)"""
        # Setup
        mock_exists.return_value = True
        mock_access.return_value = True

        manager = JogetInstanceManager.__new__(JogetInstanceManager)
        manager.config = self.mock_config
        manager.log_entries = []
        manager.log = Mock()

        # Mock backup failure
        manager._execute_mysql_command = Mock(return_value=(True, '1'))
        manager.backup_database_for_reset = Mock(return_value=None)  # Backup failed

        # Execute
        success, backup_file = manager.reset_instance('joget_instance_4', backup=True, dry_run=False)

        # Verify
        self.assertFalse(success)
        self.assertIsNone(backup_file)

        # Verify DROP DATABASE was NOT called (abort on backup failure)
        calls = manager._execute_mysql_command.call_args_list
        self.assertFalse(any('DROP DATABASE' in str(call) for call in calls))

    @patch('scripts.joget_instance_manager.os.path.exists')
    @patch('scripts.joget_instance_manager.os.access')
    @patch('scripts.joget_instance_manager.os.makedirs')
    def test_reset_instance_schema_failure_rollback(self, mock_makedirs, mock_access, mock_exists):
        """Test rollback on schema import failure"""
        # Setup
        mock_exists.return_value = True
        mock_access.return_value = True

        manager = JogetInstanceManager.__new__(JogetInstanceManager)
        manager.config = self.mock_config
        manager.log_entries = []
        manager.log = Mock()

        # Mock schema import failure
        manager._execute_mysql_command = Mock(return_value=(True, 'jwdb4'))
        manager.backup_database_for_reset = Mock(return_value='/tmp/backup.sql')
        manager.initialize_database_schema = Mock(return_value=False)  # Schema import failed
        manager._restore_from_backup = Mock(return_value=True)

        # Execute
        success, backup_file = manager.reset_instance('joget_instance_4', backup=True, dry_run=False)

        # Verify
        self.assertFalse(success)
        self.assertEqual(backup_file, '/tmp/backup.sql')

        # Verify rollback was attempted
        manager._restore_from_backup.assert_called_once()

    @patch('scripts.joget_instance_manager.os.path.exists')
    def test_reset_instance_missing_sql_file(self, mock_exists):
        """Test error handling when SQL schema file is missing"""
        # Setup
        mock_exists.return_value = False  # SQL file doesn't exist

        manager = JogetInstanceManager.__new__(JogetInstanceManager)
        manager.config = self.mock_config
        manager.log_entries = []
        manager.log = Mock()
        manager._execute_mysql_command = Mock(return_value=(True, '1'))

        # Execute and verify exception
        with self.assertRaises(FileNotFoundError) as context:
            manager.reset_instance('joget_instance_4')

        self.assertIn("SQL schema file not found", str(context.exception))

    @patch('scripts.joget_instance_manager.os.path.exists')
    @patch('scripts.joget_instance_manager.os.access')
    @patch('scripts.joget_instance_manager.os.makedirs')
    def test_reset_instance_mysql_not_accessible(self, mock_makedirs, mock_access, mock_exists):
        """Test error handling when MySQL instance is not accessible"""
        # Setup
        mock_exists.return_value = True
        mock_access.return_value = True

        manager = JogetInstanceManager.__new__(JogetInstanceManager)
        manager.config = self.mock_config
        manager.log_entries = []
        manager.log = Mock()

        # Mock MySQL connection failure
        manager._execute_mysql_command = Mock(return_value=(False, 'Connection refused'))

        # Execute and verify exception
        with self.assertRaises(RuntimeError) as context:
            manager.reset_instance('joget_instance_4')

        self.assertIn("MySQL instance not accessible", str(context.exception))


class TestBackupDatabaseForReset(unittest.TestCase):
    """Test cases for backup_database_for_reset() method"""

    def setUp(self):
        """Set up test fixtures"""
        self.mock_config = {
            'joget_instances': {
                'joget_instance_4': {
                    'database': {
                        'mysql_instance': 'mysql4',
                        'name': 'jwdb4',
                        'user': 'joget',
                        'password': 'test_password'
                    }
                }
            },
            'mysql_instances': {
                'mysql4': {
                    'port': 3309,
                    'path': '/usr/local/mysql-4',
                    'root_password': 'root_pass'
                }
            },
            'backup_settings': {
                'backup_dir': '/tmp/joget_backups'
            }
        }

    @patch('scripts.joget_instance_manager.subprocess.run')
    @patch('scripts.joget_instance_manager.os.makedirs')
    @patch('scripts.joget_instance_manager.os.path.getsize')
    @patch('builtins.open', new_callable=mock_open)
    def test_backup_successful(self, mock_file, mock_getsize, mock_makedirs, mock_subprocess):
        """Test successful database backup"""
        # Setup
        mock_getsize.return_value = 1024 * 1024  # 1 MB
        mock_subprocess.return_value = Mock(returncode=0, stderr='')

        manager = JogetInstanceManager.__new__(JogetInstanceManager)
        manager.config = self.mock_config
        manager.log_entries = []
        manager.log = Mock()

        # Execute
        backup_file = manager.backup_database_for_reset('joget_instance_4')

        # Verify
        self.assertIsNotNone(backup_file)
        self.assertTrue(backup_file.endswith('.sql'))
        self.assertIn('jwdb4', backup_file)
        mock_subprocess.assert_called_once()

    @patch('scripts.joget_instance_manager.subprocess.run')
    @patch('scripts.joget_instance_manager.os.makedirs')
    @patch('builtins.open', new_callable=mock_open)
    def test_backup_failure(self, mock_file, mock_makedirs, mock_subprocess):
        """Test backup failure handling"""
        # Setup
        mock_subprocess.return_value = Mock(returncode=1, stderr='mysqldump: error')

        manager = JogetInstanceManager.__new__(JogetInstanceManager)
        manager.config = self.mock_config
        manager.log_entries = []
        manager.log = Mock()

        # Execute
        backup_file = manager.backup_database_for_reset('joget_instance_4')

        # Verify
        self.assertIsNone(backup_file)

    def test_backup_invalid_instance(self):
        """Test backup with invalid instance name"""
        manager = JogetInstanceManager.__new__(JogetInstanceManager)
        manager.config = self.mock_config
        manager.log_entries = []
        manager.log = Mock()

        # Execute
        backup_file = manager.backup_database_for_reset('invalid_instance')

        # Verify
        self.assertIsNone(backup_file)


class TestRestoreFromBackup(unittest.TestCase):
    """Test cases for _restore_from_backup() method"""

    def setUp(self):
        """Set up test fixtures"""
        self.mock_config = {
            'joget_instances': {
                'joget_instance_4': {
                    'database': {
                        'mysql_instance': 'mysql4',
                        'name': 'jwdb4',
                        'user': 'joget',
                        'password': 'test_password'
                    }
                }
            },
            'mysql_instances': {
                'mysql4': {
                    'port': 3309,
                    'path': '/usr/local/mysql-4',
                    'root_password': 'root_pass'
                }
            },
            'database_defaults': {
                'charset': 'utf8mb4',
                'collation': 'utf8mb4_unicode_ci'
            }
        }

    @patch('scripts.joget_instance_manager.subprocess.run')
    @patch('scripts.joget_instance_manager.os.path.exists')
    @patch('builtins.open', new_callable=mock_open, read_data='-- SQL backup')
    def test_restore_successful(self, mock_file, mock_exists, mock_subprocess):
        """Test successful restore from backup"""
        # Setup
        mock_exists.return_value = True
        mock_subprocess.return_value = Mock(returncode=0, stderr='')

        manager = JogetInstanceManager.__new__(JogetInstanceManager)
        manager.config = self.mock_config
        manager.log_entries = []
        manager.log = Mock()
        manager._execute_mysql_command = Mock(return_value=(True, ''))

        mysql_instance = self.mock_config['mysql_instances']['mysql4']

        # Execute
        success = manager._restore_from_backup('joget_instance_4', '/tmp/backup.sql', mysql_instance)

        # Verify
        self.assertTrue(success)
        manager._execute_mysql_command.assert_called_once()  # CREATE DATABASE

    @patch('scripts.joget_instance_manager.os.path.exists')
    def test_restore_backup_file_not_found(self, mock_exists):
        """Test restore when backup file doesn't exist"""
        # Setup
        mock_exists.return_value = False

        manager = JogetInstanceManager.__new__(JogetInstanceManager)
        manager.config = self.mock_config
        manager.log_entries = []
        manager.log = Mock()

        mysql_instance = self.mock_config['mysql_instances']['mysql4']

        # Execute
        success = manager._restore_from_backup('joget_instance_4', '/tmp/nonexistent.sql', mysql_instance)

        # Verify
        self.assertFalse(success)


def run_tests():
    """Run all tests"""
    # Create test suite
    suite = unittest.TestSuite()

    # Add test cases
    suite.addTests(unittest.TestLoader().loadTestsFromTestCase(TestResetInstance))
    suite.addTests(unittest.TestLoader().loadTestsFromTestCase(TestBackupDatabaseForReset))
    suite.addTests(unittest.TestLoader().loadTestsFromTestCase(TestRestoreFromBackup))

    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)
