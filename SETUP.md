# First-Time Setup Guide

Complete setup instructions for getting the Joget Instance Manager running on your machine.

## Prerequisites

Before you begin, ensure you have:

- macOS operating system
- Python 3.x installed (`python3 --version`)
- Java 17+ installed (`java -version`)
- At least one MySQL server instance running
- Joget workflow binaries downloaded
- Git installed (for cloning the repository)

---

## Step 1: Clone the Repository

```bash
git clone https://github.com/yourusername/joget-instance-manager.git
cd joget-instance-manager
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
pip install pyyaml python-dotenv requests
```

**Required packages:**
- `pyyaml` - For configuration file parsing
- `python-dotenv` - For environment variable management
- `requests` - For health checks and API calls

---

## Step 4: Create Configuration Files

### 4.1 Create Environment Variables File

Create a `.env` file in the project root:

```bash
# Set restrictive permissions (important for security!)
touch .env
chmod 600 .env
```

**Edit `.env` and add your passwords:**

```bash
# MySQL root passwords (for database creation)
MYSQL1_ROOT_PASSWORD=your_root_password
MYSQL4_ROOT_PASSWORD=your_root_password

# Joget database user passwords (for app connection)
JOGET_PROD_PASSWORD=your_db_password
JOGET_CLIENT_ALPHA_PASSWORD=your_db_password

# Joget web admin passwords (for REST API)
JDX1_PASSWORD=admin
JDX4_PASSWORD=admin
```

**Security tips:**
- Use strong, unique passwords for each variable
- Never commit `.env` to git (already in `.gitignore`)

### 4.2 Instance Configuration File

The instance configuration lives at `~/.joget/instances.yaml`. This is the **single source of truth** shared across tools.

```bash
# Create the directory if needed
mkdir -p ~/.joget

# Edit the configuration
vim ~/.joget/instances.yaml
```

**What to customize:**

1. **MySQL instances section** - Update paths for your MySQL installations:
   ```yaml
   mysql_instances:
     mysql1:
       path: /usr/local/mysql
       port: 3306
       socket: /tmp/mysql.sock
       host: localhost
       root_password_env: MYSQL1_ROOT_PASSWORD
   ```

2. **Joget instances section** - Define your instances:
   ```yaml
   instances:
     jdx1:
       name: jdx1
       enabled: true
       installation_path: /path/to/joget-enterprise-linux-9.0.0
       version: "9.0.0"
       environment: production
       database:
         name: jwdb
         mysql_instance: mysql1
         user: joget_prod
         password_env: JOGET_PROD_PASSWORD
       tomcat:
         http_port: 8080
         shutdown_port: 8005
         ajp_port: 8009
       glowroot:
         enabled: true
         port: 4000
       credentials:
         username: admin
         password_env: JDX1_PASSWORD
   ```

3. **Ports** - Ensure each instance has unique ports:
   - HTTP port (e.g., 8080, 8084, 8085...)
   - Shutdown port (e.g., 8005, 8014, 8015...)
   - AJP port (e.g., 8009, 8024, 8025...)
   - Glowroot port (e.g., 4000, 4014, 4015...)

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

## Step 6: Set Up Your First Joget Instance

### 6.1 Prepare Joget Binaries

```bash
# Extract Joget to your desired location
tar -xzf joget-enterprise-linux-9.0.0.tar.gz
mv joget-enterprise-linux-9.0.0 /path/to/your/joget-enterprise-linux-9.0.0
```

### 6.2 Run Complete Setup

```bash
# Activate venv
source venv/bin/activate

# Run complete setup for your instance
python3 scripts/joget_instance_manager.py --setup jdx1
```

**What this does automatically:**
1. Configures Tomcat ports
2. Configures Glowroot APM
3. Creates MySQL database
4. Creates database user
5. Configures Joget datasource files
6. Imports SQL schema (114 tables)
7. Creates admin user and roles
8. Verifies everything

### 6.3 Verify `tomcat.sh` JVM Flags

Before first startup, ensure `tomcat.sh` in the instance root has the required JVM flags for Joget 9.x:

```bash
export JAVA_OPTS="-Xmx768M -Dwflow.ignite=true -Dwflow.asyncRequestTimeout=5000 --add-opens=java.base/java.nio=ALL-UNNAMED -Dfile.encoding=UTF-8 -Dwflow.home=./wflow/ -javaagent:./wflow/wflow-cluster.jar -javaagent:./wflow/aspectjweaver-1.9.22.jar -javaagent:./wflow/glowroot/glowroot.jar"
```

**Critical flags** (without these, the instance will fail to start):
- `-Dwflow.ignite=true` — Enables Ignite cache manager
- `-Dwflow.asyncRequestTimeout=5000` — Async request timeout
- `--add-opens=java.base/java.nio=ALL-UNNAMED` — Required for Ignite on Java 17+

**Note:** Fresh Joget downloads may ship without `-Dwflow.ignite=true` and `-Dwflow.asyncRequestTimeout=5000`. Always verify before first startup.

### 6.4 Start Joget

```bash
cd /path/to/your/joget-enterprise-linux-9.0.0
./tomcat.sh start
```

### 6.5 Access Joget

Open your browser and navigate to:
- URL: `http://localhost:8080/jw` (or your configured port)
- Login: `admin` / `admin`

---

## Step 7: Adding More Instances

For each additional organization:

1. **Copy Joget binaries to a new directory**
   ```bash
   cp -r joget-enterprise-linux-9.0.0 joget-enterprise-linux-9.0.0-2
   ```

2. **Add instance configuration** to `~/.joget/instances.yaml`
   ```yaml
   instances:
     jdx2:
       name: jdx2
       enabled: true
       installation_path: /path/to/joget-enterprise-linux-9.0.0-2
       # ... configure with unique ports, database, etc.
   ```

3. **Add passwords** to `.env`
   ```bash
   JOGET_STAGING_PASSWORD=secure_password
   JDX2_PASSWORD=admin
   ```

4. **Run setup**
   ```bash
   python3 scripts/joget_instance_manager.py --setup jdx2
   ```

5. **Verify `tomcat.sh`** has all required JVM flags (see Step 6.3)

6. **Start the instance**
   ```bash
   cd /path/to/joget-enterprise-linux-9.0.0-2
   ./tomcat.sh start
   ```

---

## Troubleshooting

### Issue: "ModuleNotFoundError: No module named 'yaml'"

**Solution:** Install dependencies:
```bash
source venv/bin/activate
pip install pyyaml python-dotenv requests
```

### Issue: "Environment variable not set"

**Solution:** Add the missing password to `.env`:
```bash
vim .env  # Add the missing password
```

### Issue: "Permission denied" when accessing MySQL

**Solution:** Check MySQL root password in `.env` is correct.

### Issue: Port already in use

**Solution:** Check if another instance is using that port:
```bash
lsof -i :8080  # Check specific port
```

Update `~/.joget/instances.yaml` with a different port if needed.

### Issue: Instance starts but WebApplicationContext fails

**Symptom:** `cacheManager is null` or `LicenseListener.waitForDataSource` looping in catalina.out.

**Solution:** Missing JVM flags in `tomcat.sh`. See Step 6.3.

---

## Verification

After setup, verify everything is working:

```bash
# List all configured instances
python3 scripts/joget_instance_manager.py --list

# Verify specific instance
python3 scripts/joget_instance_manager.py --verify jdx1

# Health check (instance must be running)
python3 scripts/health_check.py --instance jdx1
```

---

## Daily Usage

Once set up, your typical workflow is:

```bash
# Activate venv
source venv/bin/activate

# Set up new organization
python3 scripts/joget_instance_manager.py --setup jdxN

# Reset instance for clean deployment
python3 scripts/joget_instance_manager.py --reset jdxN

# Verify configuration
python3 scripts/joget_instance_manager.py --verify jdxN
```

---

## Security Checklist

Before using in production or committing to git:

- [ ] `.env` file exists and contains your passwords
- [ ] `.env` file has restrictive permissions (`chmod 600 .env`)
- [ ] `.env` is in `.gitignore` (already done)
- [ ] You're using strong, unique passwords
- [ ] You've customized `~/.joget/instances.yaml` for your environment
- [ ] Each instance's `tomcat.sh` has the required JVM flags

---

## Getting Help

- **Quick Reference:** See [QUICK_REFERENCE.md](QUICK_REFERENCE.md) for command cheat sheet
- **Full Documentation:** See [README.md](README.md) for comprehensive guide
- **Technical Details:** See [CLAUDE.md](CLAUDE.md) for development information