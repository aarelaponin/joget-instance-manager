# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository Overview

This is a collection of system administration utilities for managing multi-organization Joget workflow deployments on macOS. The primary focus is automated setup and configuration of Joget instances that represent independent organization solutions.

**Purpose**: Development environment for building Joget solutions for multiple organizations simultaneously, where each instance mirrors a separate organization's production deployment.

## Project Structure

```
joget-instance-manager/
├── scripts/                          # All utility scripts
│   ├── __init__.py                   # Makes scripts/ a Python package
│   ├── joget_instance_manager.py     # PRIMARY: Complete instance setup (50KB)
│   ├── mysql_inventory.py            # Infrastructure scanning (12KB)
│   ├── mysql_setup_generator.py      # MySQL server installation (10KB)
│   └── joget_db_manager.py           # Legacy database-only tool (21KB)
├── config/                           # Configuration files
│   └── joget_instances_config.yaml   # Main configuration (all instances)
├── .env                              # Environment variables (passwords)
├── venv/                             # Python virtual environment
├── README.md                         # Comprehensive documentation
├── QUICK_REFERENCE.md                # Command cheatsheet
└── CLAUDE.md                         # This file
```

## Development Environment

- Python: 3.13.0
- Environment: PyCharm project with virtual environment at `./venv`
- Platform: macOS (scripts are macOS-specific)
- Dependencies: PyYAML, python-dotenv

## Multi-Organization Architecture

### Development Environment
The repository manages a development environment for 6 different organizations:
- Each Joget instance = One organization's complete solution
- Each instance has its own database on a dedicated MySQL server
- Complete infrastructure isolation (separate MySQL, separate Joget)
- Mirrors production topology where each organization deploys to their own data center

### Configuration-Driven Approach
**Zero hardcodings philosophy**:
- All settings in `config/joget_instances_config.yaml`
- All passwords in `.env` (environment variables)
- No hardcoded values anywhere in Python code
- Changes require only config updates, never code changes

---

## The Four Utilities

### 1. joget_instance_manager.py (PRIMARY TOOL)

**Purpose**: Complete automated setup of Joget organization instances

**Architecture**: Configuration-driven, zero-hardcoding implementation
- Reads all settings from YAML config
- Proactive file creation (before first startup)
- Comprehensive 7-step setup workflow
- 4-check verification system

**Class: JogetInstanceManager**

**Key Methods**:

`setup_instance(instance_name, dry_run=False)`
- Master workflow orchestrating all 7 steps
- Steps: pre-flight → Tomcat → Glowroot → database → datasource → schema → verify
- Returns: Boolean success/failure

`configure_tomcat_ports(instance_name, dry_run=False)`
- XML parsing and modification of Tomcat server.xml
- Configures HTTP, shutdown, and AJP ports
- Uses glob pattern to find server.xml
- Creates timestamped backups before modification

`configure_glowroot_port(instance_name, dry_run=False)`
- **Proactive approach**: Creates admin.json BEFORE first startup
- Prevents port conflicts by configuring correct port from the start
- Uses hostname to determine agent directory name
- Reads full Glowroot config from YAML (users, roles, web, storage)

`create_database(instance_name, dry_run=False)`
- Creates MySQL database with charset/collation from config
- Creates database user for multiple hosts (from config)
- Grants privileges
- Uses user_hosts from config (typically localhost and %)

`configure_joget_datasource(instance_name, dry_run=False)`
- Creates app_datasource.properties if missing (brand new instances)
- Creates app_datasource-{profile}.properties with connection details
- Reads datasource profile name from config
- Reads JDBC driver and parameters from config
- Builds complete JDBC URL from config values

`initialize_database_schema(instance_name, dry_run=False)`
- Detects empty database (table count = 0)
- Imports SQL schema from file path specified in config
- Creates admin user with credentials from config
- Creates default roles from config
- Verifies successful import (table count >= min from config)

`verify_setup(instance_name)`
- 4 comprehensive checks:
  1. Database exists
  2. Database has >= min_table_count tables (from config)
  3. Admin user exists (username from config)
  4. Datasource configuration is correct
- Returns summary with pass/fail counts

`reset_instance(instance_name, backup=True, dry_run=False)`
- **Purpose**: Reset instance to COMPLETELY CLEAN state (database + filesystem)
- **7-step workflow**:
  1. Validate configuration + check if Tomcat running (warns if running)
  2. Optional: Backup database using mysqldump (default: enabled)
  3. Drop ALL tables explicitly + drop/recreate database (thorough cleanup)
  4. Recreate database with correct charset/collation + user privileges
  5. Re-initialize schema (import jwdb-empty.sql, create admin user, 114 tables)
  6. Clean filesystem artifacts (app_src/*, app_resources/*, caches, logs)
  7. Verify clean state (database tables + admin user + filesystem clean)
- **What gets cleaned**:
  - Database: ALL 115 tables dropped explicitly, then database recreated
  - Filesystem: app_src/* (except appcenter), app_resources/*, app_pwa/* (except appcenter),
    app_formuploads/*, ignite/*, app_logs/*, temp/*
- **What is preserved**:
  - app_datasource*.properties, glowroot/, app_src/appcenter/, app_pwa/appcenter/, lib/
- **Safety features**:
  - Backup enabled by default (can skip with --no-backup)
  - Automatic rollback if schema import fails
  - Tomcat process detection (warns if running)
  - Dry-run mode for preview
  - Production instance warnings (jdx1-3)
- **Performance**: < 1 second without backup, < 60 seconds with backup
- **Use cases**: Between development cycles, before deploying new configs, when App Center shows stale apps
- **Batch operations**: Supports comma-separated instance names (e.g., `jdx4,jdx5,jdx6`)
- Returns: `(success: bool, backup_file: str | None)`

`backup_database_for_reset(instance_name)`
- Backup database before reset using mysqldump
- Uses --single-transaction, --routines, --triggers, --events
- Saves to backup_settings.backup_dir from config (/tmp/joget_backups/)
- Filename: {db_name}_{timestamp}.sql
- Returns backup file path or None if failed

`_restore_from_backup(instance_name, backup_file, mysql_instance)`
- Internal rollback helper for failed schema imports
- Recreates database and imports backup SQL file
- Used automatically when schema initialization fails after DROP

`_drop_all_tables(mysql_instance, db_name)`
- Drop ALL tables in database explicitly (thorough cleanup)
- Disables foreign key checks, drops all tables, re-enables checks
- Returns: bool (success/failure)

`_clean_filesystem_artifacts(instance_name, dry_run=False)`
- Clean Joget filesystem artifacts (app_src, app_resources, caches, logs)
- Preserves: app_datasource*.properties, glowroot/, appcenter, lib/
- Deletes: app_src/* (except appcenter), app_resources/*, app_pwa/* (except appcenter),
  app_formuploads/*, ignite/*, app_logs/*, temp/*
- Returns: bool (success/failure)

`_check_tomcat_running(instance_name)`
- Check if Tomcat/Java process is running for this instance
- Uses `ps aux` to detect Java process with instance directory
- Returns: tuple (is_running: bool, pid: int | None)

**Configuration Integration**:
- Reads from 6 config sections: mysql_instances, joget_instances, database_defaults, joget_defaults, glowroot_defaults, verification
- All behavior controlled by YAML
- Environment variable resolution for passwords

**What It Configures**:
1. Tomcat ports (server.xml)
2. Glowroot APM (admin.json)
3. MySQL database + user
4. Joget datasource files (properties)
5. Database schema (114 tables)
6. Admin user and roles

---

### 2. mysql_inventory.py

**Purpose**: Scan and inventory MySQL server installations

**Class: MySQLInventory**

**Key Methods**:
- `find_mysql_installations()`: Scans common macOS paths for MySQL installations
- `_analyze_installation(path)`: Examines installation for binaries, configs, data directories
- `_parse_config(config_file)`: Extracts port, datadir, socket from my.cnf
- `find_running_processes()`: Uses `ps aux` to detect running mysqld
- `check_ports_in_use()`: Uses `lsof` to check ports 3306-3311
- `generate_report()`: Formatted console output
- `save_report_json(filename)`: JSON export

**Search Paths**:
- `/usr/local/mysql[1-6]` (manual installations)
- `/opt/homebrew/opt/mysql*` (Homebrew ARM64)
- `/usr/local/Cellar/mysql*` (Homebrew Intel)

**Use Case**: Check infrastructure before adding new instances

---

### 3. mysql_setup_generator.py

**Purpose**: Generate installation scripts for new MySQL server instances

**What It Generates**:
- MySQL configuration files (my.cnf) for each instance
- Bash installation script
- Helper scripts (start.sh, stop.sh, status.sh, connect.sh)
- Quick reference documentation

**Functions**:
- `generate_mysql_config(instance_num, port, base_path)`: Creates my.cnf content
- `generate_installation_script(start_instance, num_instances, mysql_version, base_path)`: Creates bash script

**Use Case**: Rarely needed - only when adding mysql7+ servers

---

### 4. joget_db_manager.py (LEGACY)

**Purpose**: Database-only operations without Joget configuration

**Class: JogetDatabaseManager**

**Key Methods**:
- `create_database(instance_name, db_name, charset, collation)`: Creates empty database
- `create_user(instance_name, username, password, db_name)`: Creates MySQL user
- `drop_database(instance_name, db_name)`: Drops database
- `drop_user(instance_name, username)`: Drops user
- `backup_database(instance_name, db_name)`: mysqldump backup
- `install_database(db_name, db_config)`: Database + user creation
- `reinstall_database(db_name, db_config, backup)`: Drop + recreate

**What It Does NOT Do**:
- Configure Tomcat
- Configure Glowroot
- Create datasource files
- Import SQL schema
- Create admin user/roles

**Use Case**: Rarely used - prefer joget_instance_manager.py for complete setups

---

## Configuration Files

### config/joget_instances_config.yaml

**Structure**:

```yaml
# Section 1: MySQL Instances (infrastructure)
mysql_instances:
  mysql1:
    path: /usr/local/mysql
    port: 3306
    socket: /tmp/mysql.sock
    host: localhost
    root_password: ${MYSQL1_ROOT_PASSWORD}

# Section 2: Joget Instances (applications)
joget_instances:
  joget_instance_1:
    enabled: true
    directory: /path/to/joget
    version: "9.0.0"
    environment: org_name
    database:
      name: jwdb
      mysql_instance: mysql1
      user: joget_user
      password: ${JOGET_PASSWORD}
    tomcat:
      http_port: 8080
      shutdown_port: 8005
      ajp_port: 8009
      server_xml_pattern: apache-tomcat-*/conf/server.xml
    glowroot:
      enabled: true
      port: 4000
      admin_json_pattern: wflow/glowroot/agent-*/admin.json
    description: "Description"
    owner: "Team"

# Section 3: Database Defaults
database_defaults:
  charset: utf8mb4
  collation: utf8mb4_unicode_ci
  driver: com.mysql.jdbc.Driver
  jdbc_parameters:
    characterEncoding: UTF-8
    useSSL: false
    allowPublicKeyRetrieval: true
  user_hosts:
    - localhost
    - "%"

# Section 4: Joget Defaults
joget_defaults:
  datasource_profile: default
  paths:
    wflow_dir: wflow
    glowroot_dir: wflow/glowroot
    data_dir: data
    datasource_file: app_datasource.properties
    datasource_profile_pattern: "app_datasource-{profile}.properties"
  sql_schema_file: data/jwdb-empty.sql
  admin:
    username: admin
    password: admin
    password_hash: 21232f297a57a5a743894a0e4a801fc3
  roles:
    - id: ROLE_ADMIN
      name: Admin
      description: Administrator

# Section 5: Glowroot Defaults
glowroot_defaults:
  users:
    - username: anonymous
      roles: [Administrator]
  web:
    bind_address: "0.0.0.0"
    context_path: "/"
  storage:
    rollup_expiration_hours: [72, 336, 2160, 2160]

# Section 6: Verification Settings
verification:
  min_table_count: 100
  required_tables:
    - dir_user
    - dir_role
```

### .env

Environment variables for passwords:
```bash
MYSQL1_ROOT_PASSWORD=root_pass
JOGET_PROD_PASSWORD=joget_pass
```

**Important**: Never commit .env to git!

---

## Running Scripts

### Primary Tool: Instance Manager

```bash
source venv/bin/activate

# Complete setup of new organization
python3 scripts/joget_instance_manager.py --setup joget_instance_7

# Verify existing instance
python3 scripts/joget_instance_manager.py --verify joget_instance_4

# List all instances
python3 scripts/joget_instance_manager.py --list
```

### Infrastructure Tools

```bash
# Scan MySQL installations
python3 scripts/mysql_inventory.py

# Generate MySQL installation scripts (rare)
python3 scripts/mysql_setup_generator.py
```

---

## Common Development Tasks

### Adding Configuration-Driven Features

When adding new features to joget_instance_manager.py:

1. **Add to YAML config** (never hardcode):
```yaml
new_section:
  setting1: value1
  setting2: value2
```

2. **Read in Python code**:
```python
config_section = self.config.get('new_section', {})
setting1 = config_section.get('setting1', 'default_value')
```

3. **Use configuration values**:
```python
# Good - configuration-driven
value = config.get('setting')

# Bad - hardcoded
value = "hardcoded_string"
```

### Testing Changes

```bash
# Dry run (no changes made)
python3 scripts/joget_instance_manager.py --setup instance_name --dry-run

# Validate YAML syntax
python3 scripts/joget_instance_manager.py --validate
```

### Debugging

- Check logs: `/tmp/joget_instance_logs/joget_instance_manager_TIMESTAMP.log`
- Use --dry-run flag
- Test with fresh Joget instance

---

## Adding New Organization Instances

**Workflow for developers**:
1. Copy Joget binaries to new directory
2. Add instance configuration to YAML
3. Add password to .env
4. Run: `--setup instance_name`
5. Start Joget

**What gets configured automatically**:
- Tomcat ports (no manual XML editing)
- Glowroot APM (proactive configuration)
- Database creation (automatic)
- Datasource files (created if missing)
- Schema import (114 tables)
- Admin user (from config)

---

## Key Design Patterns

### Configuration-Driven Architecture
- **Philosophy**: Zero hardcodings, everything in config
- **Benefits**: Easy to maintain, extend, and replicate
- **Implementation**: All settings from YAML + .env

### Proactive Configuration
- **Pattern**: Create config files BEFORE first startup
- **Example**: Glowroot admin.json created with correct port
- **Benefit**: Prevents runtime conflicts

### Comprehensive Verification
- **Pattern**: Multi-check verification after setup
- **Checks**: Database, tables, users, configuration
- **Benefit**: Catch issues before startup

### Profile-Based Properties
- **Pattern**: Joget's native app_datasource-{profile}.properties
- **Implementation**: Master file + profile-specific files
- **Benefit**: Follows Joget conventions

---

## Important Notes for Claude

1. **Never hardcode values** - always use configuration
2. **Preserve configuration-driven approach** when making changes
3. **Test with fresh instances** to ensure proactive creation works
4. **Use --dry-run** to validate changes before applying
5. **Update documentation** when adding features
6. **Keep security in mind** - passwords in .env, never in config YAML
7. **Maintain backward compatibility** with existing instances
