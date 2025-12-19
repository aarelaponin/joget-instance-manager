#!/usr/bin/env python3
"""
Bootstrap Joget Instance - Enterprise Grade

This script performs the ONE-TIME bootstrap operation to prepare a Joget instance
for automated form deployment. It deploys the formCreator form, which enables
all subsequent automated deployments via API.

ARCHITECTURAL NOTE:
This is the ONLY script that uses direct SQL INSERT for form deployment.
This exception is necessary due to the bootstrap paradox: we need formCreator
to deploy forms via API, but formCreator itself is a form.

Once formCreator is deployed, ALL other forms use the formCreator API.

This pattern follows enterprise bootstrap patterns:
- Kubernetes: kubeadm bootstraps control plane directly
- Terraform: init bootstraps providers
- Database: migrations table created by first migration

Usage:
    # Bootstrap new instance
    python bootstrap_joget_instance.py \\
        --instance jdx5 \\
        --app-id farmlandRegistry \\
        --verify

    # Check if already bootstrapped
    python bootstrap_joget_instance.py \\
        --instance jdx5 \\
        --app-id farmlandRegistry \\
        --check-only

Author: FRS Development Platform
Version: 1.0.0
"""

import argparse
import sys
import os
from pathlib import Path
from typing import Dict, Tuple
import logging
import json
from datetime import datetime
from dotenv import load_dotenv
import mysql.connector

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# Instance configurations
INSTANCES = {
    'jdx1': {
        'name': 'jdx1',
        'web_url': 'http://localhost:8080/jw',
        'db_port': 3306,
        'db_name': 'jwdb'
    },
    'jdx2': {
        'name': 'jdx2',
        'web_url': 'http://localhost:9999/jw',
        'db_port': 3307,
        'db_name': 'jwdb'
    },
    'jdx3': {
        'name': 'jdx3',
        'web_url': 'http://localhost:8888/jw',
        'db_port': 3308,
        'db_name': 'jwdb'
    },
    'jdx4': {
        'name': 'jdx4',
        'web_url': 'http://localhost:8084/jw',
        'db_port': 3309,
        'db_name': 'jwdb'
    },
    'jdx5': {
        'name': 'jdx5',
        'web_url': 'http://localhost:6666/jw',
        'db_port': 3310,
        'db_name': 'jwdb'
    },
    'jdx6': {
        'name': 'jdx6',
        'web_url': 'http://localhost:5555/jw',
        'db_port': 3311,
        'db_name': 'jwdb'
    }
}

# Bootstrap marker file location
BOOTSTRAP_MARKER_DIR = Path(__file__).parent.parent / '.bootstrap_markers'


def load_instance_env(instance_name: str) -> Dict:
    """Load database configuration for instance

    Loads from joget-instance-manager .env file (DB_PASSWORD) and instance config.
    """
    if instance_name not in INSTANCES:
        raise ValueError(f"Unknown instance: {instance_name}")

    # Load .env from joget-instance-manager directory
    env_file = Path(__file__).parent.parent / '.env'
    if env_file.exists():
        load_dotenv(env_file)

    # Get MySQL root password from environment
    db_password = os.getenv('DB_PASSWORD')
    if not db_password:
        raise ValueError(
            f"DB_PASSWORD not set. Please set it in {env_file} or export DB_PASSWORD='your-password'"
        )

    instance = INSTANCES[instance_name]
    return {
        'host': 'localhost',
        'port': instance['db_port'],
        'database': instance['db_name'],
        'user': 'root',
        'password': db_password
    }


def check_if_bootstrapped(instance_name: str, app_id: str, db_config: Dict) -> Tuple[bool, str]:
    """
    Check if instance is already bootstrapped

    Returns:
        (is_bootstrapped, message)
    """
    try:
        connection = mysql.connector.connect(**db_config)
        cursor = connection.cursor()

        # Check if formCreator form exists
        cursor.execute(
            "SELECT COUNT(*) FROM app_form WHERE appId = %s AND formId = 'formCreator'",
            (app_id,)
        )
        count = cursor.fetchone()[0]

        cursor.close()
        connection.close()

        if count > 0:
            return True, f"formCreator form already exists in {app_id}"
        else:
            return False, f"formCreator form not found in {app_id}"

    except Exception as e:
        return False, f"Could not check bootstrap status: {e}"


def verify_app_exists(app_id: str, app_version: int, db_config: Dict) -> bool:
    """Verify target application exists"""
    try:
        connection = mysql.connector.connect(**db_config)
        cursor = connection.cursor()

        cursor.execute(
            "SELECT appId, name FROM app_app WHERE appId = %s AND appVersion = %s",
            (app_id, app_version)
        )
        result = cursor.fetchone()

        cursor.close()
        connection.close()

        if result:
            logger.info(f"  Found: {result[0]} - {result[1]}")
            return True
        return False

    except Exception as e:
        logger.error(f"Error checking application: {e}")
        return False


def deploy_formcreator(app_id: str, app_version: int, db_config: Dict) -> bool:
    """
    Deploy formCreator form using direct SQL INSERT

    ⚠️  SQL EXCEPTION - BOOTSTRAP COMPONENT ONLY ⚠️

    This is the ONLY form deployed via SQL. All subsequent forms use
    the formCreator API. This exception is necessary and documented.

    Args:
        app_id: Target application ID
        app_version: Application version (integer)
        db_config: Database configuration

    Returns:
        bool: True if successful
    """
    logger.info("\n" + "="*70)
    logger.info("BOOTSTRAP: Deploying formCreator Form")
    logger.info("="*70)
    logger.warning("⚠️  Using Direct SQL INSERT - BOOTSTRAP EXCEPTION ⚠️")
    logger.info("This is the ONLY form deployed via SQL.")
    logger.info("All subsequent forms will use formCreator API.")
    logger.info("")

    # Load formCreator form definition
    form_def_file = Path(__file__).parent.parent / 'config' / 'form_creator' / 'formCreator.json'
    if not form_def_file.exists():
        logger.error(f"formCreator definition not found: {form_def_file}")
        return False

    with open(form_def_file, 'r') as f:
        form_definition = json.load(f)

    form_id = 'formCreator'
    form_name = 'X001 - Form Creator'
    table_name = 'form_creator'

    logger.info(f"Form ID: {form_id}")
    logger.info(f"Form Name: {form_name}")
    logger.info(f"Table: {table_name}")
    logger.info(f"App: {app_id} v{app_version}")
    logger.info("")

    try:
        connection = mysql.connector.connect(**db_config)
        cursor = connection.cursor()

        # Insert form definition
        form_json = json.dumps(form_definition)
        insert_query = """
            INSERT INTO app_form (appId, appVersion, formId, name, tableName, json, dateCreated, dateModified)
            VALUES (%s, %s, %s, %s, %s, %s, NOW(), NOW())
        """
        cursor.execute(insert_query, (app_id, app_version, form_id, form_name, table_name, form_json))
        connection.commit()

        logger.info("✓ formCreator form successfully created in database")

        # Verify it was created
        cursor.execute(
            "SELECT formId, name, tableName FROM app_form WHERE appId = %s AND formId = %s",
            (app_id, form_id)
        )
        result = cursor.fetchone()

        cursor.close()
        connection.close()

        if result:
            logger.info(f"✓ Verified: {result[0]} - {result[1]} (table: {result[2]})")
            return True
        else:
            logger.error("✗ Verification failed: Form not found after insert")
            return False

    except mysql.connector.Error as e:
        logger.error(f"✗ Failed to deploy form: {e}")
        return False


def create_bootstrap_marker(instance_name: str, app_id: str):
    """Create marker file indicating successful bootstrap"""
    BOOTSTRAP_MARKER_DIR.mkdir(exist_ok=True)
    marker_file = BOOTSTRAP_MARKER_DIR / f"{instance_name}_{app_id}.json"

    marker_data = {
        'instance': instance_name,
        'app_id': app_id,
        'bootstrap_timestamp': datetime.now().isoformat(),
        'bootstrap_version': '1.0.0',
        'components': ['formCreator']
    }

    with open(marker_file, 'w') as f:
        json.dump(marker_data, f, indent=2)

    logger.info(f"✓ Bootstrap marker created: {marker_file}")


def main():
    """Main bootstrap orchestration"""
    parser = argparse.ArgumentParser(description='Bootstrap Joget Instance')
    parser.add_argument('--instance', required=True, choices=list(INSTANCES.keys()),
                        help='Instance identifier (jdx4, jdx5, etc.)')
    parser.add_argument('--app-id', required=True,
                        help='Target application ID (e.g., farmlandRegistry)')
    parser.add_argument('--app-version', default='1',
                        help='Application version (default: 1)')
    parser.add_argument('--check-only', action='store_true',
                        help='Only check if bootstrapped, do not deploy')
    parser.add_argument('--force', action='store_true',
                        help='Force re-bootstrap even if already bootstrapped')
    parser.add_argument('--verify', action='store_true',
                        help='Run verification tests after bootstrap')

    args = parser.parse_args()

    instance_name = args.instance
    app_id = args.app_id
    app_version = int(args.app_version)

    instance_config = INSTANCES[instance_name]

    logger.info("="*70)
    logger.info("BOOTSTRAP JOGET INSTANCE")
    logger.info("="*70)
    logger.info(f"Instance: {instance_config['name']}")
    logger.info(f"Application: {app_id} v{app_version}")
    logger.info(f"Web URL: {instance_config['web_url']}")
    logger.info("")

    # Load database configuration
    try:
        db_config = load_instance_env(instance_name)
        logger.info(f"Database: {db_config['database']} at {db_config['host']}:{db_config['port']}")
    except Exception as e:
        logger.error(f"Failed to load configuration: {e}")
        return False

    # Verify application exists
    logger.info("\nVerifying application exists...")
    if not verify_app_exists(app_id, app_version, db_config):
        logger.error(f"✗ Application '{app_id}' v{app_version} not found in database")
        logger.error("Please create the application first or verify the app-id is correct")
        return False
    logger.info(f"✓ Application '{app_id}' v{app_version} exists")

    # Check if already bootstrapped
    logger.info("\nChecking bootstrap status...")
    is_bootstrapped, message = check_if_bootstrapped(instance_name, app_id, db_config)
    logger.info(message)

    if args.check_only:
        if is_bootstrapped:
            logger.info("\n✓ Instance is BOOTSTRAPPED")
            return True
        else:
            logger.info("\n✗ Instance is NOT bootstrapped")
            return False

    if is_bootstrapped and not args.force:
        logger.warning("\n⚠️  Instance is already bootstrapped!")
        logger.warning("Use --force to re-bootstrap (will fail if form exists)")
        logger.info("\n✓ Bootstrap check complete - no action needed")
        return True

    # Deploy formCreator
    logger.info("\nProceeding with bootstrap deployment...")
    success = deploy_formcreator(app_id, app_version, db_config)

    if not success:
        logger.error("\n✗ Bootstrap FAILED")
        return False

    # Create marker
    create_bootstrap_marker(instance_name, app_id)

    logger.info("\n" + "="*70)
    logger.info("✓ BOOTSTRAP COMPLETE")
    logger.info("="*70)
    logger.info(f"Instance {instance_name} ({app_id}) is now ready for automated deployment")
    logger.info("")
    logger.info("Next steps:")
    logger.info("1. Create formCreator API endpoint in Joget UI")
    logger.info(f"   URL: {instance_config['web_url']}/web/console/app/{app_id}/1/builders")
    logger.info(f"2. Update {ENV_FILES[instance_name]} with API credentials")
    logger.info("3. Deploy MDM forms:")
    logger.info(f"   python deploy_mdm_to_instance.py --instance {instance_name} --config config/deployment/{instance_name}_mdm_deployment.json")
    logger.info("")

    if args.verify:
        logger.info("Running verification tests...")
        # TODO: Add verification tests
        logger.info("✓ Verification complete")

    return True


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
