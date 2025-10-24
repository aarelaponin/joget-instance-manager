#!/usr/bin/env python3
"""
Joget Database Manager
Manages Joget databases across multiple MySQL instances
"""

import yaml
import subprocess
import sys
import os
import argparse
from datetime import datetime
from pathlib import Path
import json
from dotenv import load_dotenv


class Colors:
    """ANSI color codes for terminal output"""
    GREEN = '\033[0;32m'
    BLUE = '\033[0;34m'
    YELLOW = '\033[1;33m'
    RED = '\033[0;31m'
    CYAN = '\033[0;36m'
    MAGENTA = '\033[0;35m'
    NC = '\033[0m'  # No Color
    BOLD = '\033[1m'


class JogetDatabaseManager:
    def __init__(self, config_file=None):
        # Load environment variables from .env file
        load_dotenv()

        # Default config file location - check config/ subdirectory first
        if config_file is None:
            if os.path.exists('config/joget_databases_config.yaml'):
                config_file = 'config/joget_databases_config.yaml'
            elif os.path.exists('joget_databases_config.yaml'):
                config_file = 'joget_databases_config.yaml'
            else:
                config_file = 'config/joget_databases_config.yaml'  # Default expectation

        self.config_file = config_file
        self.config = self.load_config()
        self.log_entries = []

    def load_config(self):
        """Load configuration from YAML file"""
        try:
            with open(self.config_file, 'r') as f:
                config = yaml.safe_load(f)

            # Replace environment variable placeholders
            config = self._resolve_env_vars(config)

            return config
        except FileNotFoundError:
            print(f"{Colors.RED}Error: Configuration file '{self.config_file}' not found!{Colors.NC}")
            print(f"Please create the configuration file first.")
            sys.exit(1)
        except yaml.YAMLError as e:
            print(f"{Colors.RED}Error parsing YAML configuration: {e}{Colors.NC}")
            sys.exit(1)

    def _resolve_env_vars(self, config):
        """Recursively resolve environment variables in config"""
        import re

        def resolve_value(value):
            if isinstance(value, str):
                # Match ${ENV_VAR} or $ENV_VAR patterns
                pattern = r'\$\{([^}]+)\}|\$([A-Z_][A-Z0-9_]*)'

                def replace_env(match):
                    env_var = match.group(1) or match.group(2)
                    env_value = os.environ.get(env_var)

                    if env_value is None:
                        self.log(f"Warning: Environment variable '{env_var}' not set", 'WARNING')
                        return match.group(0)  # Return original if not found

                    return env_value

                return re.sub(pattern, replace_env, value)
            elif isinstance(value, dict):
                return {k: resolve_value(v) for k, v in value.items()}
            elif isinstance(value, list):
                return [resolve_value(item) for item in value]
            else:
                return value

        return resolve_value(config)

    def log(self, message, level='INFO'):
        """Log message with timestamp"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_entry = f"[{timestamp}] [{level}] {message}"
        self.log_entries.append(log_entry)

        color_map = {
            'INFO': Colors.CYAN,
            'SUCCESS': Colors.GREEN,
            'WARNING': Colors.YELLOW,
            'ERROR': Colors.RED,
            'DEBUG': Colors.MAGENTA
        }

        color = color_map.get(level, Colors.NC)
        print(f"{color}{log_entry}{Colors.NC}")

    def save_logs(self):
        """Save logs to file"""
        log_dir = self.config.get('logging', {}).get('log_dir', '/tmp/joget_db_logs')
        os.makedirs(log_dir, exist_ok=True)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = os.path.join(log_dir, f'joget_db_manager_{timestamp}.log')

        with open(log_file, 'w') as f:
            f.write('\n'.join(self.log_entries))

        self.log(f"Logs saved to: {log_file}", 'INFO')

    def execute_mysql_command(self, instance_name, command, use_root=True):
        """Execute MySQL command on specified instance"""
        instance = self.config['mysql_instances'].get(instance_name)

        if not instance:
            self.log(f"Instance '{instance_name}' not found in configuration", 'ERROR')
            return False, None

        mysql_bin = os.path.join(instance['path'], 'bin', 'mysql')

        # Build MySQL command
        cmd_args = [
            mysql_bin,
            '-S', instance['socket'],
            '-u', 'root'
        ]

        # Add password if provided
        if use_root and instance.get('root_password'):
            cmd_args.extend(['-p' + instance['root_password']])

        cmd_args.extend(['-e', command])

        try:
            result = subprocess.run(
                cmd_args,
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode == 0:
                return True, result.stdout
            else:
                self.log(f"MySQL command failed: {result.stderr}", 'ERROR')
                return False, result.stderr
        except subprocess.TimeoutExpired:
            self.log("MySQL command timed out", 'ERROR')
            return False, None
        except Exception as e:
            self.log(f"Error executing MySQL command: {e}", 'ERROR')
            return False, None

    def database_exists(self, instance_name, db_name):
        """Check if database exists"""
        command = f"SHOW DATABASES LIKE '{db_name}';"
        success, output = self.execute_mysql_command(instance_name, command)

        return success and db_name in (output or '')

    def user_exists(self, instance_name, username):
        """Check if user exists"""
        command = f"SELECT User FROM mysql.user WHERE User='{username}';"
        success, output = self.execute_mysql_command(instance_name, command)

        return success and username in (output or '')

    def create_database(self, instance_name, db_name, charset=None, collation=None):
        """Create a new database"""
        charset = charset or self.config['database_defaults']['charset']
        collation = collation or self.config['database_defaults']['collation']

        command = f"""
        CREATE DATABASE IF NOT EXISTS `{db_name}`
        CHARACTER SET {charset}
        COLLATE {collation};
        """

        success, _ = self.execute_mysql_command(instance_name, command)

        if success:
            self.log(f"Database '{db_name}' created on {instance_name}", 'SUCCESS')
        else:
            self.log(f"Failed to create database '{db_name}' on {instance_name}", 'ERROR')

        return success

    def create_user(self, instance_name, username, password, db_name):
        """Create database user with full privileges on specified database"""

        # Create user
        command = f"""
        CREATE USER IF NOT EXISTS '{username}'@'localhost' IDENTIFIED BY '{password}';
        CREATE USER IF NOT EXISTS '{username}'@'%' IDENTIFIED BY '{password}';
        """

        success, _ = self.execute_mysql_command(instance_name, command)

        if not success:
            self.log(f"Failed to create user '{username}'", 'ERROR')
            return False

        # Grant privileges
        command = f"""
        GRANT ALL PRIVILEGES ON `{db_name}`.* TO '{username}'@'localhost';
        GRANT ALL PRIVILEGES ON `{db_name}`.* TO '{username}'@'%';
        FLUSH PRIVILEGES;
        """

        success, _ = self.execute_mysql_command(instance_name, command)

        if success:
            self.log(f"User '{username}' created with privileges on '{db_name}'", 'SUCCESS')
        else:
            self.log(f"Failed to grant privileges to user '{username}'", 'ERROR')

        return success

    def drop_database(self, instance_name, db_name):
        """Drop a database"""
        command = f"DROP DATABASE IF EXISTS `{db_name}`;"

        success, _ = self.execute_mysql_command(instance_name, command)

        if success:
            self.log(f"Database '{db_name}' dropped from {instance_name}", 'SUCCESS')
        else:
            self.log(f"Failed to drop database '{db_name}' from {instance_name}", 'ERROR')

        return success

    def drop_user(self, instance_name, username):
        """Drop a user"""
        command = f"""
        DROP USER IF EXISTS '{username}'@'localhost';
        DROP USER IF EXISTS '{username}'@'%';
        FLUSH PRIVILEGES;
        """

        success, _ = self.execute_mysql_command(instance_name, command)

        if success:
            self.log(f"User '{username}' dropped from {instance_name}", 'SUCCESS')
        else:
            self.log(f"Failed to drop user '{username}' from {instance_name}", 'ERROR')

        return success

    def backup_database(self, instance_name, db_name):
        """Backup a database"""
        instance = self.config['mysql_instances'].get(instance_name)
        backup_dir = self.config.get('backup_settings', {}).get('backup_dir', '/tmp/joget_backups')

        os.makedirs(backup_dir, exist_ok=True)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_file = os.path.join(backup_dir, f'{db_name}_{timestamp}.sql')

        mysqldump_bin = os.path.join(instance['path'], 'bin', 'mysqldump')

        cmd_args = [
            mysqldump_bin,
            '-S', instance['socket'],
            '-u', 'root'
        ]

        if instance.get('root_password'):
            cmd_args.extend(['-p' + instance['root_password']])

        cmd_args.extend([
            '--single-transaction',
            '--routines',
            '--triggers',
            '--events',
            db_name
        ])

        try:
            with open(backup_file, 'w') as f:
                result = subprocess.run(
                    cmd_args,
                    stdout=f,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=300
                )

            if result.returncode == 0:
                # Compress if enabled
                if self.config.get('backup_settings', {}).get('compress', True):
                    subprocess.run(['gzip', backup_file], check=True)
                    backup_file += '.gz'

                self.log(f"Database '{db_name}' backed up to {backup_file}", 'SUCCESS')
                return True, backup_file
            else:
                self.log(f"Backup failed: {result.stderr}", 'ERROR')
                return False, None
        except Exception as e:
            self.log(f"Error during backup: {e}", 'ERROR')
            return False, None

    def install_database(self, db_name, db_config):
        """Install a new Joget database"""
        instance_name = db_config['instance']
        username = db_config['user']
        password = db_config['password']
        description = db_config.get('description', '')

        self.log(f"\n{'=' * 60}", 'INFO')
        self.log(f"Installing database: {db_name}", 'INFO')
        self.log(f"Description: {description}", 'INFO')
        self.log(f"Instance: {instance_name}", 'INFO')
        self.log(f"{'=' * 60}", 'INFO')

        # Check if database already exists
        if self.database_exists(instance_name, db_name):
            self.log(f"Database '{db_name}' already exists on {instance_name}", 'WARNING')
            return False

        # Create database
        if not self.create_database(instance_name, db_name):
            return False

        # Create user
        if not self.create_user(instance_name, username, password, db_name):
            return False

        self.log(f"Database '{db_name}' installed successfully!", 'SUCCESS')
        return True

    def reinstall_database(self, db_name, db_config, backup=True):
        """Reinstall an existing Joget database"""
        instance_name = db_config['instance']
        username = db_config['user']
        password = db_config['password']
        description = db_config.get('description', '')

        self.log(f"\n{'=' * 60}", 'INFO')
        self.log(f"Reinstalling database: {db_name}", 'INFO')
        self.log(f"Description: {description}", 'INFO')
        self.log(f"Instance: {instance_name}", 'INFO')
        self.log(f"{'=' * 60}", 'INFO')

        # Backup if requested
        if backup and self.database_exists(instance_name, db_name):
            self.log(f"Creating backup before reinstall...", 'INFO')
            success, backup_file = self.backup_database(instance_name, db_name)
            if success:
                self.log(f"Backup created: {backup_file}", 'SUCCESS')
            else:
                self.log(f"Backup failed, aborting reinstall", 'ERROR')
                return False

        # Drop existing database and user
        self.drop_database(instance_name, db_name)
        self.drop_user(instance_name, username)

        # Create database
        if not self.create_database(instance_name, db_name):
            return False

        # Create user
        if not self.create_user(instance_name, username, password, db_name):
            return False

        self.log(f"Database '{db_name}' reinstalled successfully!", 'SUCCESS')
        return True

    def list_databases(self, show_all=False):
        """List all Joget databases from configuration"""
        print(f"\n{Colors.BOLD}{'=' * 80}{Colors.NC}")
        print(f"{Colors.BOLD}Joget Databases Configuration{Colors.NC}")
        print(f"{Colors.BOLD}{'=' * 80}{Colors.NC}\n")

        for db_name, db_config in self.config['joget_databases'].items():
            enabled = db_config.get('enabled', False)

            if not show_all and not enabled:
                continue

            instance_name = db_config['instance']
            instance = self.config['mysql_instances'].get(instance_name, {})

            status_color = Colors.GREEN if enabled else Colors.YELLOW
            status_text = "ENABLED" if enabled else "DISABLED"

            exists = self.database_exists(instance_name, db_name) if enabled else False
            exists_text = f"{Colors.GREEN}EXISTS{Colors.NC}" if exists else f"{Colors.RED}NOT FOUND{Colors.NC}"

            print(f"{Colors.CYAN}Database:{Colors.NC} {Colors.BOLD}{db_name}{Colors.NC}")
            print(f"  Status:      {status_color}{status_text}{Colors.NC}")
            if enabled:
                print(f"  Exists:      {exists_text}")
            print(f"  Instance:    {instance_name} (Port: {instance.get('port', 'N/A')})")
            print(f"  User:        {db_config['user']}")
            print(f"  Description: {db_config.get('description', 'N/A')}")
            print()

    def show_connection_info(self, db_name):
        """Show connection information for a database"""
        db_config = self.config['joget_databases'].get(db_name)

        if not db_config:
            self.log(f"Database '{db_name}' not found in configuration", 'ERROR')
            return

        instance_name = db_config['instance']
        instance = self.config['mysql_instances'].get(instance_name)

        print(f"\n{Colors.BOLD}{'=' * 60}{Colors.NC}")
        print(f"{Colors.BOLD}Connection Information: {db_name}{Colors.NC}")
        print(f"{Colors.BOLD}{'=' * 60}{Colors.NC}\n")

        print(f"{Colors.CYAN}Joget Configuration:{Colors.NC}")
        print(f"  Database Name: {db_name}")
        print(f"  Database Host: {instance.get('host', 'localhost')}")
        print(f"  Database Port: {instance.get('port', '3306')}")
        print(f"  Database User: {db_config['user']}")
        print(f"  Database Password: {db_config['password']}")
        print()

        print(f"{Colors.CYAN}JDBC Connection String:{Colors.NC}")
        jdbc_url = f"jdbc:mysql://{instance.get('host', 'localhost')}:{instance.get('port', '3306')}/{db_name}?characterEncoding=UTF-8"
        print(f"  {jdbc_url}")
        print()

        print(f"{Colors.CYAN}MySQL Command Line:{Colors.NC}")
        print(
            f"  {instance['path']}/bin/mysql -S {instance['socket']} -u {db_config['user']} -p{db_config['password']} {db_name}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description='Joget Database Manager - Manage Joget databases across multiple MySQL instances',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List all enabled databases
  ./joget_db_manager.py --list

  # List all databases (including disabled)
  ./joget_db_manager.py --list --all

  # Install all enabled databases
  ./joget_db_manager.py --install-all

  # Install specific database
  ./joget_db_manager.py --install joget_dev

  # Reinstall specific database (with backup)
  ./joget_db_manager.py --reinstall joget_dev

  # Reinstall without backup
  ./joget_db_manager.py --reinstall joget_dev --no-backup

  # Show connection information
  ./joget_db_manager.py --connection joget_dev

  # Backup specific database
  ./joget_db_manager.py --backup joget_dev
        """
    )

    parser.add_argument('--config', default='config/joget_databases_config.yaml',
                        help='Path to configuration file (default: config/joget_databases_config.yaml)')
    parser.add_argument('--list', action='store_true',
                        help='List all Joget databases')
    parser.add_argument('--all', action='store_true',
                        help='Show all databases including disabled ones')
    parser.add_argument('--install', metavar='DB_NAME',
                        help='Install a specific database')
    parser.add_argument('--install-all', action='store_true',
                        help='Install all enabled databases')
    parser.add_argument('--reinstall', metavar='DB_NAME',
                        help='Reinstall a specific database')
    parser.add_argument('--reinstall-all', action='store_true',
                        help='Reinstall all enabled databases')
    parser.add_argument('--no-backup', action='store_true',
                        help='Skip backup when reinstalling')
    parser.add_argument('--backup', metavar='DB_NAME',
                        help='Backup a specific database')
    parser.add_argument('--connection', metavar='DB_NAME',
                        help='Show connection information for a database')

    args = parser.parse_args()

    manager = JogetDatabaseManager(config_file=args.config)

    try:
        if args.list:
            manager.list_databases(show_all=args.all)

        elif args.install:
            db_name = args.install
            db_config = manager.config['joget_databases'].get(db_name)

            if not db_config:
                manager.log(f"Database '{db_name}' not found in configuration", 'ERROR')
                sys.exit(1)

            if not db_config.get('enabled', False):
                manager.log(f"Database '{db_name}' is disabled in configuration", 'WARNING')
                sys.exit(1)

            manager.install_database(db_name, db_config)

        elif args.install_all:
            installed = 0
            skipped = 0

            for db_name, db_config in manager.config['joget_databases'].items():
                if db_config.get('enabled', False):
                    if manager.install_database(db_name, db_config):
                        installed += 1
                    else:
                        skipped += 1

            manager.log(f"\nInstallation complete: {installed} installed, {skipped} skipped", 'INFO')

        elif args.reinstall:
            db_name = args.reinstall
            db_config = manager.config['joget_databases'].get(db_name)

            if not db_config:
                manager.log(f"Database '{db_name}' not found in configuration", 'ERROR')
                sys.exit(1)

            backup = not args.no_backup
            manager.reinstall_database(db_name, db_config, backup=backup)

        elif args.reinstall_all:
            reinstalled = 0
            backup = not args.no_backup

            for db_name, db_config in manager.config['joget_databases'].items():
                if db_config.get('enabled', False):
                    if manager.reinstall_database(db_name, db_config, backup=backup):
                        reinstalled += 1

            manager.log(f"\nReinstallation complete: {reinstalled} databases reinstalled", 'INFO')

        elif args.backup:
            db_name = args.backup
            db_config = manager.config['joget_databases'].get(db_name)

            if not db_config:
                manager.log(f"Database '{db_name}' not found in configuration", 'ERROR')
                sys.exit(1)

            instance_name = db_config['instance']
            manager.backup_database(instance_name, db_name)

        elif args.connection:
            manager.show_connection_info(args.connection)

        else:
            parser.print_help()

        # Save logs
        manager.save_logs()

    except KeyboardInterrupt:
        manager.log("\nOperation cancelled by user", 'WARNING')
        manager.save_logs()
        sys.exit(1)
    except Exception as e:
        manager.log(f"Unexpected error: {e}", 'ERROR')
        manager.save_logs()
        sys.exit(1)


if __name__ == "__main__":
    main()