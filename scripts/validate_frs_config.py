#!/usr/bin/env python3
"""
Joget Config Validator

Validates ~/.joget/instances.yaml for consistency, port conflicts, and completeness.
"""

import yaml
import sys
from pathlib import Path
from typing import Dict, List


class Colors:
    """ANSI color codes"""
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    RED = '\033[0;31m'
    CYAN = '\033[0;36m'
    NC = '\033[0m'
    BOLD = '\033[1m'


class JogetConfigValidator:
    """Validates ~/.joget/instances.yaml configuration"""

    def __init__(self, config_path: str = None):
        if config_path is None:
            config_path = str(Path.home() / '.joget' / 'instances.yaml')
        self.config_path = config_path
        self.issues: List[str] = []
        self.warnings: List[str] = []

    def load_config(self) -> Dict:
        """Load configuration file"""
        try:
            with open(self.config_path, 'r') as f:
                config = yaml.safe_load(f) or {}
            return config
        except FileNotFoundError:
            print(f"{Colors.RED}ERROR: Config not found: {self.config_path}{Colors.NC}")
            print(f"{Colors.CYAN}Expected location: ~/.joget/instances.yaml{Colors.NC}")
            sys.exit(1)
        except yaml.YAMLError as e:
            print(f"{Colors.RED}ERROR: Invalid YAML in config: {e}{Colors.NC}")
            sys.exit(1)

    def validate(self) -> bool:
        """Run all validation checks"""
        config = self.load_config()

        instances = config.get('instances', {})
        mysql_instances = config.get('mysql_instances', {})

        print(f"\n{Colors.BOLD}{'='*80}{Colors.NC}")
        print(f"{Colors.BOLD}Joget Configuration Validation{Colors.NC}")
        print(f"{Colors.BOLD}{'='*80}{Colors.NC}\n")

        print(f"Config file: {self.config_path}")
        print(f"Joget instances: {len(instances)}")
        print(f"MySQL instances: {len(mysql_instances)}\n")

        if not instances:
            self.issues.append("No instances defined in configuration")
            self.print_results()
            return False

        # Track port usage for conflict detection
        http_ports = {}
        shutdown_ports = {}
        ajp_ports = {}
        glowroot_ports = {}
        mysql_ports = {}

        # Check each instance
        enabled_instances = {name: config for name, config in instances.items()
                           if config.get('enabled', True)}

        print(f"{Colors.CYAN}Checking {len(enabled_instances)} enabled instance(s)...{Colors.NC}\n")

        for instance_name, instance_config in enabled_instances.items():
            self.validate_instance(instance_name, instance_config, mysql_instances,
                                 http_ports, shutdown_ports, ajp_ports, glowroot_ports)

        # Check MySQL port conflicts
        for mysql_name, mysql_config in mysql_instances.items():
            port = mysql_config.get('port')
            if port in mysql_ports:
                self.issues.append(f"MySQL port conflict: {port} used by {mysql_name} and {mysql_ports[port]}")
            else:
                mysql_ports[port] = mysql_name

        # Print results
        self.print_results()

        return len(self.issues) == 0

    def validate_instance(self, instance_name: str, instance_config: Dict,
                         mysql_instances: Dict, http_ports: Dict, shutdown_ports: Dict,
                         ajp_ports: Dict, glowroot_ports: Dict):
        """Validate a single instance"""

        print(f"  {Colors.BOLD}{instance_name}{Colors.NC}")

        # Check required fields
        required_fields = ['installation_path', 'version', 'environment', 'database', 'tomcat']
        missing_fields = [f for f in required_fields if f not in instance_config]

        if missing_fields:
            self.issues.append(f"{instance_name}: Missing required fields: {', '.join(missing_fields)}")
            print(f"    {Colors.RED}✗ Missing fields: {', '.join(missing_fields)}{Colors.NC}")
            return

        # Check installation path exists
        install_path = instance_config.get('installation_path')
        if install_path and not Path(install_path).exists():
            self.warnings.append(f"{instance_name}: Installation path not found: {install_path}")
            print(f"    {Colors.YELLOW}⚠ Installation path not found: {install_path}{Colors.NC}")
        else:
            print(f"    {Colors.GREEN}✓ Installation path exists{Colors.NC}")

        # Check HTTP port
        http_port = instance_config['tomcat'].get('http_port')
        if http_port:
            if http_port in http_ports:
                self.issues.append(f"HTTP port conflict: {http_port} used by {instance_name} and {http_ports[http_port]}")
                print(f"    {Colors.RED}✗ HTTP port {http_port} conflicts with {http_ports[http_port]}{Colors.NC}")
            else:
                http_ports[http_port] = instance_name
                print(f"    {Colors.GREEN}✓ HTTP port: {http_port}{Colors.NC}")

        # Check shutdown port
        shutdown_port = instance_config['tomcat'].get('shutdown_port')
        if shutdown_port:
            if shutdown_port in shutdown_ports:
                self.issues.append(f"Shutdown port conflict: {shutdown_port} used by {instance_name} and {shutdown_ports[shutdown_port]}")
                print(f"    {Colors.RED}✗ Shutdown port {shutdown_port} conflicts with {shutdown_ports[shutdown_port]}{Colors.NC}")
            else:
                shutdown_ports[shutdown_port] = instance_name

        # Check AJP port
        ajp_port = instance_config['tomcat'].get('ajp_port')
        if ajp_port:
            if ajp_port in ajp_ports:
                self.warnings.append(f"AJP port conflict: {ajp_port} used by {instance_name} and {ajp_ports[ajp_port]}")
                print(f"    {Colors.YELLOW}⚠ AJP port {ajp_port} shared with {ajp_ports[ajp_port]}{Colors.NC}")
            else:
                ajp_ports[ajp_port] = instance_name

        # Check Glowroot port
        if instance_config.get('glowroot', {}).get('enabled'):
            glowroot_port = instance_config['glowroot'].get('port')
            if glowroot_port:
                if glowroot_port in glowroot_ports:
                    self.issues.append(f"Glowroot port conflict: {glowroot_port} used by {instance_name} and {glowroot_ports[glowroot_port]}")
                    print(f"    {Colors.RED}✗ Glowroot port {glowroot_port} conflicts with {glowroot_ports[glowroot_port]}{Colors.NC}")
                else:
                    glowroot_ports[glowroot_port] = instance_name
                    print(f"    {Colors.GREEN}✓ Glowroot port: {glowroot_port}{Colors.NC}")

        # Check MySQL instance reference
        mysql_instance_name = instance_config['database'].get('mysql_instance')
        if mysql_instance_name:
            if mysql_instance_name not in mysql_instances:
                self.issues.append(f"{instance_name}: MySQL instance '{mysql_instance_name}' not found in config")
                print(f"    {Colors.RED}✗ MySQL instance '{mysql_instance_name}' not found{Colors.NC}")
            else:
                mysql_port = mysql_instances[mysql_instance_name].get('port')
                print(f"    {Colors.GREEN}✓ MySQL: {mysql_instance_name} (port {mysql_port}){Colors.NC}")

        # Check database name
        db_name = instance_config['database'].get('name')
        if db_name:
            print(f"    {Colors.GREEN}✓ Database: {db_name}{Colors.NC}")

        print()

    def print_results(self):
        """Print validation results"""
        print(f"{Colors.BOLD}{'='*80}{Colors.NC}")
        print(f"{Colors.BOLD}Validation Results{Colors.NC}")
        print(f"{Colors.BOLD}{'='*80}{Colors.NC}\n")

        if self.issues:
            print(f"{Colors.RED}Issues found: {len(self.issues)}{Colors.NC}")
            for issue in self.issues:
                print(f"  {Colors.RED}✗{Colors.NC} {issue}")
            print()
        else:
            print(f"{Colors.GREEN}✓ No critical issues found{Colors.NC}\n")

        if self.warnings:
            print(f"{Colors.YELLOW}Warnings: {len(self.warnings)}{Colors.NC}")
            for warning in self.warnings:
                print(f"  {Colors.YELLOW}⚠{Colors.NC} {warning}")
            print()

        if not self.issues and not self.warnings:
            print(f"{Colors.GREEN}✓ Configuration is valid!{Colors.NC}\n")


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(
        description='Validate Joget instances configuration',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Validate default config (~/.joget/instances.yaml)
  python scripts/validate_frs_config.py

  # Use custom config path
  python scripts/validate_frs_config.py --config /path/to/instances.yaml
        """
    )

    parser.add_argument('--config', default=None,
                       help='Path to configuration file (default: ~/.joget/instances.yaml)')

    args = parser.parse_args()

    validator = JogetConfigValidator(args.config)
    valid = validator.validate()

    sys.exit(0 if valid else 1)


if __name__ == "__main__":
    main()
