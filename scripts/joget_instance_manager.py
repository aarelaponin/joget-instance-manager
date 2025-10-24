#!/usr/bin/env python3
"""
Joget Instance Manager
Manages complete Joget instances including Tomcat ports, Glowroot config, and databases
"""

import yaml
import subprocess
import sys
import os
import argparse
import json
import xml.etree.ElementTree as ET
import glob
import shutil
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv


class Colors:
    """ANSI color codes"""
    GREEN = '\033[0;32m'
    BLUE = '\033[0;34m'
    YELLOW = '\033[1;33m'
    RED = '\033[0;31m'
    CYAN = '\033[0;36m'
    MAGENTA = '\033[0;35m'
    NC = '\033[0m'
    BOLD = '\033[1m'


class JogetInstanceManager:
    def __init__(self, config_file='config/joget_instances_config.yaml'):
        # Load environment variables from .env
        load_dotenv()

        self.config_file = config_file
        self.config = self.load_config()
        self.log_entries = []

    def load_config(self):
        """Load configuration from YAML file"""
        try:
            with open(self.config_file, 'r') as f:
                config = yaml.safe_load(f)

            # Resolve environment variables
            config = self._resolve_env_vars(config)
            return config
        except FileNotFoundError:
            self.log(f"Error: Configuration file '{self.config_file}' not found!", 'ERROR')
            sys.exit(1)
        except yaml.YAMLError as e:
            self.log(f"Error parsing YAML configuration: {e}", 'ERROR')
            sys.exit(1)

    def _resolve_env_vars(self, config):
        """Recursively resolve environment variables in config"""
        import re

        def resolve_value(value):
            if isinstance(value, str):
                pattern = r'\$\{([^}]+)\}|\$([A-Z_][A-Z0-9_]*)'

                def replace_env(match):
                    env_var = match.group(1) or match.group(2)
                    env_value = os.environ.get(env_var)

                    if env_value is None:
                        self.log(f"Warning: Environment variable '{env_var}' not set", 'WARNING')
                        return match.group(0)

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
        log_dir = self.config.get('logging', {}).get('log_dir', '/tmp/joget_instance_logs')
        os.makedirs(log_dir, exist_ok=True)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = os.path.join(log_dir, f'joget_instance_manager_{timestamp}.log')

        with open(log_file, 'w') as f:
            f.write('\n'.join(self.log_entries))

        self.log(f"Logs saved to: {log_file}", 'INFO')

    def configure_tomcat_ports(self, instance_name, dry_run=False):
        """Configure Tomcat ports in server.xml"""
        instance = self.config['joget_instances'].get(instance_name)

        if not instance:
            self.log(f"Instance '{instance_name}' not found", 'ERROR')
            return False

        instance_dir = instance['directory']
        server_xml_pattern = instance['tomcat']['server_xml_pattern']
        server_xml_path = glob.glob(os.path.join(instance_dir, server_xml_pattern))

        if not server_xml_path:
            self.log(f"server.xml not found at {instance_dir}/{server_xml_pattern}", 'ERROR')
            return False

        server_xml_path = server_xml_path[0]
        self.log(f"Found server.xml: {server_xml_path}", 'INFO')

        if not dry_run:
            # Backup original file
            backup_path = f"{server_xml_path}.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            shutil.copy2(server_xml_path, backup_path)
            self.log(f"Backup created: {backup_path}", 'INFO')

        # Parse XML
        try:
            tree = ET.parse(server_xml_path)
            root = tree.getroot()

            # Update Server port (shutdown port)
            root.set('port', str(instance['tomcat']['shutdown_port']))
            self.log(f"Set shutdown port: {instance['tomcat']['shutdown_port']}", 'SUCCESS')

            # Update HTTP Connector port
            for connector in root.findall('.//Connector[@protocol="HTTP/1.1"]'):
                if 'executor' not in connector.attrib:  # Skip if using thread pool
                    connector.set('port', str(instance['tomcat']['http_port']))
                    self.log(f"Set HTTP port: {instance['tomcat']['http_port']}", 'SUCCESS')
                    break

            # Update AJP Connector port
            for connector in root.findall('.//Connector'):
                protocol = connector.get('protocol', '')
                if 'AJP' in protocol:
                    connector.set('port', str(instance['tomcat']['ajp_port']))
                    self.log(f"Set AJP port: {instance['tomcat']['ajp_port']}", 'SUCCESS')
                    break

            if not dry_run:
                # Write back
                tree.write(server_xml_path, encoding='utf-8', xml_declaration=True)
                self.log(f"Tomcat ports configured successfully", 'SUCCESS')
            else:
                self.log(f"[DRY RUN] Would configure Tomcat ports", 'INFO')

            return True

        except ET.ParseError as e:
            self.log(f"Error parsing XML: {e}", 'ERROR')
            return False
        except Exception as e:
            self.log(f"Error configuring Tomcat: {e}", 'ERROR')
            return False

    def configure_glowroot_port(self, instance_name, dry_run=False):
        """Configure Glowroot port in admin.json"""
        instance = self.config['joget_instances'].get(instance_name)

        if not instance:
            self.log(f"Instance '{instance_name}' not found", 'ERROR')
            return False

        if not instance['glowroot']['enabled']:
            self.log(f"Glowroot disabled for {instance_name}", 'WARNING')
            return True

        instance_dir = instance['directory']
        admin_json_pattern = instance['glowroot']['admin_json_pattern']
        admin_json_paths = glob.glob(os.path.join(instance_dir, admin_json_pattern))

        if not admin_json_paths:
            self.log(f"admin.json not found at {instance_dir}/{admin_json_pattern}", 'INFO')
            self.log(f"Creating Glowroot configuration proactively to prevent port conflicts...", 'INFO')

            # Determine the glowroot directory structure
            import socket
            hostname = socket.gethostname()

            # Get paths from config
            joget_defaults = self.config.get('joget_defaults', {})
            paths = joget_defaults.get('paths', {})
            glowroot_base_dir = paths.get('glowroot_dir', 'wflow/glowroot')

            glowroot_agent_dir = os.path.join(instance_dir, glowroot_base_dir, f'agent-{hostname}')

            if dry_run:
                self.log(f"[DRY RUN] Would create Glowroot config at {glowroot_agent_dir}", 'INFO')
                return True

            # Create directory if it doesn't exist
            try:
                os.makedirs(glowroot_agent_dir, exist_ok=True)
                self.log(f"Created Glowroot agent directory: {glowroot_agent_dir}", 'SUCCESS')
            except Exception as e:
                self.log(f"Error creating Glowroot directory: {e}", 'ERROR')
                return False

            # Create admin.json with correct port
            admin_json_path = os.path.join(glowroot_agent_dir, 'admin.json')

            # Load Glowroot defaults from config
            glowroot_defaults = self.config.get('glowroot_defaults', {})

            # Build configuration from config file
            default_config = {
                "users": glowroot_defaults.get('users', [
                    {"username": "anonymous", "roles": ["Administrator"]}
                ]),
                "roles": glowroot_defaults.get('roles', [
                    {
                        "name": "Administrator",
                        "permissions": [
                            "agent:transaction", "agent:error", "agent:jvm",
                            "agent:incident", "agent:config", "admin"
                        ]
                    }
                ]),
                "web": {
                    "port": instance['glowroot']['port'],
                    "bindAddress": glowroot_defaults.get('web', {}).get('bind_address', '0.0.0.0'),
                    "contextPath": glowroot_defaults.get('web', {}).get('context_path', '/'),
                    "sessionTimeoutMinutes": glowroot_defaults.get('web', {}).get('session_timeout_minutes', 30),
                    "sessionCookieName": glowroot_defaults.get('web', {}).get('session_cookie_name', 'GLOWROOT_SESSION_ID')
                },
                "storage": {
                    "rollupExpirationHours": glowroot_defaults.get('storage', {}).get('rollup_expiration_hours', [72, 336, 2160, 2160]),
                    "traceExpirationHours": glowroot_defaults.get('storage', {}).get('trace_expiration_hours', 336),
                    "fullQueryTextExpirationHours": glowroot_defaults.get('storage', {}).get('full_query_text_expiration_hours', 336),
                    "rollupCappedDatabaseSizesMb": glowroot_defaults.get('storage', {}).get('rollup_capped_database_sizes_mb', [500, 500, 500, 500]),
                    "traceCappedDatabaseSizeMb": glowroot_defaults.get('storage', {}).get('trace_capped_database_size_mb', 500)
                }
            }

            try:
                with open(admin_json_path, 'w') as f:
                    json.dump(default_config, f, indent=2)
                self.log(f"Created admin.json with port {instance['glowroot']['port']}", 'SUCCESS')
                self.log(f"Location: {admin_json_path}", 'INFO')
                return True
            except Exception as e:
                self.log(f"Error creating admin.json: {e}", 'ERROR')
                return False

        success_count = 0
        for admin_json_path in admin_json_paths:
            self.log(f"Found admin.json: {admin_json_path}", 'INFO')

            try:
                # Read JSON
                with open(admin_json_path, 'r') as f:
                    admin_config = json.load(f)

                if not dry_run:
                    # Backup original
                    backup_path = f"{admin_json_path}.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                    shutil.copy2(admin_json_path, backup_path)
                    self.log(f"Backup created: {backup_path}", 'INFO')

                # Update port
                if 'web' not in admin_config:
                    admin_config['web'] = {}

                admin_config['web']['port'] = instance['glowroot']['port']

                if not dry_run:
                    # Write back
                    with open(admin_json_path, 'w') as f:
                        json.dump(admin_config, f, indent=2)

                    self.log(f"Set Glowroot port: {instance['glowroot']['port']}", 'SUCCESS')
                    success_count += 1
                else:
                    self.log(f"[DRY RUN] Would set Glowroot port: {instance['glowroot']['port']}", 'INFO')

            except Exception as e:
                self.log(f"Error configuring Glowroot at {admin_json_path}: {e}", 'ERROR')
                continue

        return success_count > 0 or dry_run

    def create_database(self, instance_name, dry_run=False):
        """Create database for instance"""
        instance = self.config['joget_instances'].get(instance_name)

        if not instance:
            self.log(f"Instance '{instance_name}' not found", 'ERROR')
            return False

        db_config = instance['database']
        mysql_instance_name = db_config['mysql_instance']
        mysql_instance = self.config['mysql_instances'].get(mysql_instance_name)

        if not mysql_instance:
            self.log(f"MySQL instance '{mysql_instance_name}' not found", 'ERROR')
            return False

        db_name = db_config['name']
        db_user = db_config['user']
        db_password = db_config['password']

        if not db_password:
            self.log(f"Database password for {instance_name} not set in .env file", 'ERROR')
            return False

        self.log(f"Creating database: {db_name}", 'INFO')
        self.log(f"MySQL instance: {mysql_instance_name} (port {mysql_instance['port']})", 'INFO')

        if dry_run:
            self.log(f"[DRY RUN] Would create database {db_name} and user {db_user}", 'INFO')
            return True

        # Check if database exists
        check_cmd = f"SHOW DATABASES LIKE '{db_name}';"
        success, output = self._execute_mysql_command(mysql_instance, check_cmd)

        if success and db_name in (output or ''):
            self.log(f"Database '{db_name}' already exists", 'WARNING')
            return False

        # Create database
        charset = self.config.get('database_defaults', {}).get('charset', 'utf8mb4')
        collation = self.config.get('database_defaults', {}).get('collation', 'utf8mb4_unicode_ci')

        create_db_cmd = f"""
        CREATE DATABASE IF NOT EXISTS `{db_name}`
        CHARACTER SET {charset}
        COLLATE {collation};
        """

        success, _ = self._execute_mysql_command(mysql_instance, create_db_cmd)

        if not success:
            self.log(f"Failed to create database '{db_name}'", 'ERROR')
            return False

        self.log(f"Database '{db_name}' created", 'SUCCESS')

        # Get user hosts from config
        db_defaults = self.config.get('database_defaults', {})
        user_hosts = db_defaults.get('user_hosts', ['localhost', '%'])

        # Create user for each host from config
        create_user_statements = []
        for host in user_hosts:
            create_user_statements.append(f"CREATE USER IF NOT EXISTS '{db_user}'@'{host}' IDENTIFIED BY '{db_password}';")

        create_user_cmd = '\n        '.join(create_user_statements)

        success, _ = self._execute_mysql_command(mysql_instance, create_user_cmd)

        if not success:
            self.log(f"Failed to create user '{db_user}'", 'ERROR')
            return False

        # Grant privileges for each host from config
        grant_statements = []
        for host in user_hosts:
            grant_statements.append(f"GRANT ALL PRIVILEGES ON `{db_name}`.* TO '{db_user}'@'{host}';")
        grant_statements.append("FLUSH PRIVILEGES;")

        grant_cmd = '\n        '.join(grant_statements)

        success, _ = self._execute_mysql_command(mysql_instance, grant_cmd)

        if success:
            self.log(f"User '{db_user}' created with privileges on '{db_name}'", 'SUCCESS')
            return True
        else:
            self.log(f"Failed to grant privileges to user '{db_user}'", 'ERROR')
            return False

    def configure_joget_datasource(self, instance_name, dry_run=False):
        """Configure Joget datasource connection in app_datasource-{profile}.properties"""
        instance = self.config['joget_instances'].get(instance_name)

        if not instance:
            self.log(f"Instance '{instance_name}' not found", 'ERROR')
            return False

        instance_dir = instance['directory']

        # Get Joget defaults from config
        joget_defaults = self.config.get('joget_defaults', {})
        paths = joget_defaults.get('paths', {})
        default_profile = joget_defaults.get('datasource_profile', 'default')
        wflow_dir_name = paths.get('wflow_dir', 'wflow')
        datasource_file_name = paths.get('datasource_file', 'app_datasource.properties')

        wflow_dir = os.path.join(instance_dir, wflow_dir_name)

        # Read current profile from app_datasource.properties
        app_datasource_file = os.path.join(wflow_dir, datasource_file_name)

        if not os.path.exists(app_datasource_file):
            self.log(f"app_datasource.properties not found, creating it...", 'INFO')
            # Create the master file with default profile from config
            try:
                with open(app_datasource_file, 'w') as f:
                    f.write("#\n")
                    f.write(f"#{datetime.now().strftime('%a %b %d %H:%M:%S %Z %Y')}\n")
                    f.write(f"currentProfile={default_profile}\n")
                self.log(f"Created app_datasource.properties with profile '{default_profile}'", 'SUCCESS')
            except Exception as e:
                self.log(f"Error creating app_datasource.properties: {e}", 'ERROR')
                return False

        # Parse the properties file to get current profile
        current_profile = default_profile
        try:
            with open(app_datasource_file, 'r') as f:
                for line in f:
                    if line.strip().startswith('currentProfile='):
                        current_profile = line.split('=')[1].strip()
                        break
        except Exception as e:
            self.log(f"Error reading app_datasource.properties: {e}", 'ERROR')
            return False

        self.log(f"Current profile: {current_profile}", 'INFO')

        # Build the profile-specific properties file path
        profile_properties_file = os.path.join(wflow_dir, f'app_datasource-{current_profile}.properties')

        if not os.path.exists(profile_properties_file):
            self.log(f"Profile properties file not found, creating it...", 'INFO')
            # Get database driver from config
            db_defaults = self.config.get('database_defaults', {})
            driver = db_defaults.get('driver', 'com.mysql.jdbc.Driver')

            # Create a minimal profile properties file
            try:
                with open(profile_properties_file, 'w') as f:
                    f.write(f"workflowDriver={driver}\n")
                    f.write("workflowUrl=\n")
                    f.write("workflowUser=\n")
                    f.write("workflowPassword=\n")
                    f.write("profileName=\n")
                self.log(f"Created {profile_properties_file}", 'SUCCESS')
            except Exception as e:
                self.log(f"Error creating profile properties file: {e}", 'ERROR')
                return False

        self.log(f"Found profile properties file: {profile_properties_file}", 'INFO')

        # Get database configuration
        db_config = instance['database']
        mysql_instance_name = db_config['mysql_instance']
        mysql_instance = self.config['mysql_instances'].get(mysql_instance_name)

        if not mysql_instance:
            self.log(f"MySQL instance '{mysql_instance_name}' not found", 'ERROR')
            return False

        db_name = db_config['name']
        db_user = db_config['user']
        db_password = db_config['password']
        mysql_port = mysql_instance['port']
        mysql_host = mysql_instance.get('host', 'localhost')

        if not db_password:
            self.log(f"Database password for {instance_name} not set in .env file", 'ERROR')
            return False

        # Get database defaults from config
        db_defaults = self.config.get('database_defaults', {})
        jdbc_params = db_defaults.get('jdbc_parameters', {})

        # Build JDBC parameters string from config
        params_list = []
        for key, value in jdbc_params.items():
            # Convert boolean to string
            if isinstance(value, bool):
                value = str(value).lower()
            params_list.append(f"{key}\\={value}")
        params_str = '&'.join(params_list)

        # Build the new JDBC URL with parameters from config
        new_jdbc_url = f"jdbc\\:mysql\\://{mysql_host}\\:{mysql_port}/{db_name}?{params_str}"

        self.log(f"Configuring datasource:", 'INFO')
        self.log(f"  URL: {new_jdbc_url}", 'INFO')
        self.log(f"  User: {db_user}", 'INFO')

        if dry_run:
            self.log(f"[DRY RUN] Would update {profile_properties_file}", 'INFO')
            return True

        # Backup original file
        backup_path = f"{profile_properties_file}.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        try:
            shutil.copy2(profile_properties_file, backup_path)
            self.log(f"Backup created: {backup_path}", 'INFO')
        except Exception as e:
            self.log(f"Error creating backup: {e}", 'ERROR')
            return False

        # Read and update properties file
        try:
            new_lines = []
            with open(profile_properties_file, 'r') as f:
                for line in f:
                    if line.strip().startswith('workflowUrl='):
                        new_lines.append(f"workflowUrl={new_jdbc_url}\n")
                        self.log(f"Updated workflowUrl", 'SUCCESS')
                    elif line.strip().startswith('workflowUser='):
                        new_lines.append(f"workflowUser={db_user}\n")
                        self.log(f"Updated workflowUser", 'SUCCESS')
                    elif line.strip().startswith('workflowPassword='):
                        new_lines.append(f"workflowPassword={db_password}\n")
                        self.log(f"Updated workflowPassword", 'SUCCESS')
                    else:
                        new_lines.append(line)

            # Write back
            with open(profile_properties_file, 'w') as f:
                f.writelines(new_lines)

            self.log(f"Joget datasource configured successfully", 'SUCCESS')
            return True

        except Exception as e:
            self.log(f"Error updating datasource configuration: {e}", 'ERROR')
            return False

    def check_existing_datasource(self, instance_name):
        """Check if datasource is already configured and detect misconfigurations"""
        instance = self.config['joget_instances'].get(instance_name)

        if not instance:
            self.log(f"Instance '{instance_name}' not found", 'ERROR')
            return False

        instance_dir = instance['directory']
        wflow_dir = os.path.join(instance_dir, 'wflow')
        app_datasource_file = os.path.join(wflow_dir, 'app_datasource.properties')

        if not os.path.exists(app_datasource_file):
            self.log(f"No existing datasource configuration found", 'INFO')
            return True

        # Read current profile
        current_profile = 'default'
        try:
            with open(app_datasource_file, 'r') as f:
                for line in f:
                    if line.strip().startswith('currentProfile='):
                        current_profile = line.split('=')[1].strip()
                        break
        except Exception as e:
            self.log(f"Error reading app_datasource.properties: {e}", 'ERROR')
            return False

        profile_properties_file = os.path.join(wflow_dir, f'app_datasource-{current_profile}.properties')

        if not os.path.exists(profile_properties_file):
            self.log(f"Profile properties file not found: {profile_properties_file}", 'WARNING')
            return True

        # Parse existing datasource configuration
        existing_url = None
        existing_user = None
        try:
            with open(profile_properties_file, 'r') as f:
                for line in f:
                    if line.strip().startswith('workflowUrl='):
                        existing_url = line.split('=', 1)[1].strip()
                    elif line.strip().startswith('workflowUser='):
                        existing_user = line.split('=', 1)[1].strip()
        except Exception as e:
            self.log(f"Error reading profile properties: {e}", 'ERROR')
            return False

        if not existing_url:
            self.log(f"No existing database URL found", 'INFO')
            return True

        # Expected configuration
        db_config = instance['database']
        mysql_instance = self.config['mysql_instances'].get(db_config['mysql_instance'])
        expected_port = mysql_instance['port']
        expected_db = db_config['name']
        expected_user = db_config['user']

        self.log(f"Existing datasource configuration found:", 'INFO')
        self.log(f"  Current URL: {existing_url}", 'INFO')
        self.log(f"  Current User: {existing_user}", 'INFO')

        # Check for misconfigurations
        issues = []
        if f':{expected_port}/' not in existing_url:
            issues.append(f"Port mismatch (expected :{expected_port})")
        if f'/{expected_db}?' not in existing_url:
            issues.append(f"Database name mismatch (expected {expected_db})")
        if existing_user != expected_user:
            issues.append(f"User mismatch (expected {expected_user})")

        if issues:
            self.log(f"⚠️  Configuration issues detected:", 'WARNING')
            for issue in issues:
                self.log(f"   - {issue}", 'WARNING')
            self.log(f"  Expected URL: jdbc\\:mysql\\://localhost\\:{expected_port}/{expected_db}?...", 'INFO')
            self.log(f"  Will reconfigure datasource...", 'INFO')
            return False
        else:
            self.log(f"✓ Datasource configuration looks correct", 'SUCCESS')
            return True

    def initialize_database_schema(self, instance_name, dry_run=False):
        """Initialize database schema with admin user and default roles"""
        instance = self.config['joget_instances'].get(instance_name)

        if not instance:
            self.log(f"Instance '{instance_name}' not found", 'ERROR')
            return False

        db_config = instance['database']
        mysql_instance_name = db_config['mysql_instance']
        mysql_instance = self.config['mysql_instances'].get(mysql_instance_name)

        if not mysql_instance:
            self.log(f"MySQL instance '{mysql_instance_name}' not found", 'ERROR')
            return False

        db_name = db_config['name']
        instance_dir = instance['directory']

        self.log(f"Initializing database schema for: {db_name}", 'INFO')

        if dry_run:
            self.log(f"[DRY RUN] Would check and import SQL schema if needed", 'INFO')
            self.log(f"[DRY RUN] Would initialize schema with admin user", 'INFO')
            return True

        # Check if database has tables
        check_tables_cmd = f"SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = '{db_name}';"
        success, output = self._execute_mysql_command(mysql_instance, check_tables_cmd)

        table_count = 0
        if success and output:
            try:
                table_count = int(output.strip().split('\n')[-1])
                self.log(f"Database currently has {table_count} tables", 'INFO')
            except:
                self.log(f"Could not determine table count", 'WARNING')

        # If database is empty, import SQL schema
        if table_count == 0:
            self.log(f"Database is empty, importing Joget SQL schema...", 'INFO')

            # Get SQL schema file path from config
            joget_defaults = self.config.get('joget_defaults', {})
            sql_schema_file = joget_defaults.get('sql_schema_file', 'data/jwdb-empty.sql')

            # Look for SQL schema file in the instance directory
            sql_file = os.path.join(instance_dir, sql_schema_file)

            if not os.path.exists(sql_file):
                self.log(f"SQL schema file not found: {sql_file}", 'ERROR')
                self.log(f"Please ensure SQL schema exists at {sql_file}", 'ERROR')
                return False

            self.log(f"Found SQL schema: {sql_file}", 'INFO')

            # Import SQL file
            mysql_bin = os.path.join(mysql_instance['path'], 'bin', 'mysql')
            import_cmd = [
                mysql_bin,
                '-u', 'root',
                f'-p{mysql_instance.get("root_password", "")}',
                '-h', '127.0.0.1',
                '-P', str(mysql_instance['port']),
                db_name
            ]

            try:
                with open(sql_file, 'r') as f:
                    result = subprocess.run(
                        import_cmd,
                        stdin=f,
                        capture_output=True,
                        text=True,
                        timeout=120
                    )

                if result.returncode == 0:
                    self.log(f"✓ SQL schema imported successfully", 'SUCCESS')

                    # Verify tables were created
                    success, output = self._execute_mysql_command(mysql_instance, check_tables_cmd)
                    if success and output:
                        try:
                            table_count = int(output.strip().split('\n')[-1])
                            self.log(f"✓ Database now has {table_count} tables", 'SUCCESS')
                        except:
                            pass
                else:
                    # Filter out password warnings from error output
                    error_lines = [line for line in result.stderr.split('\n')
                                 if 'password on the command line' not in line and line.strip()]
                    if error_lines:
                        self.log(f"SQL import had warnings: {chr(10).join(error_lines[:3])}", 'WARNING')
                    else:
                        self.log(f"✓ SQL schema imported (with warnings)", 'SUCCESS')

                    # Still verify table count
                    success, output = self._execute_mysql_command(mysql_instance, check_tables_cmd)
                    if success and output:
                        try:
                            table_count = int(output.strip().split('\n')[-1])
                            if table_count > 0:
                                self.log(f"✓ Database now has {table_count} tables", 'SUCCESS')
                        except:
                            pass

            except subprocess.TimeoutExpired:
                self.log(f"SQL import timed out", 'ERROR')
                return False
            except Exception as e:
                self.log(f"Error importing SQL schema: {e}", 'ERROR')
                return False

        # Get admin and roles from config
        joget_defaults = self.config.get('joget_defaults', {})
        admin_config = joget_defaults.get('admin', {})
        roles_config = joget_defaults.get('roles', [])

        admin_username = admin_config.get('username', 'admin')

        # Now check if admin user exists (it should after SQL import)
        check_cmd = f"SELECT COUNT(*) FROM `{db_name}`.dir_user WHERE username='{admin_username}';"
        success, output = self._execute_mysql_command(mysql_instance, check_cmd)

        if success and output and '1' in output:
            self.log(f"Admin user already exists in {db_name}", 'WARNING')
            return True

        # Build roles INSERT statement from config
        roles_values = []
        for role in roles_config:
            role_id = role.get('id', '')
            role_name = role.get('name', '')
            role_desc = role.get('description', '')
            roles_values.append(f"('{role_id}', '{role_name}', '{role_desc}')")

        roles_insert = ""
        if roles_values:
            roles_insert = f"""
        -- Insert default roles from config
        INSERT INTO dir_role (id, name, description) VALUES
        {', '.join(roles_values)}
        ON DUPLICATE KEY UPDATE name=VALUES(name);
        """

        # Build admin user INSERT statement from config
        admin_id = admin_config.get('username', 'admin')
        admin_password_hash = admin_config.get('password_hash', '21232f297a57a5a743894a0e4a801fc3')
        admin_first_name = admin_config.get('first_name', 'Admin')
        admin_last_name = admin_config.get('last_name', 'Admin')
        admin_email = admin_config.get('email', None)
        admin_active = admin_config.get('active', 1)
        admin_timezone = admin_config.get('timezone', '0')
        admin_locale = admin_config.get('locale', None)

        # Handle NULL values properly
        email_val = f"'{admin_email}'" if admin_email else "NULL"
        locale_val = f"'{admin_locale}'" if admin_locale else "NULL"

        # Create admin user and roles
        init_cmd = f"""
        USE `{db_name}`;
        {roles_insert}
        -- Insert admin user from config
        INSERT INTO dir_user (id, username, password, firstName, lastName, email, active, timeZone, locale) VALUES
        ('{admin_id}', '{admin_username}', '{admin_password_hash}', '{admin_first_name}', '{admin_last_name}', {email_val}, {admin_active}, '{admin_timezone}', {locale_val})
        ON DUPLICATE KEY UPDATE password=VALUES(password);

        -- Assign ROLE_ADMIN to admin user
        INSERT INTO dir_user_role (roleId, userId) VALUES
        ('ROLE_ADMIN', '{admin_username}')
        ON DUPLICATE KEY UPDATE roleId=VALUES(roleId);
        """

        success, output = self._execute_mysql_command(mysql_instance, init_cmd)

        if success:
            admin_password = admin_config.get('password', 'admin')
            role_names = [role.get('name', '') for role in roles_config]
            self.log(f"Database schema initialized successfully", 'SUCCESS')
            self.log(f"Admin user created: username={admin_username}, password={admin_password}", 'SUCCESS')
            self.log(f"Default roles created: {', '.join(role_names)}", 'SUCCESS')
            return True
        else:
            self.log(f"Failed to initialize database schema", 'ERROR')
            return False

    def verify_setup(self, instance_name):
        """Verify that instance is properly configured and ready to use"""
        instance = self.config['joget_instances'].get(instance_name)

        if not instance:
            self.log(f"Instance '{instance_name}' not found", 'ERROR')
            return False

        self.log(f"\n{'='*60}", 'INFO')
        self.log(f"Verifying Setup for {instance_name}", 'INFO')
        self.log(f"{'='*60}", 'INFO')

        checks_passed = 0
        checks_failed = 0

        # Get verification settings from config
        verification = self.config.get('verification', {})
        min_table_count = verification.get('min_table_count', 100)
        required_tables = verification.get('required_tables', ['dir_user', 'dir_role', 'app_app'])

        # Get admin settings from config
        joget_defaults = self.config.get('joget_defaults', {})
        admin_config = joget_defaults.get('admin', {})
        admin_username = admin_config.get('username', 'admin')
        admin_password = admin_config.get('password', 'admin')

        # 1. Check database exists
        db_config = instance['database']
        mysql_instance = self.config['mysql_instances'].get(db_config['mysql_instance'])
        db_name = db_config['name']

        check_cmd = f"SHOW DATABASES LIKE '{db_name}';"
        success, output = self._execute_mysql_command(mysql_instance, check_cmd)

        if success and db_name in (output or ''):
            self.log(f"✓ Database '{db_name}' exists", 'SUCCESS')
            checks_passed += 1
        else:
            self.log(f"✗ Database '{db_name}' not found", 'ERROR')
            checks_failed += 1

        # 2. Check table count
        check_cmd = f"SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = '{db_name}';"
        success, output = self._execute_mysql_command(mysql_instance, check_cmd)

        if success and output:
            try:
                table_count = int(output.strip().split('\n')[-1])
                if table_count >= min_table_count:
                    self.log(f"✓ Database has {table_count} tables (schema initialized)", 'SUCCESS')
                    checks_passed += 1
                else:
                    self.log(f"⚠ Database has only {table_count} tables (expected >= {min_table_count})", 'WARNING')
                    checks_failed += 1
            except:
                self.log(f"⚠ Could not verify table count", 'WARNING')
                checks_failed += 1
        else:
            self.log(f"✗ Could not check database tables", 'ERROR')
            checks_failed += 1

        # 3. Check admin user exists
        check_cmd = f"SELECT username FROM `{db_name}`.dir_user WHERE username='{admin_username}';"
        success, output = self._execute_mysql_command(mysql_instance, check_cmd)

        if success and admin_username in (output or ''):
            self.log(f"✓ Admin user exists (username: {admin_username})", 'SUCCESS')
            checks_passed += 1
        else:
            self.log(f"✗ Admin user not found", 'ERROR')
            checks_failed += 1

        # 4. Check datasource configuration
        datasource_ok = self.check_existing_datasource(instance_name)
        if datasource_ok:
            checks_passed += 1
        else:
            checks_failed += 1

        # Summary
        self.log(f"\n{'='*60}", 'INFO')
        self.log(f"Verification Summary", 'INFO')
        self.log(f"{'='*60}", 'INFO')
        self.log(f"Checks Passed: {checks_passed}", 'SUCCESS' if checks_passed > checks_failed else 'INFO')
        self.log(f"Checks Failed: {checks_failed}", 'ERROR' if checks_failed > 0 else 'INFO')

        if checks_failed == 0:
            self.log(f"\n✓ Instance is ready to use!", 'SUCCESS')
            self.log(f"  URL: http://localhost:{instance['tomcat']['http_port']}/jw", 'INFO')
            self.log(f"  Login: {admin_username} / {admin_password}", 'INFO')
            self.log(f"  Database: {db_name} on port {mysql_instance['port']}", 'INFO')
            return True
        else:
            self.log(f"\n✗ Setup has issues that need attention", 'ERROR')
            return False

    def _execute_mysql_command(self, mysql_instance, command):
        """Execute MySQL command"""
        mysql_bin = os.path.join(mysql_instance['path'], 'bin', 'mysql')

        cmd_args = [
            mysql_bin,
            '-S', mysql_instance['socket'],
            '-u', 'root'
        ]

        if mysql_instance.get('root_password'):
            cmd_args.extend(['-p' + mysql_instance['root_password']])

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

    def list_instances(self):
        """List all Joget instances"""
        print(f"\n{Colors.BOLD}{'=' * 100}{Colors.NC}")
        print(f"{Colors.BOLD}Joget Instances Configuration{Colors.NC}")
        print(f"{Colors.BOLD}{'=' * 100}{Colors.NC}\n")

        for instance_name, instance in self.config['joget_instances'].items():
            enabled = instance.get('enabled', False)
            status_color = Colors.GREEN if enabled else Colors.YELLOW
            status_text = "ENABLED" if enabled else "DISABLED"

            print(f"{Colors.CYAN}Instance:{Colors.NC} {Colors.BOLD}{instance_name}{Colors.NC}")
            print(f"  Status:        {status_color}{status_text}{Colors.NC}")
            print(f"  Directory:     {instance['directory']}")
            print(f"  Version:       {instance['version']}")
            print(f"  Environment:   {instance['environment']}")
            print(f"  Description:   {instance.get('description', 'N/A')}")
            print(f"\n  {Colors.BOLD}Database:{Colors.NC}")
            print(f"    Name:        {instance['database']['name']}")
            print(f"    MySQL:       {instance['database']['mysql_instance']}")
            print(f"    Port:        {self.config['mysql_instances'][instance['database']['mysql_instance']]['port']}")
            print(f"    User:        {instance['database']['user']}")
            print(f"\n  {Colors.BOLD}Tomcat Ports:{Colors.NC}")
            print(f"    HTTP:        {instance['tomcat']['http_port']}")
            print(f"    Shutdown:    {instance['tomcat']['shutdown_port']}")
            print(f"    AJP:         {instance['tomcat']['ajp_port']}")
            print(f"\n  {Colors.BOLD}Glowroot:{Colors.NC}")
            print(f"    Enabled:     {instance['glowroot']['enabled']}")
            if instance['glowroot']['enabled']:
                print(f"    Port:        {instance['glowroot']['port']}")
            print()

    def validate_config(self):
        """Validate configuration for conflicts and issues"""
        self.log("Validating configuration...", 'INFO')

        issues = []
        http_ports = {}
        glowroot_ports = {}
        mysql_ports = {}
        shutdown_ports = {}
        ajp_ports = {}

        # Check for port conflicts
        for instance_name, instance in self.config['joget_instances'].items():
            if not instance.get('enabled', False):
                continue

            # HTTP port
            http_port = instance['tomcat']['http_port']
            if http_port in http_ports:
                issues.append(f"HTTP port {http_port} conflict: {instance_name} and {http_ports[http_port]}")
            else:
                http_ports[http_port] = instance_name

            # Shutdown port
            shutdown_port = instance['tomcat']['shutdown_port']
            if shutdown_port in shutdown_ports:
                issues.append(f"Shutdown port {shutdown_port} conflict: {instance_name} and {shutdown_ports[shutdown_port]}")
            else:
                shutdown_ports[shutdown_port] = instance_name

            # AJP port
            ajp_port = instance['tomcat']['ajp_port']
            if ajp_port in ajp_ports:
                issues.append(f"AJP port {ajp_port} conflict: {instance_name} and {ajp_ports[ajp_port]}")
            else:
                ajp_ports[ajp_port] = instance_name

            # Glowroot port
            if instance['glowroot']['enabled']:
                glow_port = instance['glowroot']['port']
                if glow_port in glowroot_ports:
                    issues.append(f"Glowroot port {glow_port} conflict: {instance_name} and {glowroot_ports[glow_port]}")
                else:
                    glowroot_ports[glow_port] = instance_name

            # Check directory exists
            if not os.path.exists(instance['directory']):
                issues.append(f"Directory not found for {instance_name}: {instance['directory']}")

        # Check MySQL instances
        for mysql_name, mysql_inst in self.config['mysql_instances'].items():
            mysql_port = mysql_inst['port']
            if mysql_port in mysql_ports:
                issues.append(f"MySQL port {mysql_port} conflict: {mysql_name} and {mysql_ports[mysql_port]}")
            else:
                mysql_ports[mysql_port] = mysql_name

        # Report results
        if issues:
            self.log(f"\n{Colors.RED}Found {len(issues)} issue(s):{Colors.NC}", 'ERROR')
            for issue in issues:
                self.log(f"  - {issue}", 'ERROR')
            return False
        else:
            self.log("Configuration validation passed!", 'SUCCESS')
            return True


def main():
    parser = argparse.ArgumentParser(
        description='Joget Instance Manager - Complete instance management',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List all instances
  ./joget_instance_manager.py --list

  # Configure Tomcat ports for instance
  ./joget_instance_manager.py --configure-tomcat joget_instance_4

  # Configure Glowroot port for instance
  ./joget_instance_manager.py --configure-glowroot joget_instance_4

  # Configure everything (Tomcat + Glowroot) for instance
  ./joget_instance_manager.py --configure-all joget_instance_4

  # Configure Joget datasource (database connection)
  ./joget_instance_manager.py --configure-datasource joget_instance_4

  # Create database for instance
  ./joget_instance_manager.py --create-database joget_instance_4

  # Initialize database schema with admin user
  ./joget_instance_manager.py --init-schema joget_instance_4

  # Verify instance setup
  ./joget_instance_manager.py --verify joget_instance_4

  # Complete setup (all steps + verification)
  ./joget_instance_manager.py --setup joget_instance_4

  # Dry run (preview changes)
  ./joget_instance_manager.py --setup joget_instance_4 --dry-run

  # Validate configuration
  ./joget_instance_manager.py --validate
        """
    )

    parser.add_argument('--config', default='config/joget_instances_config.yaml',
                        help='Path to configuration file')
    parser.add_argument('--list', action='store_true',
                        help='List all Joget instances')
    parser.add_argument('--validate', action='store_true',
                        help='Validate configuration')
    parser.add_argument('--configure-tomcat', metavar='INSTANCE',
                        help='Configure Tomcat ports for instance')
    parser.add_argument('--configure-glowroot', metavar='INSTANCE',
                        help='Configure Glowroot port for instance')
    parser.add_argument('--configure-all', metavar='INSTANCE',
                        help='Configure all ports (Tomcat + Glowroot)')
    parser.add_argument('--configure-datasource', metavar='INSTANCE',
                        help='Configure Joget datasource connection')
    parser.add_argument('--create-database', metavar='INSTANCE',
                        help='Create database for instance')
    parser.add_argument('--init-schema', metavar='INSTANCE',
                        help='Initialize database schema with admin user')
    parser.add_argument('--verify', metavar='INSTANCE',
                        help='Verify instance setup is complete and working')
    parser.add_argument('--setup', metavar='INSTANCE',
                        help='Complete setup (all steps + verification)')
    parser.add_argument('--dry-run', action='store_true',
                        help='Preview changes without applying')

    args = parser.parse_args()

    manager = JogetInstanceManager(config_file=args.config)

    try:
        if args.list:
            manager.list_instances()

        elif args.validate:
            manager.validate_config()

        elif args.configure_tomcat:
            manager.configure_tomcat_ports(args.configure_tomcat, dry_run=args.dry_run)

        elif args.configure_glowroot:
            manager.configure_glowroot_port(args.configure_glowroot, dry_run=args.dry_run)

        elif args.configure_all:
            manager.log(f"Configuring all ports for {args.configure_all}", 'INFO')
            manager.configure_tomcat_ports(args.configure_all, dry_run=args.dry_run)
            manager.configure_glowroot_port(args.configure_all, dry_run=args.dry_run)

        elif args.configure_datasource:
            manager.configure_joget_datasource(args.configure_datasource, dry_run=args.dry_run)

        elif args.create_database:
            manager.create_database(args.create_database, dry_run=args.dry_run)

        elif args.init_schema:
            manager.initialize_database_schema(args.init_schema, dry_run=args.dry_run)

        elif args.verify:
            manager.verify_setup(args.verify)

        elif args.setup:
            manager.log(f"\n{'='*80}", 'INFO')
            manager.log(f"COMPLETE SETUP FOR {args.setup.upper()}", 'INFO')
            manager.log(f"{'='*80}\n", 'INFO')

            # Pre-flight checks
            manager.log(f"Step 1: Pre-flight checks", 'INFO')
            datasource_ok = manager.check_existing_datasource(args.setup)

            # Configure ports
            manager.log(f"\nStep 2: Configure Tomcat ports", 'INFO')
            manager.configure_tomcat_ports(args.setup, dry_run=args.dry_run)

            manager.log(f"\nStep 3: Configure Glowroot port", 'INFO')
            manager.configure_glowroot_port(args.setup, dry_run=args.dry_run)

            # Database setup
            manager.log(f"\nStep 4: Create database", 'INFO')
            manager.create_database(args.setup, dry_run=args.dry_run)

            # Configure datasource (always do this, even if it looked ok before)
            manager.log(f"\nStep 5: Configure Joget datasource", 'INFO')
            manager.configure_joget_datasource(args.setup, dry_run=args.dry_run)

            # Initialize schema with admin user
            manager.log(f"\nStep 6: Initialize database schema", 'INFO')
            manager.initialize_database_schema(args.setup, dry_run=args.dry_run)

            # Verify everything
            if not args.dry_run:
                manager.log(f"\nStep 7: Verify setup", 'INFO')
                manager.verify_setup(args.setup)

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
        import traceback
        traceback.print_exc()
        manager.save_logs()
        sys.exit(1)


if __name__ == "__main__":
    main()
