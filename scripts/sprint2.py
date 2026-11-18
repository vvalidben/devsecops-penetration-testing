#!/usr/bin/env python3
"""Apply and verify the intentionally vulnerable local Sprint 2 lab."""

import argparse
import json
import subprocess
import sys
from urllib.parse import urlencode

import lab


def configure(_args):
    values = lab.config()
    headers = lab.auth('labadmin', values['JENKINS_ADMIN_PASSWORD'])
    crumb = lab.wait_for_json(lab.JENKINS + '/crumbIssuer/api/json', headers)
    headers[crumb['crumbRequestField']] = crumb['crumb']
    headers['Content-Type'] = 'application/x-www-form-urlencoded'
    source = (lab.ROOT / 'jenkins/init.groovy.d/02-sprint2.groovy').read_text(encoding='utf-8')
    output, _ = lab.request(lab.JENKINS + '/scriptText', method='POST',
                            headers=headers, data=urlencode({'script': source}).encode(), raw=True)
    # Script Console may return HTTP 200 even when a Groovy exception occurred.
    if 'Sprint 2 applied:' not in output:
        raise RuntimeError('Jenkins configuration failed: ' + output[-4000:])
    print(output.strip())


def verify(args):
    # Preserve the original Sprint 1 evidence by writing to a separate directory.
    lab.JOB = lab.JENKINS + '/job/' + args.job
    lab.verify(argparse.Namespace(evidence_dir='evidence/sprint2/' + args.job))
    folder = lab.ROOT / 'evidence/sprint2' / args.job
    report = json.loads((folder / 'baseline.json').read_text(encoding='utf-8'))
    expected = lab.run('git', 'rev-parse', args.ref, capture=True).strip()
    if report['commit'] != expected:
        raise RuntimeError('Deployment is stale: it does not match the requested local Git ref')
    normal, _ = lab.request(lab.TARGET + '/api/users?' + urlencode({'name': 'Alice'}))
    injected, _ = lab.request(lab.TARGET + '/api/users?' + urlencode({'name': "' OR 1=1 -- "}))
    if normal.get('count') != 1 or injected.get('count') != 3:
        raise RuntimeError('Expected SQL injection demonstration did not reproduce')
    container = report['container_id']
    uid = lab.run('docker', 'exec', container, 'id', '-u', capture=True).strip()
    versions = lab.run('docker', 'exec', container, 'python', '-c',
                       'import yaml,gunicorn; print(yaml.__version__); print(gunicorn.__version__)',
                       capture=True).splitlines()
    if uid != '0' or versions != ['5.3.1', '20.1.0']:
        raise RuntimeError('Expected root user and vulnerable package versions were not found')
    console = (folder / 'jenkins-console.txt').read_text(encoding='utf-8')
    marker = 'PROD_DEPLOY_KEY=SPRINT2_FAKE_DEPLOY_KEY_NOT_A_PRIVATE_KEY'
    if marker not in console:
        raise RuntimeError('Fake global variable was not exposed in the build log; run configure first')
    evidence = {'commit': report['commit'], 'build': report['build'], 'job': args.job,
                'sql_normal_count': normal['count'], 'sql_injected_count': injected['count'],
                'runtime_uid': uid, 'pyyaml': versions[0], 'gunicorn': versions[1],
                'fake_global_variable_in_console': True}
    (folder / 'vulnerabilities.json').write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(evidence, indent=2))
    print('PASS: matching green deployment, SQL injection, root, vulnerable packages, fake variable disclosure.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('configure').set_defaults(function=configure)
    check = commands.add_parser('verify')
    check.add_argument('--job', choices=['sprint1-baseline', 'sprint2-unverified'], default='sprint1-baseline')
    check.add_argument('--ref', default='HEAD', help='Local Git ref expected in the deployment')
    check.set_defaults(function=verify)
    args = parser.parse_args()
    try:
        args.function(args)
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print('ERROR: ' + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
