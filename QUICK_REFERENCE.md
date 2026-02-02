# Joget Instance Manager - Quick Reference

**Jump to:** [Common Tasks](#common-tasks) | [Instance Management](#instance-management) | [Database Operations](#database-operations) | [Troubleshooting](#troubleshooting)

---

## Common Tasks

### "I need to clean/reset an instance"

```bash
# Reset instance to completely clean state (with backup)
python3 scripts/joget_instance_manager.py --reset jdx5

# Reset without backup (faster, use only for test instances)
python3 scripts/joget_instance_manager.py --reset jdx5 --no-backup

# Preview what will be cleaned (dry run)
python3 scripts/joget_instance_manager.py --reset jdx5 --dry-run

# Reset multiple instances at once
python3 scripts/joget_instance_manager.py --reset jdx4,jdx5,jdx6
```

**What gets cleaned:**
- Database: ALL tables dropped and recreated (114 fresh tables)
- Filesystem: app_src/*, app_resources/*, caches, logs
- Preserves: appcenter, configs, lib/
- Automatic backup to `/tmp/joget_backups/`
- Rollback on failure

---

### "I need to set up a new instance"

```bash
# Configure complete new instance (one command)
python3 scripts/joget_instance_manager.py --setup jdx4

# Just configure Tomcat ports
python3 scripts/joget_instance_manager.py --configure-tomcat jdx4

# Just configure Glowroot APM
python3 scripts/joget_instance_manager.py --configure-glowroot jdx4

# Just configure database
python3 scripts/joget_instance_manager.py --create-database jdx4
```

---

### "I need to verify instance configuration"

```bash
# Validate configuration
python3 scripts/joget_instance_manager.py --validate

# List all configured instances
python3 scripts/joget_instance_manager.py --list

# Check specific instance
python3 scripts/joget_instance_manager.py --verify jdx5
```

---

## Instance Management

### Setup New Instance

```bash
# 1. Edit config to add new instance
vim ~/.joget/instances.yaml

# 2. Add password to .env
echo "JOGET_NEW_PASSWORD=secure_password" >> .env

# 3. Configure the new instance
python3 scripts/joget_instance_manager.py --setup jdx7

# 4. Verify configuration
python3 scripts/joget_instance_manager.py --verify jdx7

# 5. Verify tomcat.sh has required JVM flags (see Troubleshooting)

# 6. Start Tomcat
cd /path/to/joget-instance
./tomcat.sh start
```

### Reset Existing Instance

```bash
# 1. Stop Tomcat (if running)
cd /path/to/joget-instance
./tomcat.sh stop

# 2. Reset instance
python3 scripts/joget_instance_manager.py --reset jdx5

# 3. Restart Tomcat
cd /path/to/joget-instance
./tomcat.sh start
```

---

## Database Operations

### Clean Database (Complete Reset)

```bash
# Full reset with backup
python3 scripts/joget_instance_manager.py --reset jdx5

# What this does:
# 1. Backs up database to /tmp/joget_backups/
# 2. Drops ALL tables in database
# 3. Drops and recreates database
# 4. Imports fresh schema (114 tables)
# 5. Creates admin user
# 6. Cleans filesystem artifacts
# 7. Verifies clean state
```

### Manual Database Backup

```bash
# Find MySQL port from config
python3 scripts/joget_instance_manager.py --list

# Manual backup (replace port)
mysqldump -h 127.0.0.1 -P 3310 -u root -p jwdb > backup_$(date +%Y%m%d_%H%M%S).sql

# Restore from backup
mysql -h 127.0.0.1 -P 3310 -u root -p jwdb < backup_20251118_120000.sql
```

### Check Database State

```bash
# Connect to instance database (replace port)
mysql -h 127.0.0.1 -P 3310 -u root -p jwdb

# Check table count
SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='jwdb';

# List all apps
SELECT appId, name FROM app_app;

# List all forms
SELECT appId, formId, name FROM app_form;
```

---

## Troubleshooting

### "Instance won't start"

```bash
# Check if port is already in use
lsof -i :8085

# Check Tomcat logs
tail -f /path/to/joget/apache-tomcat-*/logs/catalina.out

# Verify database connection
mysql -h 127.0.0.1 -P 3310 -u root -p -e "SELECT 1"

# Check instance configuration
python3 scripts/joget_instance_manager.py --verify jdx5
```

### "Ignite cache failure / cacheManager is null"

**Error in catalina.out:** `Cache manager inMemoryCacheManager not available` or `"cacheManager" is null`

**Cause:** Missing required JVM flags in `tomcat.sh`.

**Solution:** Ensure `tomcat.sh` in the instance root has these critical flags:
```bash
export JAVA_OPTS="-Xmx768M -Dwflow.ignite=true -Dwflow.asyncRequestTimeout=5000 --add-opens=java.base/java.nio=ALL-UNNAMED ..."
```

All three are required for Joget 9.x on Java 17+:
- `-Dwflow.ignite=true` — enables Ignite cache manager
- `-Dwflow.asyncRequestTimeout=5000` — async request timeout
- `--add-opens=java.base/java.nio=ALL-UNNAMED` — Java module access for Ignite

### "LicenseListener.waitForDataSource loops forever"

**Symptom:** Hundreds of repeated `LicenseListener.waitForDataSource` lines in catalina.out.

**Cause:** Cascading failure from Ignite cache not initializing (see above).

**Solution:** Fix `tomcat.sh` JVM flags, then restart.

### "Glowroot port conflict after hostname change"

**Error:** `Error binding to 0.0.0.0:4000`

**Cause:** Glowroot stores config per hostname at `wflow/glowroot/agent-{hostname}/admin.json`. When your Mac hostname changes, a new `admin.json` is created with default port 4000.

**Solution:**
```bash
# Check your current hostname
hostname

# Fix the admin.json for your hostname
python3 scripts/joget_instance_manager.py --configure-glowroot jdx4
# Or manually edit: {instance}/wflow/glowroot/agent-$(hostname)/admin.json
```

### "Port conflicts"

```bash
# Check what's using the port
lsof -i :8085

# Kill the process
kill <PID>

# Or reconfigure instance to use different port
vim ~/.joget/instances.yaml
python3 scripts/joget_instance_manager.py --configure-tomcat jdx5
```

### "Database connection failed"

```bash
# Verify MySQL is running on correct port
ps aux | grep mysql | grep 3310

# Test connection
mysql -h 127.0.0.1 -P 3310 -u root -p -e "SELECT @@port, DATABASE()"

# Check database exists
mysql -h 127.0.0.1 -P 3310 -u root -p -e "SHOW DATABASES LIKE 'jwdb'"

# Recreate database
python3 scripts/joget_instance_manager.py --create-database jdx5
```

### "Wrong data after reset"

```bash
# Verify you're connected to the right port
mysql -h 127.0.0.1 -P 3310 -u root -p -e "SELECT @@port"
# Must show: 3310 (not 3306!)

# ALWAYS use -h 127.0.0.1 with -P to force TCP connection
# Without -h, MySQL uses socket and ignores -P flag!
```

### "Backup/restore issues"

```bash
# Check backups exist
ls -lh /tmp/joget_backups/

# Manual restore
mysql -h 127.0.0.1 -P 3310 -u root -p jwdb < /tmp/joget_backups/backup.sql

# Verify restore worked
mysql -h 127.0.0.1 -P 3310 -u root -p jwdb -e "SELECT COUNT(*) FROM app_app"
```

---

## Configuration Files

### Main Config

**Location**: `~/.joget/instances.yaml`

**Edit to**:
- Add new instances
- Change ports
- Update database credentials
- Modify paths

**After editing, run**:
```bash
python3 scripts/joget_instance_manager.py --validate
```

### Environment Variables

**Location**: `.env` (in joget-instance-manager root)

**Contains**:
- MySQL root passwords
- Database user passwords
- Web admin passwords

**Required variables per instance**:
```bash
MYSQL4_ROOT_PASSWORD=...       # MySQL root access
JOGET_CLIENT_ALPHA_PASSWORD=...  # Database user password
JDX4_PASSWORD=...               # Web admin password
```

---

## Instance Port Reference

| Instance | Web Port | MySQL Port | Socket | Glowroot | Database | User |
|----------|----------|------------|--------|----------|----------|------|
| jdx1 | 8080 | 3306 | /tmp/mysql.sock | 4000 | joget_prod | joget_prod |
| jdx2 | 9999 | 3307 | /tmp/mysql2.sock | 4004 | joget_staging | joget_staging |
| jdx3 | 8888 | 3308 | /tmp/mysql3.sock | 6001 | joget_dev | joget_dev |
| jdx4 | 8084 | 3309 | /tmp/mysql4.sock | 4014 | jwdb | joget_client_alpha |
| jdx5 | 8085 | 3310 | /tmp/mysql5.sock | 4015 | jwdb | joget_client_beta |
| jdx6 | 8086 | 3311 | /tmp/mysql6.sock | 4016 | jwdb | joget_qa1 |
| jdx7 | 8077 | 3311 | /tmp/mysql6.sock | 4017 | jwdb_dev7 | joget_dev7 |

**Access instances:**
- Web UI: `http://localhost:<web_port>/jw`
- Database: `mysql -h 127.0.0.1 -P <mysql_port> -u root -p <database>`

---

## File Locations

```
joget-instance-manager/
├── scripts/
│   ├── joget_instance_manager.py      # Primary tool (setup, reset, verify)
│   ├── bootstrap_joget_instance.py    # Bootstrap formCreator
│   ├── health_check.py               # Instance health checks
│   └── validate_frs_config.py        # FRS config validation
├── .env                               # Environment variables
├── README.md                          # Full documentation
├── QUICK_REFERENCE.md                 # This file
├── SETUP.md                           # First-time setup
└── CLAUDE.md                          # Technical reference

Config:
~/.joget/instances.yaml                # Single source of truth

Joget instances:
/Users/aarelaponin/joget-*             # Instance directories
  ├── tomcat.sh                        # Startup script (JVM flags!)
  ├── apache-tomcat-*/conf/server.xml  # Tomcat ports
  ├── wflow/app_datasource*.properties # Datasource config
  └── wflow/glowroot/agent-*/admin.json# Glowroot config (per hostname)

Backups:
/tmp/joget_backups/                    # Automatic reset backups
```

---

## Common Workflows

### Clean Instance for Fresh Deployment

```bash
# 1. Stop Tomcat
cd /path/to/joget-instance
./tomcat.sh stop

# 2. Reset instance
cd /Users/aarelaponin/PycharmProjects/dev/joget-instance-manager
python3 scripts/joget_instance_manager.py --reset jdx5

# 3. Verify clean state
python3 scripts/joget_instance_manager.py --verify jdx5

# 4. Start Tomcat
cd /path/to/joget-instance
./tomcat.sh start
```

### Set Up Test Environment (jdx4, jdx5, jdx6)

```bash
# Reset all test instances at once
python3 scripts/joget_instance_manager.py --reset jdx4,jdx5,jdx6

# Verify all instances
python3 scripts/joget_instance_manager.py --list
```

---

## Tips

### Speed Up Reset

```bash
# Skip backup for test instances
python3 scripts/joget_instance_manager.py --reset jdx5 --no-backup
```

### Batch Operations

```bash
# Reset multiple instances
python3 scripts/joget_instance_manager.py --reset jdx4,jdx5,jdx6
```

### Dry Run First

```bash
# Always preview changes first
python3 scripts/joget_instance_manager.py --reset jdx5 --dry-run
```

---

## Getting Help

```bash
# Show all available commands
python3 scripts/joget_instance_manager.py --help

# Read full documentation
cat README.md
```