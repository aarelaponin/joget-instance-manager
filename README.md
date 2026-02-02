# Joget Instance Manager

**Configuration and Management Tools for Joget Workflow Instances**

Automated setup, configuration, and management of Joget workflow instances for multi-organization development environments on macOS.

**📖 Quick Access:**
- **[Quick Reference Guide](QUICK_REFERENCE.md)** - Common tasks and commands
- **[Clean/Reset Instance](#cleanreset-an-instance)** - Most common operation
- **[Set Up Instance](#set-up-new-instance)** - Configure new instance
- **[Troubleshooting](#troubleshooting)** - Common issues

## Overview

### Tool Ecosystem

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

### What This Tool Does

This repository provides utilities for **configuring and managing Joget instances** - not operating system or infrastructure tasks. It handles:

- **Joget Instance Configuration**: Tomcat ports, datasource files, Glowroot APM
- **Database Setup for Joget**: Creating databases, users, and importing Joget schema
- **Instance Lifecycle Management**: Setup, reset, verification, health checks
- **Multi-Instance Coordination**: Managing multiple Joget instances with different configurations

### Multi-Organization Development Environment

Manage a development environment where you develop Joget solutions for **multiple organizations simultaneously**. Each Joget instance represents one organization's complete solution.

```
Instance   Port    Organization          Purpose
────────   ────    ────────────          ───────
jdx1       8081    Production            Live production instance
jdx2       8082    Staging               Pre-production testing
jdx3       8083    Development           Active development
jdx4       8084    Client Alpha          Client-specific solution
jdx5       8085    Client Beta           Client-specific solution
jdx6       8086    Sandbox               Experimentation
```

**Why Complete Isolation?**
- Each organization has independent configuration
- No cross-contamination between client solutions
- Development environment mirrors production topology
- Each solution can be developed and deployed independently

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

# View the config file directly
cat ~/.joget/instances.yaml
```

**Note:** `~/.joget/instances.yaml` is the **primary configuration file** - the single source of truth for all instance configuration.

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

## Tools Overview

### 🎯 PRIMARY TOOL: `joget_instance_manager.py`

**Complete automated configuration of Joget instances**

This is your main tool for setting up and managing Joget instances. One command configures everything needed for a new instance.

**What it configures:**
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
- **Zero hardcodings**: All settings from `~/.joget/instances.yaml`
- **Zero manual steps**: Complete automation from fresh install to ready-to-start
- **Proactive configuration**: Files created before first startup (prevents port conflicts)

<a name="reset-capability"></a>
**Reset Capability (Complete Cleanup):**
- **Thorough cleanup**: `--reset` performs COMPLETE cleanup of database AND filesystem
  - **Database**: Drops ALL tables explicitly + recreates with fresh schema (114 tables)
  - **Filesystem**: Removes app_src/*, app_resources/*, caches, logs (preserves appcenter + configs)
- **Safe by default**: Automatic backup before reset (1-2 MB, stored in `/tmp/joget_backups/`)
- **Fast iteration**: Clean instance in < 1 second (with --no-backup) or < 60 seconds (with backup)
- **Smart detection**: Warns if Tomcat is running (requires restart for changes to take effect)
- **Batch operations**: Reset multiple instances at once (e.g., `--reset jdx4,jdx5,jdx6`)
- **Rollback support**: Automatic restore from backup if schema import fails
- **When to use**: Between development cycles, before deploying new configurations, or when App Center shows stale applications

---

### 🏗️ `bootstrap_joget_instance.py`

**Bootstrap formCreator form for API-based deployments**

Deploys the formCreator form via direct SQL INSERT, solving the bootstrap paradox: you need formCreator to deploy forms via API, but formCreator itself is a form.

**Usage:**
```bash
# Bootstrap an instance
python3 scripts/bootstrap_joget_instance.py --instance jdx4 --app-id farmersPortal

# Check if already bootstrapped
python3 scripts/bootstrap_joget_instance.py --instance jdx4 --app-id farmersPortal --check-only
```

**When to use:**
- After setting up a new instance with `joget_instance_manager.py`
- Before deploying any forms via API
- Only needed once per application

---

### 🏥 `health_check.py`

**Health checks for Joget instances**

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

---

### 🔍 `validate_frs_config.py`

**Validate FRS configuration files**

Validates FRS (Form Reference Specification) configuration files before deployment.

---

## Quick Start: Add New Instance

### Prerequisites

1. Python 3.x with virtual environment
2. At least one MySQL server running
3. Joget binaries downloaded and extracted

### Step-by-Step Workflow

**Step 1: Copy Joget Binaries**

```bash
cp -r joget-enterprise-linux-9.0.0 joget-enterprise-linux-9.0.0-7
```

**Step 2: Update Configuration**

Edit `~/.joget/instances.yaml`:

```yaml
instances:
  jdx7:
    name: jdx7
    enabled: true
    installation_path: /path/to/your/joget-enterprise-linux-9.0.0-7
    version: "9.0.0"
    environment: client_gamma
    description: "Client Gamma organization solution"
    owner: "Dev Team"

    database:
      name: jwdb
      mysql_instance: mysql6
      user: joget_client_gamma
      password: ${JOGET_CLIENT_GAMMA_PASSWORD}

    tomcat:
      http_port: 8087
      shutdown_port: 8017
      ajp_port: 8027
      server_xml_pattern: apache-tomcat-*/conf/server.xml

    glowroot:
      enabled: true
      port: 4017
      admin_json_pattern: wflow/glowroot/agent-*/admin.json
```

**Step 3: Add Password to .env**

```bash
echo "JOGET_CLIENT_GAMMA_PASSWORD=secure_password_here" >> .env
```

**Step 4: Run Complete Setup**

```bash
python3 scripts/joget_instance_manager.py --setup jdx7
```

This performs all setup steps automatically:
1. Pre-flight checks
2. Configure Tomcat ports
3. Configure Glowroot port
4. Create database
5. Configure Joget datasource
6. Initialize database schema
7. Verify setup

**Step 5: Verify `tomcat.sh` JVM Flags**

Before starting, ensure `tomcat.sh` in the instance root has the required JVM flags:

```bash
export JAVA_OPTS="-Xmx768M -Dwflow.ignite=true -Dwflow.asyncRequestTimeout=5000 --add-opens=java.base/java.nio=ALL-UNNAMED -Dfile.encoding=UTF-8 -Dwflow.home=./wflow/ -javaagent:./wflow/wflow-cluster.jar -javaagent:./wflow/aspectjweaver-1.9.22.jar -javaagent:./wflow/glowroot/glowroot.jar"
```

Critical flags for Joget 9.x:
- `-Dwflow.ignite=true` — Enables Ignite cache manager (without this, WebApplicationContext fails to initialize)
- `-Dwflow.asyncRequestTimeout=5000` — Async request timeout
- `--add-opens=java.base/java.nio=ALL-UNNAMED` — Required for Ignite on Java 17+

**Step 6: Start Joget**

```bash
cd /path/to/your/joget-enterprise-linux-9.0.0-7
./tomcat.sh start
```

Access at: http://localhost:8087/jw
Login: admin / admin

---

## Configuration

### Configuration File: `~/.joget/instances.yaml`

This is the **single source of truth** for all instance configuration.

#### Key Sections:

**1. MySQL Instances**
```yaml
mysql_instances:
  mysql1:
    path: /usr/local/mysql
    port: 3306
    socket: /tmp/mysql.sock
    host: localhost
    root_password: ${MYSQL1_ROOT_PASSWORD}
```

**2. Joget Instances**
```yaml
instances:
  jdx1:
    name: jdx1
    enabled: true
    installation_path: /path/to/joget
    version: "9.0.0"
    environment: production
    database: { ... }
    tomcat: { ... }
    glowroot: { ... }
```

**3. Defaults**
```yaml
database_defaults:
  charset: utf8mb4
  collation: utf8mb4_unicode_ci

joget_defaults:
  admin:
    username: admin
    password: admin
```

### Environment Variables: `.env`

Store passwords and sensitive data:
```bash
# MySQL root passwords
MYSQL1_ROOT_PASSWORD=root_pass1

# Joget database passwords
JOGET_PROD_PASSWORD=pass1
JOGET_CLIENT_ALPHA_PASSWORD=pass2
```

**Important:** Never commit `.env` to version control!

---

## Command Reference

```bash
# Complete setup
python3 scripts/joget_instance_manager.py --setup INSTANCE_NAME

# List all instances
python3 scripts/joget_instance_manager.py --list

# Verify instance
python3 scripts/joget_instance_manager.py --verify INSTANCE_NAME

# Reset instance to clean state
python3 scripts/joget_instance_manager.py --reset INSTANCE_NAME

# Reset without backup
python3 scripts/joget_instance_manager.py --reset INSTANCE_NAME --no-backup

# Reset multiple instances
python3 scripts/joget_instance_manager.py --reset jdx4,jdx5,jdx6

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

## Troubleshooting

### Issue: Database already exists

**Error:** Database 'jwdb' already exists
**Solution:** Use reset command:
```bash
python3 scripts/joget_instance_manager.py --reset jdx4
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

### Issue: Ignite cache manager fails / WebApplicationContext error

**Error:** `Cache manager inMemoryCacheManager not available` followed by `"cacheManager" is null`
**Cause:** Missing `-Dwflow.ignite=true` in `tomcat.sh`, or missing `--add-opens=java.base/java.nio=ALL-UNNAMED`
**Solution:** Ensure `tomcat.sh` in the instance root contains all required JVM flags:
```bash
export JAVA_OPTS="-Xmx768M -Dwflow.ignite=true -Dwflow.asyncRequestTimeout=5000 --add-opens=java.base/java.nio=ALL-UNNAMED ..."
```

### Issue: LicenseListener.waitForDataSource loops forever

**Error:** Repeated `LicenseListener.waitForDataSource` lines in catalina.out
**Cause:** This is a symptom of the Ignite cache failure above — the datasource never initializes.
**Solution:** Fix the JVM flags in `tomcat.sh` (see above), then restart.

### Issue: Glowroot port conflict

**Error:** `Error binding to 0.0.0.0:4000, the UI is not available`
**Cause:** Glowroot creates hostname-specific config at `wflow/glowroot/agent-{hostname}/admin.json`. If your hostname changed (e.g., from `MacBook-Pro-4.local` to `MacBook-Pro-5.local`), Glowroot creates a new `admin.json` with default port 4000 instead of your configured port.
**Solution:** Either run the configure-glowroot command to fix all agent directories:
```bash
python3 scripts/joget_instance_manager.py --configure-glowroot INSTANCE_NAME
```
Or manually edit the `admin.json` for your current hostname:
```bash
# Check your hostname
hostname
# Edit the matching admin.json
vi {instance}/wflow/glowroot/agent-$(hostname)/admin.json
# Change "port": 4000 to your configured port
```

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
- Main config: `~/.joget/instances.yaml`
- Passwords: `.env` (project root)

### Logs
- Instance manager: `/tmp/joget_instance_logs/joget_instance_manager_TIMESTAMP.log`

### Backups
- Database backups: `/tmp/joget_backups/`

### Joget Instance Files
- Startup script: `{instance}/tomcat.sh` (JVM flags — must contain `-Dwflow.ignite=true`)
- Datasource: `{instance}/wflow/app_datasource.properties`
- Glowroot config: `{instance}/wflow/glowroot/agent-{hostname}/admin.json` (hostname-specific!)
- Tomcat config: `{instance}/apache-tomcat-*/conf/server.xml`
- SQL schema: `{instance}/data/jwdb-empty.sql`

---

## Project Structure

```
joget-instance-manager/
├── scripts/
│   ├── joget_instance_manager.py    # Primary tool
│   ├── bootstrap_joget_instance.py  # Bootstrap formCreator
│   ├── health_check.py              # Instance health checks
│   └── validate_frs_config.py       # FRS config validation
├── config/
│   └── form_creator/                # Form creator configurations
├── tests/                           # Test suite
├── .env                             # Passwords (not in git)
├── README.md                        # This file
├── QUICK_REFERENCE.md               # Command cheatsheet
├── SETUP.md                         # Setup instructions
└── CLAUDE.md                        # Technical reference
```

---

## Security Best Practices

1. **Protect .env file:**
   ```bash
   chmod 600 .env
   ```

2. **Use strong passwords** for each database user

3. **Never commit `.env`** to version control

4. **Regular backups** before reset operations

---

## License

This toolset is provided for managing Joget multi-organization development environments.
