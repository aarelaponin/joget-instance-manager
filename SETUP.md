# First-Time Setup Guide

Complete setup instructions for getting the Joget Sysadmin Utilities running on your machine.

## Prerequisites

Before you begin, ensure you have:

- macOS operating system
- Python 3.x installed (`python3 --version`)
- At least one MySQL server instance running
- Joget workflow binaries downloaded
- Git installed (for cloning the repository)

---

## Step 1: Clone the Repository

```bash
git clone https://github.com/yourusername/joget-sysadmin-utilities.git
cd joget-sysadmin-utilities
```

---

## Step 2: Create Python Virtual Environment

```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Your prompt should now show (venv) prefix
```

---

## Step 3: Install Dependencies

```bash
pip install pyyaml python-dotenv
```

**Required packages:**
- `pyyaml` - For configuration file parsing
- `python-dotenv` - For environment variable management

---

## Step 4: Create Configuration Files

### 4.1 Create Environment Variables File

```bash
# Copy the example file
cp .env.example .env

# Set restrictive permissions (important for security!)
chmod 600 .env
```

**Edit `.env` and fill in your passwords:**

```bash
# Use your favorite editor
vim .env
# or
nano .env
```

Replace all `your_*_password_here` placeholders with actual passwords.

**Security tips:**
- Use strong, unique passwords for each variable
- Use a password manager to generate random passwords
- Never commit .env to git (already in .gitignore)

### 4.2 Create Instance Configuration File

```bash
# Copy the example file
cp config/joget_instances_config.yaml.example config/joget_instances_config.yaml
```

**Edit `config/joget_instances_config.yaml` with your settings:**

```bash
vim config/joget_instances_config.yaml
```

**What to customize:**

1. **MySQL instances section** - Update paths if your MySQL is installed elsewhere:
   ```yaml
   mysql_instances:
     mysql1:
       path: /usr/local/mysql  # Update if different
   ```

2. **Joget instances section** - Update for your organizations:
   ```yaml
   joget_instance_1:
     directory: /path/to/your/joget-enterprise-linux-9.0.0  # Your actual path
     environment: your_organization_name  # Your organization identifier
   ```

3. **Ports** - Ensure each instance has unique ports:
   - HTTP port (e.g., 8080, 8081, 8082...)
   - Shutdown port (e.g., 8005, 8006, 8007...)
   - AJP port (e.g., 8009, 8010, 8011...)
   - Glowroot port (e.g., 4000, 4001, 4002...)

4. **Password variables** - Match the variables you defined in `.env`:
   ```yaml
   password: ${JOGET_YOUR_INSTANCE_PASSWORD}
   ```

---

## Step 5: Verify Configuration

```bash
# Activate venv if not already active
source venv/bin/activate

# Validate configuration syntax
python3 scripts/joget_instance_manager.py --validate
```

This checks for YAML syntax errors and reports any issues.

---

## Step 6: Check MySQL Infrastructure

```bash
# Scan your MySQL installations
python3 scripts/mysql_inventory.py
```

This shows:
- Installed MySQL instances and their locations
- Running processes
- Port availability
- Configuration details

**If you need to install additional MySQL instances:**
```bash
python3 scripts/mysql_setup_generator.py
# Follow the generated instructions
```

---

## Step 7: Set Up Your First Joget Instance

### 7.1 Prepare Joget Binaries

```bash
# Extract Joget to your desired location
# Example:
tar -xzf joget-enterprise-linux-9.0.0.tar.gz
mv joget-enterprise-linux-9.0.0 /path/to/your/joget-enterprise-linux-9.0.0
```

### 7.2 Run Complete Setup

```bash
# Activate venv
source venv/bin/activate

# Run complete setup for your instance
python3 scripts/joget_instance_manager.py --setup joget_instance_1
```

**What this does automatically:**
1. ✅ Configures Tomcat ports
2. ✅ Configures Glowroot APM
3. ✅ Creates MySQL database
4. ✅ Creates database user
5. ✅ Configures Joget datasource files
6. ✅ Imports SQL schema (114 tables)
7. ✅ Creates admin user and roles
8. ✅ Verifies everything

### 7.3 Start Joget

```bash
cd /path/to/your/joget-enterprise-linux-9.0.0
./joget.sh start
```

### 7.4 Access Joget

Open your browser and navigate to:
- URL: `http://localhost:8080/jw` (or your configured port)
- Login: `admin` / `admin`

---

## Step 8: Adding More Instances

For each additional organization:

1. **Copy Joget binaries to a new directory**
   ```bash
   cp -r joget-enterprise-linux-9.0.0 joget-enterprise-linux-9.0.0-2
   ```

2. **Add instance configuration** to `config/joget_instances_config.yaml`
   ```yaml
   joget_instance_2:
     directory: /path/to/joget-enterprise-linux-9.0.0-2
     # ... configure with unique ports, etc.
   ```

3. **Add password** to `.env`
   ```bash
   JOGET_INSTANCE2_PASSWORD=secure_password
   ```

4. **Run setup**
   ```bash
   python3 scripts/joget_instance_manager.py --setup joget_instance_2
   ```

5. **Start the instance**
   ```bash
   cd /path/to/joget-enterprise-linux-9.0.0-2
   ./joget.sh start
   ```

---

## Troubleshooting

### Issue: "ModuleNotFoundError: No module named 'yaml'"

**Solution:** Install dependencies:
```bash
source venv/bin/activate
pip install pyyaml python-dotenv
```

### Issue: "Configuration file not found"

**Solution:** Make sure you created the config file:
```bash
cp config/joget_instances_config.yaml.example config/joget_instances_config.yaml
```

### Issue: "Environment variable not set"

**Solution:** Make sure you created .env and added the password:
```bash
cp .env.example .env
vim .env  # Add the missing password
```

### Issue: "Permission denied" when accessing MySQL

**Solution:** Check MySQL root password in .env is correct.

### Issue: Port already in use

**Solution:** Check if another instance is using that port:
```bash
lsof -i :8080  # Check specific port
```

Update configuration with a different port if needed.

---

## Verification

After setup, verify everything is working:

```bash
# List all configured instances
python3 scripts/joget_instance_manager.py --list

# Verify specific instance
python3 scripts/joget_instance_manager.py --verify joget_instance_1
```

---

## Daily Usage

Once set up, your typical workflow is:

```bash
# Activate venv
source venv/bin/activate

# Check infrastructure
python3 scripts/mysql_inventory.py

# Set up new organization
python3 scripts/joget_instance_manager.py --setup joget_instance_N

# Verify configuration
python3 scripts/joget_instance_manager.py --verify joget_instance_N
```

---

## Security Checklist

Before using in production or committing to git:

- [ ] `.env` file exists and contains your passwords
- [ ] `.env` file has restrictive permissions (`chmod 600 .env`)
- [ ] `.env` is in .gitignore (already done)
- [ ] `config/joget_instances_config.yaml` is in .gitignore (already done)
- [ ] You're using strong, unique passwords
- [ ] You've customized the configuration for your environment
- [ ] You understand what each utility does

---

## Getting Help

- **Quick Reference:** See `QUICK_REFERENCE.txt` for command cheat sheet
- **Full Documentation:** See `README.md` for comprehensive guide
- **Technical Details:** See `CLAUDE.md` for development information

---

## Next Steps

1. Read `README.md` for detailed documentation
2. Review `QUICK_REFERENCE.txt` for daily command usage
3. Customize `config/joget_instances_config.yaml` for your organizations
4. Set up additional instances as needed
5. Develop your Joget applications!

---

## Support

If you encounter issues:
1. Check logs in `/tmp/joget_instance_logs/`
2. Run with `--dry-run` to test without making changes
3. Validate configuration with `--validate` flag
4. Review troubleshooting section in `README.md`
