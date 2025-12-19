# Joget Sysadmin Utilities

**Infrastructure Layer for FRS Development Platform**

Automated setup and management tools for multi-organization Joget workflow deployments on macOS.

**📖 Quick Access:**
- **[Quick Reference Guide](QUICK_REFERENCE.md)** - Common tasks and commands
- **[Clean/Reset Instance](#cleanreset-an-instance)** - Most common operation
- **[Set Up Instance](#set-up-new-instance)** - Configure new instance
- **[Troubleshooting](#troubleshooting)** - Common issues

## 🎯 Role in Integrated Ecosystem

This is the **infrastructure layer** that creates and configures the MySQL and Joget instances that all other components depend on. It automatically exports configuration to the FRS Development Platform, making instances immediately available to all tools.

**Part of:** [FRS Development Platform Ecosystem](../frs-development-platform/docs/architecture/ECOSYSTEM_ARCHITECTURE.md)

**Integration Point:** Automatically exports to `~/.frs-dev/config.yaml` during instance setup (Step 8)

**📋 Component To-Do List:** See [joget-instance-manager section](../frs-development-platform/COMPONENT_TODO_LISTS.md#2-joget-instance-manager-infrastructure-layer)

## Overview

### Multi-Organization Development Environment

This repository provides utilities for managing a development environment where you develop Joget solutions for **multiple organizations simultaneously**. Each Joget instance on your development machine represents one organization's complete solution that will eventually deploy to their own data center.

**Your Development Environment:**
```
Instance      MySQL    Organization          Future Deployment
──────────    ─────    ────────────          ─────────────────
instance_1    mysql1   Organization A    →   Their data center
instance_2    mysql2   Organization B    →   Their data center
instance_3    mysql3   Organization C    →   Their data center
instance_4    mysql4   Client Alpha      →   Their data center
instance_5    mysql5   Client Beta       →   Their data center
instance_6    mysql6   Organization F    →   Their data center
```

**Why Complete Isolation?**
- Each organization is independent with their own infrastructure
- Each deploys to a separate data center in production
- Development environment mirrors production topology
- Master data can be propagated across instances during development
- Each solution deploys independently to its organization

---

## 🚀 Quick Start - Common Tasks

**📖 For detailed commands and examples, see [QUICK_REFERENCE.md](QUICK_REFERENCE.md)**

### Clean/Reset an Instance

```bash
# Reset instance to clean state (most common operation)
python3 scripts/joget_instance_manager.py --reset jdx5

# Reset without backup (faster)
python3 scripts/joget_instance_manager.py --reset jdx5 --no-backup
```

**What this does:** Drops ALL database tables, recreates fresh schema (114 tables), cleans filesystem, creates admin user. See [Reset Capability](#reset-capability) below for full details.

### Set Up New Instance

```bash
# Complete instance setup (one command)
python3 scripts/joget_instance_manager.py --configure jdx4
```

### Check Instances

```bash
# List all instances
python3 scripts/joget_instance_manager.py --list

# Check MySQL availability
python3 scripts/mysql_inventory.py
```

### View Shared Config

```bash
# List all instances (reads from ~/.joget/instances.yaml)
python3 scripts/joget_instance_manager.py --list

# View the config file directly
cat ~/.joget/instances.yaml
```

**Note:** `~/.joget/instances.yaml` is now the **primary configuration file** read by this tool. It's the single source of truth for all instance configuration and is shared across all deployment tools.

### Bootstrap Instance

```bash
# Bootstrap formCreator form (required for API-based deployments)
python3 scripts/bootstrap_joget_instance.py --instance jdx4 --app-id farmersPortal

# Check if already bootstrapped
python3 scripts/bootstrap_joget_instance.py --instance jdx4 --app-id farmersPortal --check-only
```

**What this does:** Deploys the formCreator form via direct SQL (bootstrap paradox solution), enabling all subsequent form deployments via API.

### Health Check

```bash
# Check instance health
python3 scripts/health_check.py --instance jdx4

# Check all instances
python3 scripts/health_check.py --all
```

**What this does:** Verifies web interface, database connectivity, process status, disk space, and memory usage.

**📚 More Examples:** See [QUICK_REFERENCE.md](QUICK_REFERENCE.md) for troubleshooting, database operations, and complete workflows.

---

## The Six Utilities

### 🎯 PRIMARY TOOL: `joget_instance_manager.py`

**Complete automated setup of Joget organization instances**

This is your main tool for adding new organizations. One command sets up everything needed for a new organization instance.

**What it configures automatically:**
1. ✅ Tomcat ports (HTTP, shutdown, AJP)
2. ✅ Glowroot APM monitoring (with correct port)
3. ✅ MySQL database creation
4. ✅ Database user with privileges
5. ✅ Joget datasource configuration files
6. ✅ SQL schema import (114 tables)
7. ✅ Admin user and default roles
8. ✅ Complete verification (4 checks)

**Key Features:**
- **Configuration-driven**: Everything controlled by YAML config
- **Zero hardcodings**: All settings from `config/joget_instances_config.yaml`
- **Zero manual steps**: Complete automation from fresh install to ready-to-start
- **Proactive configuration**: Files created before first startup (prevents port conflicts)

**When to use:** Adding a new organization instance (recommended for all setups)

<a name="reset-capability"></a>
**Reset Capability (Complete Cleanup):**
- **Thorough cleanup**: `--reset` performs COMPLETE cleanup of database AND filesystem
  - **Database**: Drops ALL tables explicitly + recreates with fresh schema (114 tables)
  - **Filesystem**: Removes app_src/*, app_resources/*, caches, logs (preserves appcenter + configs)
- **Safe by default**: Automatic backup before reset (1-2 MB, stored in `/tmp/joget_backups/`)
- **Fast iteration**: Clean instance in < 1 second (with --no-backup) or < 60 seconds (with backup)
- **Smart detection**: Warns if Tomcat is running (requires restart for changes to take effect)
- **Batch operations**: Reset multiple test instances at once (e.g., `--reset joget_instance_4,joget_instance_5,joget_instance_6`)
- **Rollback support**: Automatic restore from backup if schema import fails
- **When to use**: Between development cycles, before deploying new configurations, or when App Center shows stale applications

---

### 🔍 Infrastructure Tool: `mysql_inventory.py`

**Scan and inventory MySQL installations**

Scans your macOS system for MySQL installations, running processes, and port usage.

**What it shows:**
- Installed MySQL instances and their paths
- Configuration details (ports, sockets, data directories)
- Running MySQL processes
- Port availability (3306-3311)
- Recommendations for new installations

**When to use:** Before adding new instances to check available MySQL servers

---

### 🏗️ Infrastructure Tool: `mysql_setup_generator.py`

**Generate installation scripts for new MySQL servers**

Creates bash scripts and configuration files for installing additional MySQL server instances (mysql7, mysql8, etc.).

**What it generates:**
- MySQL configuration files (my.cnf) for each instance
- Installation bash script
- Helper scripts (start.sh, stop.sh, status.sh, connect.sh)
- Quick reference guide

**When to use:**
- Rarely needed - you already have 6 MySQL instances
- Only when you need mysql7+ for additional capacity
- Consider reusing existing MySQL instances first (multiple databases per server)

---

### 🗄️ Legacy Tool: `joget_db_manager.py`

**Database-only operations (legacy)**

Creates and manages MySQL databases without configuring Joget application files.

**What it does:**
- Creates empty MySQL databases
- Creates database users with privileges
- Backs up databases
- Shows connection information

**What it does NOT do:**
- Configure Tomcat or Glowroot
- Create datasource files
- Import SQL schema
- Create admin users or roles

**When to use:**
- Rarely - use `joget_instance_manager.py` instead for complete setups
- Only when you need database operations without Joget configuration

### 🎯 Deployment Tool: `bootstrap_joget_instance.py`

**Bootstrap formCreator form for API-based deployments**

Deploys the formCreator form via direct SQL INSERT, solving the bootstrap paradox: you need formCreator to deploy forms via API, but formCreator itself is a form.

**What it does:**
- Deploys formCreator form to specified application
- Uses direct SQL INSERT (only script that does this)
- Creates bootstrap marker to prevent re-bootstrapping
- Verifies deployment success

**Usage:**
```bash
# Bootstrap an instance
python3 scripts/bootstrap_joget_instance.py --instance jdx4 --app-id farmersPortal

# Check if already bootstrapped
python3 scripts/bootstrap_joget_instance.py --instance jdx4 --app-id farmersPortal --check-only
```

**Requirements:**
- Application must exist in Joget before bootstrapping
- DB_PASSWORD environment variable must be set (in .env file)

**When to use:**
- After setting up a new instance with `joget_instance_manager.py`
- Before deploying any forms via API
- Only needed once per application

### 🏥 Monitoring Tool: `health_check.py`

**Comprehensive health checks for Joget instances**

Verifies that instances are running correctly by checking web interface, database, processes, and system resources.

**What it checks:**
- ✅ Web interface accessibility
- ✅ Database connectivity
- ✅ Admin console availability
- ✅ Joget process running
- ✅ Disk space
- ✅ Memory usage

**Usage:**
```bash
# Check single instance
python3 scripts/health_check.py --instance jdx4

# Check all instances
python3 scripts/health_check.py --all

# Output as JSON
python3 scripts/health_check.py --instance jdx4 --json
```

**When to use:**
- After starting an instance
- Troubleshooting connectivity issues
- Monitoring instance status
- Pre-deployment verification

---

## Quick Start: Add New Organization

### Prerequisites

1. Python 3.x with virtual environment
2. At least one MySQL server running (check with `mysql_inventory.py`)
3. Joget binaries downloaded and extracted

### Step-by-Step Workflow

**Step 1: Check Available MySQL Instances**
```bash
source venv/bin/activate
python3 scripts/mysql_inventory.py
```

This shows which MySQL instances are running and available.

**Step 2: (Optional) Install New MySQL Server**

If you need a new MySQL server (rare):
```bash
python3 scripts/mysql_setup_generator.py
# Follow the generated instructions
```

Most users can skip this - reuse existing MySQL instances.

**Step 3: Copy Joget Binaries**

```bash
cp -r joget-enterprise-linux-9.0.0 joget-enterprise-linux-9.0.0-7
```

**Step 4: Update Configuration**

Edit `config/joget_instances_config.yaml`:

```yaml
joget_instance_7:
  enabled: true
  directory: /path/to/your/joget-enterprise-linux-9.0.0-7
  version: "9.0.0"
  environment: client_gamma  # Organization name/identifier

  database:
    name: jwdb  # Standard Joget database name
    mysql_instance: mysql6  # Reuse existing MySQL server
    user: joget_client_gamma
    password: ${JOGET_CLIENT_GAMMA_PASSWORD}

  tomcat:
    http_port: 8087  # Unique port
    https_port: 8443
    shutdown_port: 8017  # Unique port
    ajp_port: 8027  # Unique port
    server_xml_pattern: apache-tomcat-*/conf/server.xml

  glowroot:
    enabled: true
    port: 4017  # Unique port
    admin_json_pattern: wflow/glowroot/agent-*/admin.json

  description: "Client Gamma organization solution"
  owner: "Dev Team"
```

**Step 5: Add Password to .env**

Edit `.env` file:
```bash
JOGET_CLIENT_GAMMA_PASSWORD=secure_password_here
```

**Step 6: Run Complete Setup**

```bash
python3 scripts/joget_instance_manager.py --setup joget_instance_7
```

This performs all 7 setup steps automatically:
1. Pre-flight checks
2. Configure Tomcat ports
3. Configure Glowroot port
4. Create database
5. Configure Joget datasource
6. Initialize database schema
7. Verify setup

**Step 7: Start Joget**

```bash
cd /path/to/your/joget-enterprise-linux-9.0.0-7
./joget.sh start
```

Access at: http://localhost:8087/jw
Login: admin / admin

---

## Configuration Guide

### Configuration File: `~/.joget/instances.yaml` (Single Source of Truth)

**⚠️ IMPORTANT:** As of 2025-11-19, configuration has been migrated to `~/.joget/instances.yaml` as the **single source of truth**.

**Configuration Architecture:**
- **PRIMARY:** `~/.joget/instances.yaml` - All instance configuration (read/write by joget-instance-manager)
- **LEGACY:** `config/joget_instances_config.yaml` - Deprecated (kept for reference only)
- **FRS Platform:** `~/.frs-dev/config.yaml` - FRS-specific workflow settings (reads from ~/.joget/instances.yaml)

**Key Benefits:**
- ✅ Single source of truth prevents configuration drift
- ✅ Shared across all projects (frs-dev, deployment tools, etc.)
- ✅ Eliminates port conflicts and stale configuration
- ✅ Centralized instance registry

The main configuration file has 6 sections:

#### 1. MySQL Instances
```yaml
mysql_instances:
  mysql1:
    path: /usr/local/mysql
    port: 3306
    socket: /tmp/mysql.sock
    host: localhost
    root_password: ${MYSQL1_ROOT_PASSWORD}
```

Defines available MySQL server instances.

#### 2. Joget Instances
```yaml
instances:
  jdx1:  # Standard naming: jdx1, jdx2, jdx3, etc.
    name: jdx1
    enabled: true
    installation_path: /path/to/joget
    version: "9.0.0"
    environment: production
    description: "Main production instance"
    owner: "Admin Team"
    database: { ... }
    tomcat: { ... }
    glowroot: { ... }
    credentials: { ... }
```

Defines each organization's Joget instance configuration. Uses standard `jdxN` naming convention (jdx1-6).

#### 3. Database Defaults
```yaml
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
```

Default database settings applied to all instances.

#### 4. Joget Defaults
```yaml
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
    first_name: Admin
    last_name: Admin
  roles:
    - id: ROLE_ADMIN
      name: Admin
      description: Administrator
```

Default Joget application settings (admin user, roles, paths).

#### 5. Glowroot Defaults
```yaml
glowroot_defaults:
  users:
    - username: anonymous
      roles: [Administrator]
  web:
    bind_address: "0.0.0.0"
    port: 4000  # Overridden per instance
  storage:
    rollup_expiration_hours: [72, 336, 2160, 2160]
```

Default Glowroot APM configuration.

#### 6. Verification Settings
```yaml
verification:
  min_table_count: 100
  required_tables:
    - dir_user
    - dir_role
    - app_app
```

Verification thresholds for setup validation.

### Environment Variables: `.env`

Store passwords and sensitive data:
```bash
# MySQL root passwords
MYSQL1_ROOT_PASSWORD=root_pass1
MYSQL2_ROOT_PASSWORD=root_pass2
# ... more MySQL passwords

# Joget database passwords
JOGET_PROD_PASSWORD=pass1
JOGET_STAGING_PASSWORD=pass2
JOGET_CLIENT_ALPHA_PASSWORD=pass3
# ... more Joget passwords
```

**Important:** Never commit `.env` to version control!

---

## Common Workflows

### Workflow 1: Add New Organization

See "Quick Start" section above.

### Workflow 2: Reinitialize Instance

If an instance becomes corrupted or you need to reset it:

```bash
# Drop the database
/usr/local/mysql4/bin/mysql -u root -p -e "DROP DATABASE IF EXISTS jwdb;"

# Run setup again
python3 scripts/joget_instance_manager.py --setup joget_instance_4
```

### Workflow 3: Check Infrastructure

Before adding instances, check available resources:

```bash
python3 scripts/mysql_inventory.py
```

### Workflow 4: Verify Existing Instance

```bash
python3 scripts/joget_instance_manager.py --verify joget_instance_4
```

Runs 4 verification checks:
1. Database exists
2. Database has required tables (>= 100)
3. Admin user exists
4. Datasource configuration is correct

### Workflow 5: Individual Configuration Steps

If you need to reconfigure specific parts without full setup:

```bash
# Reconfigure Tomcat ports only
python3 scripts/joget_instance_manager.py --configure-tomcat joget_instance_4

# Reconfigure Glowroot port only
python3 scripts/joget_instance_manager.py --configure-glowroot joget_instance_4

# Reconfigure datasource only
python3 scripts/joget_instance_manager.py --configure-datasource joget_instance_4

# Create database only (if missing)
python3 scripts/joget_instance_manager.py --create-database joget_instance_4

# Initialize schema only (if database empty)
python3 scripts/joget_instance_manager.py --init-schema joget_instance_4
```

---

## Instance Manager Commands Reference

```bash
# Complete setup (recommended)
python3 scripts/joget_instance_manager.py --setup INSTANCE_NAME

# List all instances
python3 scripts/joget_instance_manager.py --list

# Verify instance
python3 scripts/joget_instance_manager.py --verify INSTANCE_NAME

# Reset instance to clean state (drops and recreates database)
python3 scripts/joget_instance_manager.py --reset INSTANCE_NAME

# Reset without backup (dangerous - use only for test instances)
python3 scripts/joget_instance_manager.py --reset INSTANCE_NAME --no-backup

# Reset multiple instances at once
python3 scripts/joget_instance_manager.py --reset joget_instance_4,joget_instance_5,joget_instance_6

# Individual operations
python3 scripts/joget_instance_manager.py --configure-tomcat INSTANCE_NAME
python3 scripts/joget_instance_manager.py --configure-glowroot INSTANCE_NAME
python3 scripts/joget_instance_manager.py --create-database INSTANCE_NAME
python3 scripts/joget_instance_manager.py --configure-datasource INSTANCE_NAME
python3 scripts/joget_instance_manager.py --init-schema INSTANCE_NAME

# Validate configuration file
python3 scripts/joget_instance_manager.py --validate

# Dry run (test without making changes)
python3 scripts/joget_instance_manager.py --setup INSTANCE_NAME --dry-run
```

---

## Architecture Details

### Development vs Production

**Your MacBook (Development Environment)**
- 6 MySQL server instances (mysql1-6)
- 6 Joget instances (one per organization)
- Complete isolation between instances
- Master data propagation during development

**Production Deployment (Real World)**
- Each organization deploys to their own data center
- Separate physical or virtual servers
- Independent networks and security boundaries
- Each organization tests and manages their own deployment

### Why This Architecture?

1. **Mirrors Production Reality**: Development isolation matches production deployment
2. **Independent Development**: Work on multiple organization solutions simultaneously
3. **No Cross-Dependencies**: Each solution is completely self-contained
4. **Easy Deployment**: Package and deploy each solution independently
5. **Master Data Management**: Develop propagation logic across isolated instances

### Configuration-Driven Approach

**Zero Hardcodings Philosophy:**
- All settings in YAML configuration
- All passwords in environment variables
- No hardcoded values in Python code
- Easy to maintain and extend
- Changes require only config updates, no code changes

**Benefits:**
- Quick setup of new instances
- Consistent configuration across instances
- Easy to replicate environment
- Configuration can be version controlled (except .env)

---

## Troubleshooting

### Issue: Database already exists

**Error:** Database 'jwdb' already exists
**Solution:** Drop database first, then run setup:
```bash
/usr/local/mysql4/bin/mysql -u root -p -e "DROP DATABASE IF EXISTS jwdb;"
python3 scripts/joget_instance_manager.py --setup joget_instance_4
```

### Issue: Port already in use

**Error:** Address already in use on port 8084
**Solution:** Check if another instance is using that port:
```bash
lsof -i :8084
```
Update config to use different port if needed.

### Issue: Admin user cannot login

**Problem:** Setup completes but cannot login with admin/admin
**Solution:** Restart Joget instance after setup:
```bash
cd /path/to/joget
./joget.sh stop
./joget.sh start
```

### Issue: Glowroot port conflict

**Error:** Port 4000 already in use
**Solution:** The utility creates Glowroot config proactively to prevent this. If it occurs:
1. Check configured port in YAML matches admin.json
2. Ensure each instance has unique Glowroot port
3. Run `--configure-glowroot` to fix

### Issue: Missing environment variable

**Error:** Environment variable 'JOGET_XXX_PASSWORD' not set
**Solution:** Add password to `.env` file:
```bash
echo "JOGET_XXX_PASSWORD=your_password" >> .env
```

### Issue: Configuration file syntax error

**Error:** Error parsing YAML configuration
**Solution:** Validate YAML syntax:
```bash
python3 scripts/joget_instance_manager.py --validate
```

---

## File Locations

### Configuration
- Main config: `config/joget_instances_config.yaml`
- Passwords: `.env` (root directory)

### Logs
- Instance manager: `/tmp/joget_instance_logs/joget_instance_manager_TIMESTAMP.log`
- Database manager: `/tmp/joget_db_logs/` (legacy)

### Backups
- Database backups: `/tmp/joget_backups_test/` (if using joget_db_manager.py)

### Joget Instance Files
- Datasource master: `{instance}/wflow/app_datasource.properties`
- Datasource profile: `{instance}/wflow/app_datasource-default.properties`
- Glowroot config: `{instance}/wflow/glowroot/agent-{hostname}/admin.json`
- Tomcat config: `{instance}/apache-tomcat-*/conf/server.xml`
- SQL schema: `{instance}/data/jwdb-empty.sql`

---

## Master Data Propagation

The primary use case for this multi-instance environment is developing master data management solutions that propagate data across multiple organizations.

**Development Workflow:**
1. Set up multiple organization instances (instance_1, instance_2, etc.)
2. Develop master data propagation logic
3. Test data flow between isolated instances
4. Validate each organization receives correct data
5. Deploy propagation system to production

**Key Benefits:**
- Test with realistic multi-organization setup
- Ensure complete data isolation
- Validate propagation logic before production
- Each organization's data remains independent

---

## Security Best Practices

1. **Protect .env file:**
   ```bash
   chmod 600 .env
   # Add .env to .gitignore
   ```

2. **Use strong passwords:**
   - Generate unique passwords for each database user
   - Use different passwords in development vs production

3. **Limit MySQL access:**
   - Use localhost connections when possible
   - Configure user_hosts in config as needed

4. **Regular backups:**
   - Back up configuration files
   - Back up databases before reinitializing
   - Keep .env backup in secure location

5. **Version control:**
   - Commit config YAML to git
   - Never commit .env file
   - Document password management process

---

## Contributing

### Adding New Features

When modifying utilities:
1. Keep configuration-driven approach
2. Add new settings to YAML, not hardcoded
3. Update documentation
4. Test with fresh instance setup

### Project Structure

```
joget-instance-manager/
├── scripts/
│   ├── joget_instance_manager.py    # Primary tool
│   ├── mysql_inventory.py            # Infrastructure scan
│   ├── mysql_setup_generator.py      # MySQL installation
│   └── joget_db_manager.py           # Legacy database tool
├── config/
│   └── joget_instances_config.yaml   # Main configuration
├── .env                               # Passwords (not in git)
├── venv/                             # Python virtual environment
├── README.md                         # This file
├── QUICK_REFERENCE.txt              # Command cheatsheet
└── CLAUDE.md                         # Technical reference
```

---

## Support

### Getting Help

1. Check QUICK_REFERENCE.txt for command syntax
2. Review this README for detailed explanations
3. Check logs in `/tmp/joget_instance_logs/`
4. Validate configuration: `--validate` flag
5. Use `--dry-run` to test without making changes

### Useful Commands

```bash
# Check what would happen without making changes
python3 scripts/joget_instance_manager.py --setup instance_7 --dry-run

# Validate configuration syntax
python3 scripts/joget_instance_manager.py --validate

# View instance details
python3 scripts/joget_instance_manager.py --list

# Verify specific instance
python3 scripts/joget_instance_manager.py --verify instance_4
```

---

## License

This toolset is provided as-is for managing Joget multi-organization development environments.
