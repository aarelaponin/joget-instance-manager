# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository Overview

This repository provides tools for **configuring and managing Joget workflow instances** on macOS. It handles instance setup, database configuration, and lifecycle management for multi-organization development environments.

**Purpose**: Development environment for building Joget solutions for multiple organizations simultaneously, where each instance represents an independent organization's solution.

## Quick Start - New Instance Setup

1. Ensure instance defined in `~/.joget/instances.yaml`
2. Ensure passwords in `.env`:
   - `MYSQL{N}_ROOT_PASSWORD` - MySQL root access (for database creation)
   - `JOGET_*_PASSWORD` - Database user password (for app connection)
   - `JDX{N}_PASSWORD` - Web admin password (for REST API/deployment-toolkit)
3. Run: `python scripts/joget_instance_manager.py --setup jdx4`
4. Verify `tomcat.sh` has required JVM flags (see Tomcat Startup Configuration below)
5. Start: `cd /path/to/joget && ./tomcat.sh start`

### Password Types Explained

```bash
# MySQL root passwords - used to CREATE databases and users
MYSQL4_ROOT_PASSWORD=root_password

# Joget database user passwords - used by Joget app to CONNECT to database
# Referenced in: ~/.joget/instances.yaml → database.password_env
JOGET_CLIENT_ALPHA_PASSWORD=db_user_password

# Joget web admin passwords - used for REST API access
# Referenced in: ~/.joget/instances.yaml → credentials.password_env
JDX4_PASSWORD=admin
```

### Tomcat Startup Configuration: `tomcat.sh`

Each Joget instance has a `tomcat.sh` in its root directory that sets JVM flags and starts Tomcat. For Joget 9.x on Java 17+, these flags are **required**:

```bash
export JAVA_OPTS="-Xmx768M -Dwflow.ignite=true -Dwflow.asyncRequestTimeout=5000 --add-opens=java.base/java.nio=ALL-UNNAMED -Dfile.encoding=UTF-8 -Dwflow.home=./wflow/ -javaagent:./wflow/wflow-cluster.jar -javaagent:./wflow/aspectjweaver-1.9.22.jar -javaagent:./wflow/glowroot/glowroot.jar"
```

**Critical flags:**
- `-Dwflow.ignite=true` — Enables Apache Ignite cache manager. Without this, `InMemoryCacheManager` is null, `WebApplicationContext` fails to initialize, and `LicenseListener.waitForDataSource` loops forever.
- `-Dwflow.asyncRequestTimeout=5000` — Async request timeout setting.
- `--add-opens=java.base/java.nio=ALL-UNNAMED` — Required for Ignite to access `java.nio.Buffer.address` on Java 17+ (module system restriction).

**Note:** Fresh Joget 9.x downloads may ship without `-Dwflow.ignite=true` and `-Dwflow.asyncRequestTimeout=5000`. Always verify before first startup.

### Glowroot Hostname-Specific Configuration

Glowroot creates config at `wflow/glowroot/agent-{hostname}/admin.json`. If the Mac hostname changes (e.g., `MacBook-Pro-4.local` → `MacBook-Pro-5.local`), Glowroot creates a new `admin.json` with **default port 4000**, ignoring the configured port. Run `--configure-glowroot` to fix, or manually edit the `admin.json` for the current hostname.

## Tool Ecosystem

```
┌─────────────────────────────────────┐
│  joget-instance-manager             │  ← Instance Configuration Layer
│  (setup, reset, configure)          │
│                                     │
│  Creates: Database, Tomcat config,  │
│           Datasource, Schema        │
└──────────────┬──────────────────────┘
               │ writes/reads
               ▼
┌─────────────────────────────────────┐
│  ~/.joget/instances.yaml            │  ← Single Source of Truth
│  (shared configuration)             │
└──────────────┬──────────────────────┘
               │ reads
               ▼
┌─────────────────────────────────────┐
│  joget-deployment-toolkit           │  ← Content Deployment Layer
│  (deploy forms, MDM, apps)          │
└─────────────────────────────────────┘
```

## Project Structure

```
joget-instance-manager/
├── scripts/
│   ├── joget_instance_manager.py     # PRIMARY: Instance setup/reset/configure
│   ├── bootstrap_joget_instance.py   # Bootstrap formCreator for API deployments
│   ├── health_check.py               # Instance health monitoring
│   └── validate_frs_config.py        # FRS configuration validation
├── config/
│   └── form_creator/                 # Form creator configurations
├── tests/                            # Test suite
├── .env                              # Environment variables (passwords)
├── README.md                         # User documentation
├── QUICK_REFERENCE.md                # Command cheatsheet
├── SETUP.md                          # Setup instructions
└── CLAUDE.md                         # This file
```

## Development Environment

- Python: 3.13.0
- Environment: PyCharm project with virtual environment at `./venv`
- Platform: macOS (scripts are macOS-specific)
- Dependencies: PyYAML, python-dotenv, requests

## Configuration

### Primary Config: `~/.joget/instances.yaml`

This is the **single source of truth** for all instance configuration. Shared across tools.

```yaml
mysql_instances:
  mysql4:
    path: /usr/local/mysql4
    port: 3309
    socket: /tmp/mysql4.sock
    host: localhost
    root_password: ${MYSQL4_ROOT_PASSWORD}

instances:
  jdx4:
    name: jdx4
    enabled: true
    installation_path: /path/to/joget
    version: "9.0.0"
    environment: client_alpha
    database:
      name: jwdb
      mysql_instance: mysql4
      user: joget_client_alpha
      password_env: JOGET_CLIENT_ALPHA_PASSWORD
    tomcat:
      http_port: 8084
      shutdown_port: 8014
      ajp_port: 8024
    glowroot:
      enabled: true
      port: 4004
    credentials:
      username: admin
      password_env: JDX4_PASSWORD
```

### Passwords: `.env`

Never committed to git. Three types of passwords:

```bash
# 1. MySQL root (for database creation)
MYSQL4_ROOT_PASSWORD=root_pass

# 2. Database user (for app connection)
JOGET_CLIENT_ALPHA_PASSWORD=db_pass

# 3. Web admin (for REST API)
JDX4_PASSWORD=admin
```

---

## Primary Tool: joget_instance_manager.py

**Purpose**: Complete automated configuration of Joget instances

### Key Methods

`setup_instance(instance_name, dry_run=False)`
- Master workflow: pre-flight → Tomcat → Glowroot → database → datasource → schema → verify
- Returns: Boolean success/failure

`reset_instance(instance_name, backup=True, dry_run=False)`
- Reset instance to COMPLETELY CLEAN state (database + filesystem)
- 7-step workflow with backup, drop tables, recreate schema, clean filesystem
- What gets cleaned: ALL tables, app_src/*, app_resources/*, caches, logs
- What is preserved: app_datasource*.properties, glowroot/, appcenter, lib/
- Returns: `(success: bool, backup_file: str | None)`

`configure_tomcat_ports(instance_name, dry_run=False)`
- XML parsing and modification of Tomcat server.xml
- Configures HTTP, shutdown, and AJP ports

`configure_glowroot_port(instance_name, dry_run=False)`
- Proactive: Creates admin.json BEFORE first startup
- Prevents port conflicts

`create_database(instance_name, dry_run=False)`
- Creates MySQL database and user with privileges

`configure_joget_datasource(instance_name, dry_run=False)`
- Creates app_datasource.properties and profile-specific files

`initialize_database_schema(instance_name, dry_run=False)`
- Imports SQL schema (114 tables), creates admin user and roles

`verify_setup(instance_name)`
- 4 checks: database exists, tables exist, admin user exists, datasource correct

### Configuration Integration

- Reads from `~/.joget/instances.yaml`
- All behavior controlled by YAML
- Environment variable resolution for passwords

---

## Other Tools

### bootstrap_joget_instance.py
- Deploys formCreator form via direct SQL INSERT
- Solves bootstrap paradox for API-based deployments
- Usage: `python scripts/bootstrap_joget_instance.py --instance jdx4 --app-id farmersPortal`

### health_check.py
- Verifies web interface, database, processes, disk, memory
- Usage: `python scripts/health_check.py --instance jdx4`

### validate_frs_config.py
- Validates FRS configuration files before deployment

---

## Running Scripts

```bash
source venv/bin/activate

# Complete setup
python3 scripts/joget_instance_manager.py --setup jdx4

# Reset to clean state
python3 scripts/joget_instance_manager.py --reset jdx4

# Verify instance
python3 scripts/joget_instance_manager.py --verify jdx4

# List all instances
python3 scripts/joget_instance_manager.py --list

# Health check
python3 scripts/health_check.py --instance jdx4

# Bootstrap for API deployments
python3 scripts/bootstrap_joget_instance.py --instance jdx4 --app-id myApp
```

---

## Key Design Patterns

### Configuration-Driven Architecture
- **Philosophy**: Zero hardcodings, everything in config
- **Implementation**: All settings from `~/.joget/instances.yaml` + `.env`

### Proactive Configuration
- **Pattern**: Create config files BEFORE first startup
- **Example**: Glowroot admin.json created with correct port
- **Benefit**: Prevents runtime conflicts

### Comprehensive Verification
- **Pattern**: Multi-check verification after setup
- **Benefit**: Catch issues before startup

---

## Important Notes for Claude

1. **Never hardcode values** - always use configuration
2. **Primary config file**: `~/.joget/instances.yaml` (not config/joget_instances_config.yaml)
3. **Three password types** - MySQL root, database user, web admin
4. **Use --dry-run** to validate changes before applying
5. **Keep security in mind** - passwords in .env, never in config YAML
6. **Preserve configuration-driven approach** when making changes
7. **`tomcat.sh` JVM flags** - Joget 9.x requires `-Dwflow.ignite=true` and `--add-opens=java.base/java.nio=ALL-UNNAMED` in `tomcat.sh`; fresh installs may ship without these
8. **Glowroot is hostname-specific** - config lives at `agent-{hostname}/admin.json`; hostname changes cause port reversion to 4000
9. **Start instances with `./tomcat.sh start`** - not `./startup.sh` or `./joget.sh start`
