"""Run on the VM with Python 3 after installing Docker + Compose >=2.23.1."""
import argparse
import getpass
import ipaddress
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time
import urllib.request

ROOT = Path(__file__).resolve().parent


def configure():
    path = ROOT / '.env'
    if path.exists():
        path.chmod(0o600)
        values = dict(line.split('=', 1) for line in path.read_text().splitlines()
                      if '=' in line and not line.startswith('#'))
        for key in ('PUBLIC_HOST', 'GROQ_API_KEY', 'MYSQL_PASSWORD', 'MYSQL_ROOT_PASSWORD'):
            if not values.get(key):
                raise SystemExit(f'Set {key} in private .env and rerun. Existing database passwords are never reset.')
        return values
    host = input('Public DNS hostname (no https:// or path): ').strip().lower()
    if not re.fullmatch(r'(?=.{4,253}$)[a-z0-9](?:[a-z0-9.-]*[a-z0-9])', host) or '.' not in host or '..' in host:
        raise SystemExit('Enter a valid DNS hostname pointing to this VM.')
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise SystemExit('Use a DNS hostname, such as YOUR_PUBLIC_IP.sslip.io, instead of a bare IP.')
    key = getpass.getpass('Groq API key (hidden; saved only on this server): ').strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{20,}', key):
        raise SystemExit('The API key format is invalid. Nothing was saved.')
    values = {'PUBLIC_HOST': host, 'GROQ_API_KEY': key,
              'GROQ_MODEL': 'openai/gpt-oss-120b',
              'MYSQL_PASSWORD': secrets.token_hex(24),
              'MYSQL_ROOT_PASSWORD': secrets.token_hex(32),
              'AGENT_MODE': 'groq', 'ENABLE_EVAL_TOKEN': '0',
              'AI_REQUESTS_PER_MINUTE': '6'}
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as file:
        file.write(''.join(f'{k}={v}\n' for k, v in values.items()))
    return values


def docker(*args, **kwargs):
    return subprocess.run(['docker', 'compose', *args], cwd=ROOT, check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check HTTPS and database')
    parser.add_argument('--backup', action='store_true', help='Write private MySQL backup; copy it off the VM')
    parser.add_argument('--import-catalogue', action='store_true', help='Back up and replace catalogue; clear carts/previews, preserve accounts/orders')
    args = parser.parse_args()
    if not shutil.which('docker'):
        raise SystemExit('Install Docker Engine and Compose plugin using README, then rerun python3 setup.py.')
    docker('version')
    values = configure()
    if args.backup or args.import_catalogue:
        target = ROOT / 'backups'
        target.mkdir(mode=0o700, exist_ok=True)
        path = target / (time.strftime('twiggy-%Y%m%d-%H%M%S') + '.sql')
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, 'wb') as output:
                docker('exec', '-T', 'db', 'sh', '-c',
                       'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysqldump -uroot --single-transaction --no-tablespaces --set-gtid-purged=OFF twiggy_genie', stdout=output)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        print('Backup saved:', path, '— copy it to your computer.')
        if not args.import_catalogue:
            return
        docker('stop', 'app')
        docker('build', 'app')
        docker('run', '--rm', '--no-deps', 'app', 'python', '-c',
               'from backend.database import initialize; print(initialize(replace_catalogue=True))')
    if not args.check:
        docker('up', '-d', '--build', '--wait', '--wait-timeout', '300')
    url = 'https://' + values['PUBLIC_HOST']
    for attempt in range(12 if not args.check else 1):
        try:
            with urllib.request.urlopen(url + '/api/health', timeout=10) as response:
                if response.status == 200:
                    print('HTTPS and database reachable:', url)
                    print('MCP endpoint:', url + '/mcp')
                    print('Sign up on the website. Check chat with your Groq key.')
                    return
        except Exception:
            if attempt < 11 and not args.check:
                time.sleep(5)
    raise SystemExit('Public HTTPS is not ready. Check DNS, firewall 80/443 and docker compose logs --tail=40 proxy.')


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError:
        raise SystemExit('Docker command failed. Check the output above; your database volume was not deleted.')
