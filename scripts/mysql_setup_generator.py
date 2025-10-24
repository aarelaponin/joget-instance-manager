#!/usr/bin/env python3
"""
MySQL Multi-Instance Installation Script Generator
Generates commands and configuration files for setting up multiple MySQL instances
"""

import os
import json


def generate_mysql_config(instance_num, port, base_path='/usr/local'):
    """Generate MySQL configuration file content"""
    config = f"""[mysqld]
# Basic Settings
port = {port}
socket = /tmp/mysql{instance_num}.sock
basedir = {base_path}/mysql{instance_num}
datadir = {base_path}/mysql{instance_num}/data
tmpdir = {base_path}/mysql{instance_num}/tmp

# Character Set
character-set-server = utf8mb4
collation-server = utf8mb4_unicode_ci

# Connection Settings
max_connections = 200
max_connect_errors = 10000

# Buffer Settings
innodb_buffer_pool_size = 256M
innodb_log_file_size = 64M
innodb_log_buffer_size = 8M

# Log Settings
log_error = {base_path}/mysql{instance_num}/mysql-error.log
slow_query_log = 1
slow_query_log_file = {base_path}/mysql{instance_num}/mysql-slow.log
long_query_time = 2

# Binary Log (for replication/backup)
server-id = {instance_num}
log_bin = {base_path}/mysql{instance_num}/mysql-bin
binlog_format = ROW
expire_logs_days = 7

# InnoDB Settings
innodb_file_per_table = 1
innodb_flush_log_at_trx_commit = 2
innodb_flush_method = O_DIRECT

# Security
local_infile = 0

[client]
port = {port}
socket = /tmp/mysql{instance_num}.sock

[mysql]
default-character-set = utf8mb4
"""
    return config


def generate_installation_script(start_instance, num_instances, mysql_version="8.0.39", base_path='/usr/local'):
    """Generate bash script for installing multiple MySQL instances"""

    script = """#!/bin/bash
# MySQL Multi-Instance Installation Script
# This script will install {num} MySQL instances
# Generated for instances {start} through {end}

set -e  # Exit on error

# Colors for output
RED='\\033[0;31m'
GREEN='\\033[0;32m'
YELLOW='\\033[1;33m'
NC='\\033[0m' # No Color

echo "=========================================="
echo "MySQL Multi-Instance Installation Script"
echo "=========================================="
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo "${{RED}}Please run with sudo${{NC}}"
    exit 1
fi

# MySQL version
MYSQL_VERSION="{version}"
MYSQL_PACKAGE="mysql-${{MYSQL_VERSION}}-macos14-arm64"

# Check if MySQL package exists
if [ ! -f "${{MYSQL_PACKAGE}}.tar.gz" ]; then
    echo "${{YELLOW}}MySQL package not found. Please download it from:${{NC}}"
    echo "https://dev.mysql.com/downloads/mysql/"
    echo "Looking for: ${{MYSQL_PACKAGE}}.tar.gz"
    echo ""
    read -p "Press enter if you have downloaded it to the current directory..."
fi

""".format(
        num=num_instances,
        start=start_instance,
        end=start_instance + num_instances - 1,
        version=mysql_version
    )

    # Add installation commands for each instance
    for i in range(num_instances):
        instance_num = start_instance + i
        port = 3306 + instance_num - 1

        script += f"""
# ========================================
# Installing MySQL Instance {instance_num}
# ========================================
echo "${{GREEN}}Installing MySQL instance {instance_num} on port {port}...${{NC}}"

INSTANCE_PATH="{base_path}/mysql{instance_num}"

# Create instance directory
if [ -d "$INSTANCE_PATH" ]; then
    echo "${{YELLOW}}Warning: $INSTANCE_PATH already exists. Skipping...${{NC}}"
else
    # Extract MySQL
    echo "Extracting MySQL to $INSTANCE_PATH..."
    tar -xzf ${{MYSQL_PACKAGE}}.tar.gz
    mv ${{MYSQL_PACKAGE}} $INSTANCE_PATH

    # Create necessary directories
    mkdir -p $INSTANCE_PATH/data
    mkdir -p $INSTANCE_PATH/tmp
    mkdir -p $INSTANCE_PATH/logs

    # Set permissions
    chown -R _mysql:_mysql $INSTANCE_PATH
    chmod 750 $INSTANCE_PATH/data

    # Create configuration file (will be created by Python script)
    # You should create my.cnf before running this

    if [ ! -f "$INSTANCE_PATH/my.cnf" ]; then
        echo "${{RED}}Error: $INSTANCE_PATH/my.cnf not found!${{NC}}"
        echo "Please create configuration file first"
        exit 1
    fi

    # Initialize MySQL data directory
    echo "Initializing MySQL data directory..."
    $INSTANCE_PATH/bin/mysqld --defaults-file=$INSTANCE_PATH/my.cnf \\
        --initialize-insecure \\
        --user=_mysql \\
        --basedir=$INSTANCE_PATH \\
        --datadir=$INSTANCE_PATH/data

    # Create startup script
    cat > $INSTANCE_PATH/start.sh << 'EOF'
#!/bin/bash
sudo sh -c '{base_path}/mysql{instance_num}/bin/mysqld_safe --defaults-file={base_path}/mysql{instance_num}/my.cnf > {base_path}/mysql{instance_num}/mysql.log 2>&1 &'
echo "MySQL instance {instance_num} starting on port {port}..."
sleep 2
ps aux | grep mysql{instance_num} | grep -v grep
EOF

    chmod +x $INSTANCE_PATH/start.sh

    # Create stop script
    cat > $INSTANCE_PATH/stop.sh << 'EOF'
#!/bin/bash
PID_FILE="{base_path}/mysql{instance_num}/data/$(hostname).pid"
if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    echo "Stopping MySQL instance {instance_num} (PID: $PID)..."
    sudo kill $PID
    sleep 2
    if ps -p $PID > /dev/null; then
        echo "Force killing..."
        sudo kill -9 $PID
    fi
    echo "MySQL instance {instance_num} stopped"
else
    echo "PID file not found. Searching for process..."
    sudo pkill -f "mysql{instance_num}"
fi
EOF

    chmod +x $INSTANCE_PATH/stop.sh

    # Create status script
    cat > $INSTANCE_PATH/status.sh << 'EOF'
#!/bin/bash
echo "Checking MySQL instance {instance_num} status..."
ps aux | grep mysql{instance_num} | grep -v grep
echo ""
echo "Checking port {port}:"
lsof -i :{port} || echo "Port {port} is not in use"
EOF

    chmod +x $INSTANCE_PATH/status.sh

    # Create connect script
    cat > $INSTANCE_PATH/connect.sh << 'EOF'
#!/bin/bash
{base_path}/mysql{instance_num}/bin/mysql -S /tmp/mysql{instance_num}.sock -u root -p
EOF

    chmod +x $INSTANCE_PATH/connect.sh

    echo "${{GREEN}}MySQL instance {instance_num} installed successfully!${{NC}}"
    echo "Installation path: $INSTANCE_PATH"
    echo "Port: {port}"
    echo "Socket: /tmp/mysql{instance_num}.sock"
    echo ""
    echo "To start: $INSTANCE_PATH/start.sh"
    echo "To stop:  $INSTANCE_PATH/stop.sh"
    echo "To connect: $INSTANCE_PATH/connect.sh (password is empty initially)"
    echo ""
fi

"""

    script += """
echo ""
echo "${{GREEN}}========================================${{NC}}"
echo "${{GREEN}}All MySQL instances installed!${{NC}}"
echo "${{GREEN}}========================================${{NC}}"
echo ""
echo "Next steps:"
echo "1. Start each instance using the start.sh script"
echo "2. Connect and set root password:"
echo "   mysql -S /tmp/mysqlN.sock -u root"
echo "   ALTER USER 'root'@'localhost' IDENTIFIED BY 'your_password';"
echo ""
echo "Installed instances:"
"""

    for i in range(num_instances):
        instance_num = start_instance + i
        port = 3306 + instance_num - 1
        script += f"""echo "  • Instance {instance_num}: Port {port}, Socket /tmp/mysql{instance_num}.sock"
"""

    return script


def main():
    print("\n" + "=" * 80)
    print("MySQL Multi-Instance Setup Generator")
    print("=" * 80 + "\n")

    # Load inventory if exists
    if os.path.exists('/home/claude/mysql_inventory.json'):
        with open('/home/claude/mysql_inventory.json', 'r') as f:
            inventory = json.load(f)
        existing_count = len(inventory['installations'])
        print(f"Found {existing_count} existing MySQL installation(s)\n")
    else:
        print("No inventory found. Run mysql_inventory.py first.")
        print("Assuming you have 3 existing installations...\n")
        existing_count = 3

    start_instance = existing_count + 1
    num_new_instances = 3

    print(f"Generating setup for MySQL instances {start_instance} through {start_instance + num_new_instances - 1}\n")

    # Generate configuration files
    base_path = '/usr/local'
    for i in range(num_new_instances):
        instance_num = start_instance + i
        port = 3306 + instance_num - 1

        config = generate_mysql_config(instance_num, port, base_path)
        filename = f'/home/claude/my{instance_num}.cnf'

        with open(filename, 'w') as f:
            f.write(config)

        print(f"✅ Generated config: {filename} (Port: {port})")

    # Generate installation script
    install_script = generate_installation_script(start_instance, num_new_instances, base_path=base_path)
    install_script_path = '/home/claude/install_mysql_instances.sh'

    with open(install_script_path, 'w') as f:
        f.write(install_script)

    os.chmod(install_script_path, 0o755)

    print(f"\n✅ Generated installation script: {install_script_path}")

    # Generate quick reference
    reference = f"""
{'=' * 80}
QUICK REFERENCE - MySQL Multi-Instance Setup
{'=' * 80}

EXISTING INSTALLATIONS: {existing_count}
NEW INSTALLATIONS: {num_new_instances}

"""

    for i in range(num_new_instances):
        instance_num = start_instance + i
        port = 3306 + instance_num - 1
        reference += f"""
Instance #{instance_num}:
  Path:       {base_path}/mysql{instance_num}
  Config:     {base_path}/mysql{instance_num}/my.cnf
  Data Dir:   {base_path}/mysql{instance_num}/data
  Port:       {port}
  Socket:     /tmp/mysql{instance_num}.sock

  Start:      {base_path}/mysql{instance_num}/start.sh
  Stop:       {base_path}/mysql{instance_num}/stop.sh
  Status:     {base_path}/mysql{instance_num}/status.sh
  Connect:    {base_path}/mysql{instance_num}/connect.sh

"""

    reference += f"""
{'=' * 80}
INSTALLATION STEPS:
{'=' * 80}

1. Copy the generated config files to their destinations:
"""

    for i in range(num_new_instances):
        instance_num = start_instance + i
        reference += f"   sudo cp /home/claude/my{instance_num}.cnf {base_path}/mysql{instance_num}/my.cnf\n"

    reference += f"""
2. Download MySQL from: https://dev.mysql.com/downloads/mysql/
   (Get the macOS ARM64 tar.gz package)

3. Run the installation script:
   sudo ./install_mysql_instances.sh

4. Start each instance and set passwords

{'=' * 80}
"""

    with open('/home/claude/mysql_setup_reference.txt', 'w') as f:
        f.write(reference)

    print(reference)

    print("✅ All files generated successfully!")
    print("\nGenerated files:")
    print("  • Configuration files: my4.cnf, my5.cnf, my6.cnf")
    print("  • Installation script: install_mysql_instances.sh")
    print("  • Quick reference: mysql_setup_reference.txt")


if __name__ == "__main__":
    main()