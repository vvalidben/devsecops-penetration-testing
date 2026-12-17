#!/usr/bin/env python3
"""Operate the isolated Sprint 4 quality pipeline without printing credentials."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import ssl
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import lab

ROOT = lab.ROOT
PRIVATE = ROOT / '.secrets'
EVIDENCE = ROOT / 'evidence/sprint4'


def docker(*args, capture=False, **kwargs):
    return subprocess.run(['docker', *args], cwd=ROOT, check=True, text=True,
                          stdout=subprocess.PIPE if capture else None, **kwargs).stdout


def script(source):
    headers = lab.auth('labadmin', lab.config()['JENKINS_ADMIN_PASSWORD'])
    crumb = lab.request(lab.JENKINS + '/crumbIssuer/api/json', headers=headers)[0]
    headers[crumb['crumbRequestField']] = crumb['crumb']
    headers['Content-Type'] = 'application/x-www-form-urlencoded'
    return lab.request(lab.JENKINS + '/scriptText', method='POST', headers=headers,
                       data=urlencode({'script': source}).encode(), raw=True)[0]


def init(_args):
    PRIVATE.mkdir(exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    path = PRIVATE / 'jenkins-credentials.json'
    if not path.exists():
        path.write_text(json.dumps({'deploy_key': secrets.token_urlsafe(36),
                                   'registry_user': 'registryci',
                                   'registry_password': secrets.token_urlsafe(36)}) + '\n')
    values = json.loads(path.read_text())
    (PRIVATE / 'jenkins-admin-password').write_text(lab.config()['JENKINS_ADMIN_PASSWORD'])
    developer = PRIVATE / 'jenkins-developer-password'
    if not developer.exists():
        developer.write_text(secrets.token_urlsafe(36))
    agent = PRIVATE / 'agent-secret'
    if not agent.exists():
        agent.write_text('pending')
    registry = PRIVATE / 'registry'
    registry.mkdir(exist_ok=True)
    if not (registry / 'tls.crt').exists() or not (registry / 'htpasswd').exists():
        environment = os.environ.copy()
        environment['REGISTRY_PASSWORD'] = values['registry_password']
        commands = '''set -eu
umask 077
printf '%s\n' "$REGISTRY_PASSWORD" | htpasswd -niB registryci > /out/htpasswd
openssl req -x509 -newkey rsa:3072 -nodes -sha256 -days 365 -keyout /out/tls.key -out /out/tls.crt -subj /CN=registry -addext 'subjectAltName=DNS:registry,DNS:localhost,IP:127.0.0.1' >/dev/null 2>&1
chmod 644 /out/tls.crt
chown 1000:1000 /out/htpasswd /out/tls.key /out/tls.crt
'''
        docker('run', '--rm', '--user', '0:0', '--env', 'REGISTRY_PASSWORD',
               '--mount', f'type=bind,source={registry},target=/out', '--entrypoint', 'sh',
               'devsecops-lab/jenkins:sprint4', '-ec', commands, env=environment)
    docker('run', '--rm', '--user', '0:0', '--entrypoint', 'sh',
           '--mount', f'type=bind,source={registry},target=/input,readonly',
           '-v', 'devsecops-lab_registry_trust:/trust', 'devsecops-lab/jenkins:sprint4', '-ec',
           'mkdir -p /trust/registry:5000; cp /input/tls.crt /trust/registry:5000/ca.crt; chmod 644 /trust/registry:5000/ca.crt')
    print('Prepared ignored credentials and a local registry TLS certificate; no values printed.')


def migrate(_args):
    """One-time migration of the persisted Sprint 1/2 controller configuration."""
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    output = script("""def j=jenkins.model.Jenkins.get(); j.setNumExecutors(0);
['sprint1-baseline','sprint2-unverified'].each { def job=j.getItem(it); if(job!=null){job.setDisabled(true);job.save()} }; j.save(); println('Legacy jobs disabled')""")
    if 'Legacy jobs disabled' not in output:
        raise RuntimeError('Could not disable legacy jobs')
    backup = EVIDENCE / 'legacy-init'
    backup.mkdir(exist_ok=True)
    for name in ('01-bootstrap.groovy', '02-sprint2.groovy'):
        remote = '/var/jenkins_home/init.groovy.d/' + name
        found = subprocess.run(['docker', 'compose', 'exec', '-T', '--user', '0', 'jenkins',
                                'test', '-f', remote], cwd=ROOT).returncode == 0
        if found and not (backup / name).exists():
            docker('compose', 'cp', 'jenkins:' + remote, str(backup / name))
    docker('compose', 'cp', 'jenkins/init.groovy.d/01-bootstrap.groovy',
           'jenkins:/var/jenkins_home/init.groovy.d/01-bootstrap.groovy')
    docker('compose', 'exec', '-T', '--user', '0', 'jenkins', 'rm', '-f',
           '/var/jenkins_home/init.groovy.d/02-sprint2.groovy')
    # Only these project-owned named volumes are changed; no host bind mount.
    docker('run', '--rm', '--user', '0:0', '--entrypoint', 'sh',
           '-v', 'devsecops-lab_quality_workspace:/workspace',
           '-v', 'devsecops-lab_registry_data:/registry', '-v', 'devsecops-lab_jenkins_home:/controller',
           'devsecops-lab/agent:sprint4', '-ec', 'chown -R 1000:1000 /workspace /registry /controller')
    # Retain the old target container and its image as before-state evidence.
    old = subprocess.run(['docker', 'inspect', 'devsecops-lab-target-1'], cwd=ROOT,
                         text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if old.returncode == 0:
        details = json.loads(old.stdout)[0]
        labels = details['Config'].get('Labels', {})
        if labels.get('com.docker.compose.project') != 'devsecops-lab' or labels.get('com.docker.compose.service') != 'target':
            raise RuntimeError('Unexpected old target identity; refusing to stop it')
        (EVIDENCE / 'previous-target.json').write_text(json.dumps({
            'id': details['Id'], 'image': details['Image'], 'reference': details['Config']['Image']}, indent=2))
        if details['State']['Running']:
            docker('stop', 'devsecops-lab-target-1')
    print('Migrated only the local lab hooks/volumes; old target retained and stopped.')


def configure(_args):
    headers = lab.auth('labadmin', lab.config()['JENKINS_ADMIN_PASSWORD'])
    lab.wait_for_json(lab.JENKINS + '/api/json', headers, timeout=300)
    configured = script((ROOT / 'jenkins/init.groovy.d/01-bootstrap.groovy').read_text())
    if 'Sprint 4: controller executors=0' not in configured:
        raise RuntimeError('Jenkins configuration failed: ' + configured[-3000:])
    secret = script("println(jenkins.model.Jenkins.get().getComputer('quality-agent-v4').getJnlpMac())").strip()
    if len(secret) != 64 or any(c not in '0123456789abcdef' for c in secret):
        raise RuntimeError('Agent node missing; inspect Jenkins initialization logs')
    (PRIVATE / 'agent-secret').write_text(secret)
    # Validate the administrator-owned Jenkinsfile before starting its agent.
    crumb = lab.request(lab.JENKINS + '/crumbIssuer/api/json', headers=headers)[0]
    headers[crumb['crumbRequestField']] = crumb['crumb']
    headers['Content-Type'] = 'application/x-www-form-urlencoded'
    validation = lab.request(lab.JENKINS + '/pipeline-model-converter/validate',
        method='POST', headers=headers,
        data=urlencode({'jenkinsfile': (ROOT / 'Jenkinsfile').read_text()}).encode(), raw=True)[0]
    (EVIDENCE / 'jenkinsfile-validation.txt').write_text(validation)
    if 'Jenkinsfile successfully validated' not in validation:
        raise RuntimeError(validation)
    docker('compose', 'up', '-d', '--force-recreate', 'agent')
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline:
        state = lab.request(lab.JENKINS + '/computer/quality-agent-v4/api/json', headers=headers)[0]
        if not state['offline']:
            print('Quality agent online; release/checks jobs configured; Jenkinsfile validated.')
            return
        time.sleep(3)
    raise RuntimeError('Agent did not connect; inspect docker compose logs agent docker')


def build(args):
    folder, name = ('checks', 'sprint4-checks') if args.checks else ('release', 'sprint4-main')
    lab.JOB = f'{lab.JENKINS}/job/{folder}/job/{name}'
    lab.build(argparse.Namespace(timeout=args.timeout, ref=args.ref, ref_parameter='SOURCE_REF'))


def verify(args):
    folder, name = ('checks', 'sprint4-checks') if args.checks else ('release', 'sprint4-main')
    job = f'{lab.JENKINS}/job/{folder}/job/{name}'
    headers = lab.auth('labadmin', lab.config()['JENKINS_ADMIN_PASSWORD'])
    result = lab.request(job + '/lastBuild/api/json', headers=headers)[0]
    if result.get('building') or result.get('result') != args.expect:
        raise RuntimeError(f"Expected {args.expect}, got build {result.get('number')}: {result.get('result')}")
    url = job + '/' + str(result['number']) + '/'
    evidence = EVIDENCE / ('negative' if args.expect == 'FAILURE' else 'positive')
    evidence.mkdir(parents=True, exist_ok=True)
    console = lab.request(url + 'consoleText', headers=headers, raw=True)[0]
    (evidence / 'jenkins-console.txt').write_text(console, encoding='utf-8')
    for artifact in result.get('artifacts', []):
        relative = artifact['relativePath']
        if relative.startswith('reports/') and '/' not in relative[len('reports/'):]:
            content = lab.request(url + 'artifact/' + relative, headers=headers, raw=True)[0]
            (evidence / Path(relative).name).write_text(content, encoding='utf-8')
    report = {'job': folder + '/' + name, 'build': result['number'], 'result': result['result'], 'url': url}
    if args.expect == 'FAILURE':
        leaks = json.loads((evidence / 'gitleaks.json').read_text())
        if not any(x['RuleID'] == 'devsecops-negative-canary' for x in leaks):
            raise RuntimeError('Negative build failed for a reason other than the test canary')
        if 'PASS: scanned digest deployed healthy' in console:
            raise RuntimeError('Unexpected deployment in negative build')
        report['canary_blocked'] = True
    else:
        if args.checks:
            raise RuntimeError('Use the release job for deployment verification')
        for filename in ('gitleaks.json', 'semgrep.json', 'trivy-dependencies.json', 'trivy-image.json'):
            data = json.loads((evidence / filename).read_text())
            if filename == 'gitleaks.json' and data:
                raise RuntimeError('Secret findings present')
            if filename == 'semgrep.json' and (data.get('results') or data.get('errors')):
                raise RuntimeError('SAST findings/errors present')
            if filename.startswith('trivy') and any(r.get('Vulnerabilities') for r in data.get('Results', [])):
                raise RuntimeError('High/critical vulnerabilities present')
        image = (evidence / 'deployed-image.txt').read_text().strip()
        commit = (evidence / 'deployed-commit.txt').read_text().strip()
        expected = lab.run('git', 'rev-parse', args.ref, capture=True).strip()
        if commit != expected:
            raise RuntimeError('Deployment does not match the requested local Git ref')
        status = lab.request(lab.TARGET + '/api/status')[0]
        if status['commit'] != commit:
            raise RuntimeError('Target endpoint commit mismatch')
        injected = lab.request(lab.TARGET + '/api/users?' + urlencode({'name': "' OR 1=1 -- "}))[0]
        if injected['count'] != 0:
            raise RuntimeError('SQL injection regression')
        container = docker('compose', 'exec', '-T', 'agent', 'docker', 'ps',
                           '--filter', 'label=com.docker.compose.project=devsecops-target',
                           '--filter', 'label=com.docker.compose.service=target',
                           '--format', '{{.ID}}', capture=True).strip()
        if not container or '\n' in container:
            raise RuntimeError('Expected exactly one running target container')
        details = json.loads(docker('compose', 'exec', '-T', 'agent', 'docker', 'inspect', container, capture=True))[0]
        host = details['HostConfig']
        if details['Config']['User'] != '10001:10001' or not host['ReadonlyRootfs'] or 'ALL' not in host['CapDrop']:
            raise RuntimeError('Container runtime hardening missing')
        if details['State']['Health']['Status'] != 'healthy' or details['Config']['Image'] != image:
            raise RuntimeError('Container health/image mismatch')
        scanned = json.loads((evidence / 'trivy-image.json').read_text(encoding='utf-8'))
        image_details = json.loads(docker('compose', 'exec', '-T', 'agent', 'docker', 'image',
                                          'inspect', image, capture=True))[0]
        if scanned.get('Metadata', {}).get('DiffIDs') != image_details['RootFS']['Layers']:
            raise RuntimeError('The running filesystem layers differ from the scanned image')
        values = json.loads((PRIVATE / 'jenkins-credentials.json').read_text())
        registry_url = lab.REGISTRY.replace('http://', 'https://', 1)
        tls = ssl.create_default_context(cafile=str(PRIVATE / 'registry/tls.crt'))
        try:
            urlopen(registry_url + '/v2/', context=tls, timeout=10)
        except HTTPError as error:
            if error.code != 401:
                raise
        else:
            raise RuntimeError('Registry permits anonymous access')
        request = Request(registry_url + '/v2/devsecops/target-app/tags/list',
            headers=lab.auth(values['registry_user'], values['registry_password']))
        with urlopen(request, context=tls, timeout=10) as response:
            tags = json.load(response).get('tags', [])
        if status['version'] not in tags:
            raise RuntimeError('Deployed version missing from authenticated registry')
        # Docker 29 may identify an image by its OCI index, whereas Trivy records
        # its config digest. Verify the content-addressed index -> manifest ->
        # config chain instead of incorrectly comparing those different hashes.
        def manifest(digest):
            request = Request(registry_url + '/v2/devsecops/target-app/manifests/' + digest,
                headers={**lab.auth(values['registry_user'], values['registry_password']),
                         'Accept': 'application/vnd.oci.image.index.v1+json,application/vnd.oci.image.manifest.v1+json,application/vnd.docker.distribution.manifest.list.v2+json,application/vnd.docker.distribution.manifest.v2+json'})
            with urlopen(request, context=tls, timeout=10) as response:
                payload = response.read()
            if 'sha256:' + hashlib.sha256(payload).hexdigest() != digest:
                raise RuntimeError('Registry manifest content digest mismatch')
            return json.loads(payload)
        pinned = image.rsplit('@', 1)[1]
        descriptor = manifest(pinned)
        runtime_descriptor = details.get('ImageManifestDescriptor', {}).get('digest')
        platform_digest = pinned
        if 'manifests' in descriptor:
            matches = [entry for entry in descriptor['manifests']
                       if entry.get('platform', {}).get('architecture') == image_details['Architecture']
                       and entry.get('platform', {}).get('os') == image_details['Os']]
            if len(matches) != 1:
                raise RuntimeError('Expected exactly one manifest for the running platform')
            platform_digest = matches[0]['digest']
            descriptor = manifest(platform_digest)
        if runtime_descriptor and platform_digest != runtime_descriptor:
            raise RuntimeError('The runtime manifest differs from the pinned registry manifest')
        if descriptor['config']['digest'] != scanned['Metadata']['ImageID']:
            raise RuntimeError('The registry image config differs from the scanned config')
        for service in ('jenkins', 'agent'):
            selected = docker('compose', 'ps', '-q', service, capture=True).strip()
            configuration = json.loads(docker('inspect', selected, capture=True))[0]
            if configuration['HostConfig']['Privileged'] or any(m['Destination'].endswith('docker.sock') for m in configuration['Mounts']):
                raise RuntimeError(f'Unexpected host privileges/socket on {service}')
        report.update({'commit': commit, 'image': image, 'container_id': container,
                       'uid': '10001', 'read_only': True, 'cap_drop': host['CapDrop'],
                       'sql_injected_count': injected['count'], 'registry_tls_verified': True,
                       'anonymous_registry_status': 401, 'jenkins_and_agent_host_socket': False,
                       'scanned_config_digest': scanned['Metadata']['ImageID'],
                       'platform_manifest_digest': platform_digest, 'scanned_layers_match': True})
    (evidence / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


def registry(_args):
    """List the private registry's repositories and tags using the stored credentials."""
    values = json.loads((PRIVATE / 'jenkins-credentials.json').read_text())
    headers = lab.auth(values['registry_user'], values['registry_password'])
    registry_url = lab.REGISTRY.replace('http://', 'https://', 1)
    tls = ssl.create_default_context(cafile=str(PRIVATE / 'registry/tls.crt'))

    def get(path):
        with urlopen(Request(registry_url + path, headers=headers), context=tls, timeout=10) as response:
            return json.load(response)

    try:
        with urlopen(lab.TARGET + '/api/status', timeout=5) as response:
            deployed = json.load(response).get('version')
    except (OSError, ValueError):
        deployed = None

    def natural(tag):
        return [int(part) if part.isdigit() else part for part in re.split(r'(\d+)', tag)]

    repositories = get('/v2/_catalog?n=1000').get('repositories') or []
    print(f'Registry {registry_url} (user {values["registry_user"]}): {len(repositories)} repositories')
    for repository in repositories:
        tags = sorted(get(f'/v2/{repository}/tags/list').get('tags') or [], key=natural)
        print(f'\n{repository}  ({len(tags)} tags)')
        for tag in tags:
            print(f'  {tag}' + ('   <- deployed on ' + lab.TARGET if tag == deployed else ''))


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name, function in (('init', init), ('migrate', migrate), ('configure', configure),
                           ('registry', registry)):
        commands.add_parser(name).set_defaults(function=function)
    for name, function in (('build', build), ('verify', verify)):
        command = commands.add_parser(name)
        command.add_argument('--checks', action='store_true')
        command.add_argument('--ref', default='main' if name == 'build' else 'HEAD')
        if name == 'build':
            command.add_argument('--timeout', type=int, default=1800)
        else:
            command.add_argument('--expect', choices=['SUCCESS', 'FAILURE'], default='SUCCESS')
        command.set_defaults(function=function)
    args = parser.parse_args()
    try:
        args.function(args)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        print('ERROR: ' + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
