# Sysadmin Scripts - Quick Reference

**Jump to:** [Common Tasks](#common-tasks) | [Instance Management](#instance-management) | [Database Operations](#database-operations) | [Troubleshooting](#troubleshooting)

---

## Common Tasks

### "I need to clean/reset an instance"

```bash
# Reset instance to completely clean state (with backup)
python3 scripts/joget_instance_manager.py --reset joget_instance_5

# Reset without backup (faster, use only for test instances)
python3 scripts/joget_instance_manager.py --reset joget_instance_5 --no-backup

# Preview what will be cleaned (dry run)
python3 scripts/joget_instance_manager.py --reset joget_instance_5 --dry-run

# Reset multiple instances at once
python3 scripts/joget_instance_manager.py --reset joget_instance_4,joget_instance_5,joget_instance_6
```

**What gets cleaned:**
- ✅ Database: ALL tables dropped and recreated (114 fresh tables)
- ✅ Filesystem: app_src/*, app_resources/*, caches, logs
- ✅ Preserves: appcenter, configs, lib/
- ✅ Automatic backup to `/tmp/joget_backups/`
- ✅ Rollback on failure

---

### "I need to set up a new instance"

```bash
# Configure complete new instance (one command)
python3 scripts/joget_instance_manager.py --configure joget_instance_4

# Just configure Tomcat ports
python3 scripts/joget_instance_manager.py --configure-tomcat joget_instance_4

# Just configure Glowroot APM
python3 scripts/joget_instance_manager.py --configure-glowroot joget_instance_4

# Just configure database
python3 scripts/joget_instance_manager.py --configure-database joget_instance_4
```

---

### "I need to check what MySQL instances are available"

```bash
# Scan system for MySQL installations
python3 scripts/mysql_inventory.py

# Check specific ports
python3 scripts/mysql_inventory.py --ports 3306,3307,3308,3309,3310,3311
```

---

### "I need to verify instance configuration"

```bash
# Validate all instances
python3 scripts/joget_instance_manager.py --validate

# List all configured instances
python3 scripts/joget_instance_manager.py --list

# Check specific instance details
python3 scripts/joget_instance_manager.py --verify joget_instance_5
```

---

## Instance Management

### Setup New Instance

```bash
# 1. Check available MySQL instances
python3 scripts/mysql_inventory.py

# 2. Edit config to add new instance
vim config/joget_instances_config.yaml

# 3. Configure the new instance
python3 scripts/joget_instance_manager.py --configure joget_instance_7

# 4. Verify configuration
python3 scripts/joget_instance_manager.py --verify joget_instance_7

# 5. Start Tomcat
cd /path/to/joget-instance
./start.sh
```

### Reset Existing Instance

```bash
# 1. Stop Tomcat (if running)
ps aux | grep "joget-enterprise" | grep -v grep
kill <PID>

# 2. Reset instance
python3 scripts/joget_instance_manager.py --reset joget_instance_5

# 3. Restart Tomcat
cd /path/to/joget-instance
./start.sh
```

---

## Database Operations

### Clean Database (Complete Reset)

```bash
# Full reset with backup
python3 scripts/joget_instance_manager.py --reset joget_instance_5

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
python3 scripts/joget_instance_manager.py --verify joget_instance_5
```

### "Port conflicts"

```bash
# Check what's using the port
lsof -i :8085

# Kill the process
kill <PID>

# Or reconfigure instance to use different port
vim config/joget_instances_config.yaml
python3 scripts/joget_instance_manager.py --configure-tomcat joget_instance_5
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
python3 scripts/joget_instance_manager.py --configure-database joget_instance_5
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

**Location**: `config/joget_instances_config.yaml`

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
- Instance-specific settings

**Required variables**:
```bash
MYSQL1_ROOT_PASSWORD=...
MYSQL2_ROOT_PASSWORD=...
MYSQL5_ROOT_PASSWORD=...  # For jdx5
MYSQL6_ROOT_PASSWORD=...
JOGET_CLIENT_BETA_PASSWORD=...  # For jdx5 database user
```

---

## Instance Port Reference

| Instance | Web Port | MySQL Port | Socket | Database | User |
|----------|----------|------------|--------|----------|------|
| joget_instance_1 (jdx1) | 8080 | 3306 | /tmp/mysql.sock | jwdb | joget_moa_bo |
| joget_instance_2 (jdx2) | 9999 | 3307 | /tmp/mysql2.sock | jwdb | joget_moa_po |
| joget_instance_3 (jdx3) | 8888 | 3308 | /tmp/mysql3.sock | jwdb | joget_mdm |
| joget_instance_4 (jdx4) | 8084 | 3309 | /tmp/mysql4.sock | jwdb | joget_client_alpha |
| joget_instance_5 (jdx5) | 8085 | 3310 | /tmp/mysql5.sock | jwdb | joget_client_beta |
| joget_instance_6 (jdx6) | 8086 | 3311 | /tmp/mysql6.sock | jwdb | joget_org_f |

**Access instances:**
- Web UI: `http://localhost:<web_port>/jw`
- Database: `mysql -h 127.0.0.1 -P <mysql_port> -u root -p jwdb`

---

## File Locations

```
joget-instance-manager/
├── config/
│   └── joget_instances_config.yaml    # Main configuration
├── scripts/
│   ├── joget_instance_manager.py      # Primary tool (setup, reset, verify)
│   ├── mysql_inventory.py             # Scan MySQL installations
│   ├── mysql_setup_generator.py       # Generate MySQL configs
│   └── joget_db_manager.py            # Database backup/restore
├── .env                               # Environment variables
└── QUICK_REFERENCE.md                 # This file

Joget instances:
/Users/aarelaponin/joget-*             # Instance directories

Backups:
/tmp/joget_backups/                    # Automatic reset backups

FRS integration:
~/.frs-dev/config.yaml                 # FRS platform config (auto-synced)
```

---

## Common Workflows

### Clean Instance for Fresh MDM Deployment

```bash
# 1. Stop Tomcat
ps aux | grep joget-enterprise | grep 8085
kill <PID>

# 2. Reset instance
cd /Users/aarelaponin/PycharmProjects/dev/joget-instance-manager
python3 scripts/joget_instance_manager.py --reset joget_instance_5

# 3. Verify clean state
python3 scripts/joget_instance_manager.py --verify joget_instance_5

# 4. Start Tomcat
cd /Users/aarelaponin/joget-enterprise-linux-9.0.0-5
./start.sh

# 5. Continue with MDM deployment from frs-development-platform
```

### Set Up Test Environment (jdx4, jdx5, jdx6)

```bash
# Reset all test instances at once
python3 scripts/joget_instance_manager.py --reset joget_instance_4,joget_instance_5,joget_instance_6

# Verify all instances
python3 scripts/joget_instance_manager.py --list
```

---

## Tips

### Speed Up Reset

```bash
# Skip backup for test instances (< 1 second)
python3 scripts/joget_instance_manager.py --reset joget_instance_5 --no-backup
```

### Batch Operations

```bash
# Reset multiple instances
python3 scripts/joget_instance_manager.py --reset joget_instance_4,joget_instance_5,joget_instance_6

# Configure multiple instances
for i in 4 5 6; do
  python3 scripts/joget_instance_manager.py --configure joget_instance_$i
done
```

### Dry Run First

```bash
# Always preview changes first
python3 scripts/joget_instance_manager.py --reset joget_instance_5 --dry-run
```

---

## Getting Help

```bash
# Show all available commands
python3 scripts/joget_instance_manager.py --help

# Show examples
python3 scripts/joget_instance_manager.py --help | grep -A 20 "Examples:"

# Read full documentation
cat README_SYSADMIN.md
```

---

## Related Documentation

- **[README_SYSADMIN.md](README_SYSADMIN.md)** - Complete documentation
- **[FRS Development Platform](../frs-development-platform/)** - Integration with FRS tools
- **[Configuration Bridge Guide](../frs-development-platform/docs/guides/CONFIG_BRIDGE_GUIDE.md)** - How configs sync
