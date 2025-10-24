#!/usr/bin/env python3
"""
MySQL Installation Scanner for macOS
Scans the system for MySQL installations, running instances, and configurations
"""

import os
import subprocess
import json
from pathlib import Path
import re
from datetime import datetime


class MySQLInventory:
    def __init__(self):
        self.installations = []
        self.running_processes = []
        self.config_files = []
        self.log_entries = []

    def log(self, message):
        """Log message to both console and log file"""
        # Print to console with emojis
        print(message)

        # Remove emojis for clean log file
        # Simple emoji removal - removes common emoji characters
        clean_message = message.encode('ascii', 'ignore').decode('ascii')

        # Add timestamp and store
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_entry = f"[{timestamp}] {clean_message}"
        self.log_entries.append(log_entry)

    def save_logs(self):
        """Save logs to file"""
        log_dir = '/tmp/mysql_inventory_logs'
        os.makedirs(log_dir, exist_ok=True)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = os.path.join(log_dir, f'mysql_inventory_{timestamp}.log')

        with open(log_file, 'w') as f:
            f.write('\n'.join(self.log_entries))

        print(f"\n💾 Logs saved to: {log_file}")

    def find_mysql_installations(self):
        """Find MySQL installations in common locations"""
        self.log("🔍 Scanning for MySQL installations...\n")

        # Common MySQL installation paths on macOS
        search_paths = [
            '/usr/local/mysql',
            '/usr/local/mysql1',
            '/usr/local/mysql2',
            '/usr/local/mysql3',
            '/usr/local/mysql4',
            '/usr/local/mysql5',
            '/usr/local/mysql6',
            '/opt/homebrew/opt/mysql*',
            '/usr/local/Cellar/mysql*',
        ]

        for path_pattern in search_paths:
            if '*' in path_pattern:
                # Handle wildcards
                parent = os.path.dirname(path_pattern)
                if os.path.exists(parent):
                    pattern = os.path.basename(path_pattern)
                    for item in os.listdir(parent):
                        if item.startswith(pattern.replace('*', '')):
                            full_path = os.path.join(parent, item)
                            if os.path.isdir(full_path):
                                self._analyze_installation(full_path)
            else:
                if os.path.exists(path_pattern):
                    self._analyze_installation(path_pattern)

    def _analyze_installation(self, path):
        """Analyze a MySQL installation directory"""
        installation = {
            'path': path,
            'name': os.path.basename(path),
            'mysqld': None,
            'config_file': None,
            'data_dir': None,
            'port': None,
            'socket': None
        }

        # Look for mysqld binary
        mysqld_paths = [
            os.path.join(path, 'bin', 'mysqld'),
            os.path.join(path, 'libexec', 'mysqld'),
            os.path.join(path, 'sbin', 'mysqld')
        ]

        for mysqld_path in mysqld_paths:
            if os.path.exists(mysqld_path):
                installation['mysqld'] = mysqld_path
                break

        # Look for configuration files
        config_paths = [
            os.path.join(path, 'my.cnf'),
            os.path.join(path, 'etc', 'my.cnf'),
            f'/etc/my{path[-1] if path[-1].isdigit() else ""}.cnf'
        ]

        for config_path in config_paths:
            if os.path.exists(config_path):
                installation['config_file'] = config_path
                # Try to parse config for port and datadir
                config_info = self._parse_config(config_path)
                installation.update(config_info)
                break

        # Look for data directory
        data_paths = [
            os.path.join(path, 'data'),
            os.path.join(path, 'var'),
            f'/usr/local/mysql{path[-1] if path[-1].isdigit() else ""}/data'
        ]

        for data_path in data_paths:
            if os.path.exists(data_path) and os.path.isdir(data_path):
                installation['data_dir'] = data_path
                break

        if installation['mysqld']:
            self.installations.append(installation)

    def _parse_config(self, config_file):
        """Parse MySQL configuration file to extract key settings"""
        config_info = {}
        try:
            with open(config_file, 'r') as f:
                content = f.read()

                # Extract port
                port_match = re.search(r'port\s*=\s*(\d+)', content)
                if port_match:
                    config_info['port'] = port_match.group(1)

                # Extract datadir
                datadir_match = re.search(r'datadir\s*=\s*([^\s\n]+)', content)
                if datadir_match:
                    config_info['data_dir'] = datadir_match.group(1)

                # Extract socket
                socket_match = re.search(r'socket\s*=\s*([^\s\n]+)', content)
                if socket_match:
                    config_info['socket'] = socket_match.group(1)
        except Exception as e:
            self.log(f"⚠️  Warning: Could not parse {config_file}: {e}")

        return config_info

    def find_running_processes(self):
        """Find running MySQL processes"""
        self.log("🔍 Checking for running MySQL processes...\n")

        try:
            # Use ps to find mysqld processes
            result = subprocess.run(
                ['ps', 'aux'],
                capture_output=True,
                text=True
            )

            for line in result.stdout.split('\n'):
                if 'mysqld' in line and 'grep' not in line:
                    self.running_processes.append(line.strip())

                    # Try to extract port from command line
                    port_match = re.search(r'--port[=\s]+(\d+)', line)
                    if port_match:
                        port = port_match.group(1)
                        self.log(f"✅ Found running MySQL on port {port}")
        except Exception as e:
            self.log(f"⚠️  Warning: Could not check running processes: {e}")

    def check_ports_in_use(self):
        """Check which ports are being used by MySQL"""
        self.log("\n🔍 Checking MySQL ports in use...\n")

        common_ports = [3306, 3307, 3308, 3309, 3310, 3311]
        ports_in_use = []

        try:
            # Use netstat to check for listening ports (works without sudo)
            result = subprocess.run(
                ['netstat', '-an'],
                capture_output=True,
                text=True,
                timeout=5
            )

            # Parse netstat output for LISTEN state on each port
            for port in common_ports:
                # Check for port in LISTEN state (works for both tcp4 and tcp46)
                # Example: "tcp46      0      0  *.3306                 *.*                    LISTEN"
                port_patterns = [
                    f'*.{port} ',  # macOS/BSD format: *.3306
                    f':{port} ',   # Alternative format: :3306
                    f'.{port} '    # Additional format
                ]

                port_in_use = False
                for line in result.stdout.split('\n'):
                    if 'LISTEN' in line:
                        for pattern in port_patterns:
                            if pattern in line:
                                port_in_use = True
                                break
                    if port_in_use:
                        break

                if port_in_use:
                    ports_in_use.append(port)
                    self.log(f"✅ Port {port}: IN USE")
                else:
                    self.log(f"⚪ Port {port}: Available")

        except Exception as e:
            self.log(f"⚠️  Warning: Could not check ports: {e}")
            # Fallback: mark all ports as unknown
            for port in common_ports:
                self.log(f"⚪ Port {port}: Available (unable to check)")

        return ports_in_use

    def generate_report(self):
        """Generate a comprehensive report"""
        self.log("\n" + "=" * 80)
        self.log("📊 MYSQL INSTALLATION REPORT")
        self.log("=" * 80 + "\n")

        self.log(f"Found {len(self.installations)} MySQL installation(s)\n")

        for idx, install in enumerate(self.installations, 1):
            self.log(f"{'─' * 80}")
            self.log(f"Installation #{idx}: {install['name']}")
            self.log(f"{'─' * 80}")
            self.log(f"📁 Installation Path: {install['path']}")
            self.log(f"⚙️  mysqld Binary:     {install['mysqld'] or 'NOT FOUND'}")
            self.log(f"📄 Config File:       {install['config_file'] or 'NOT FOUND'}")
            self.log(f"💾 Data Directory:    {install['data_dir'] or 'NOT FOUND'}")
            self.log(f"🔌 Port:              {install['port'] or 'NOT SPECIFIED'}")
            self.log(f"🔗 Socket:            {install['socket'] or 'NOT SPECIFIED'}")
            self.log("")

        if self.running_processes:
            self.log(f"\n{'=' * 80}")
            self.log(f"🟢 RUNNING MySQL PROCESSES ({len(self.running_processes)})")
            self.log(f"{'=' * 80}\n")
            for proc in self.running_processes:
                self.log(proc)
        else:
            self.log("\n⚪ No running MySQL processes found")

        ports_in_use = self.check_ports_in_use()

        self.log(f"\n{'=' * 80}")
        self.log("📋 RECOMMENDATIONS FOR NEW INSTALLATIONS")
        self.log(f"{'=' * 80}\n")

        existing_count = len(self.installations)
        next_numbers = list(range(existing_count + 1, existing_count + 4))

        self.log(f"You currently have {existing_count} MySQL installation(s).")
        self.log(f"For 3 new installations, you can use:\n")

        available_ports = [p for p in [3306, 3307, 3308, 3309, 3310, 3311] if p not in ports_in_use]

        for i, num in enumerate(next_numbers):
            suggested_port = available_ports[i] if i < len(available_ports) else 3306 + existing_count + i
            self.log(f"  • MySQL Instance #{num}:")
            self.log(f"    - Installation: /usr/local/mysql{num}")
            self.log(f"    - Config:       /usr/local/mysql{num}/my.cnf")
            self.log(f"    - Data Dir:     /usr/local/mysql{num}/data")
            self.log(f"    - Port:         {suggested_port}")
            self.log(f"    - Socket:       /tmp/mysql{num}.sock")
            self.log("")

        return {
            'installations': self.installations,
            'running_processes': len(self.running_processes),
            'ports_in_use': ports_in_use
        }

    def save_report_json(self, filename='mysql_inventory.json'):
        """Save the report as JSON"""
        report_data = {
            'installations': self.installations,
            'running_process_count': len(self.running_processes),
            'running_processes': self.running_processes
        }

        with open(filename, 'w') as f:
            json.dump(report_data, f, indent=2)

        self.log(f"\n💾 Report saved to: {filename}")


def main():
    print("\n" + "=" * 80)
    print("MySQL Installation Inventory Scanner")
    print("=" * 80 + "\n")

    inventory = MySQLInventory()
    inventory.find_mysql_installations()
    inventory.find_running_processes()
    report = inventory.generate_report()

    # Save to JSON
    inventory.save_report_json('mysql_inventory.json')

    # Save logs
    inventory.save_logs()

    print("\n✅ Scan complete!")
    print("\nNext steps:")
    print("1. Review the report above")
    print("2. Use the recommended paths and ports for your new installations")
    print("3. I can help you create installation scripts for the 3 new MySQL instances")


if __name__ == "__main__":
    main()