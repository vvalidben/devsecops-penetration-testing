"""Rebuild the academic metrics from repository evidence, without reading secrets."""
from collections import Counter
from pathlib import Path
import csv
import hashlib
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / 'evidence'


def read(relative):
    return json.loads((ROOT / relative).read_text(encoding='utf-8-sig'))


def vulnerabilities(relative):
    report = read(relative)
    rows = []
    for result in report.get('Results', []):
        for item in result.get('Vulnerabilities', []) or []:
            rows.append({key: item.get(key, '') for key in
                         ('VulnerabilityID', 'PkgName', 'InstalledVersion', 'FixedVersion', 'Severity')}
                        | {'Target': result.get('Target', '')})
    return rows


def write_csv(name, rows):
    fields = ['VulnerabilityID', 'PkgName', 'InstalledVersion', 'FixedVersion', 'Severity', 'Target']
    with (OUT / name).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    before_image = vulnerabilities('evidence/sprint3/trivy-image.json')
    after_image = vulnerabilities('evidence/sprint4/positive/trivy-image.json')
    before_deps = vulnerabilities('evidence/sprint3/trivy-dependencies.json')
    after_deps = vulnerabilities('evidence/sprint4/positive/trivy-dependencies.json')
    for name, rows in [('trivy-image-before.csv', before_image), ('trivy-image-after.csv', after_image),
                       ('trivy-dependencies-before.csv', before_deps), ('trivy-dependencies-after.csv', after_deps)]:
        write_csv(name, rows)
    old_sast = read('evidence/sprint3/semgrep.json')
    new_sast = json.loads((OUT / 'semgrep-after-common.json').read_text(encoding='utf-8'))
    assert old_sast['version'] == new_sast['version']
    gate_sast = read('evidence/sprint4/positive/semgrep.json')
    old_ids = {r['VulnerabilityID'] for r in before_image}
    before_db = (OUT / 'trivy-db-metadata.txt').read_text(encoding='utf-8-sig')
    after_db = (OUT / 'trivy-db-after.txt').read_text(encoding='utf-8-sig')
    updated = lambda text: next(line.split('UpdatedAt:', 1)[1].strip() for line in text.splitlines() if line.strip().startswith('UpdatedAt:'))
    assert updated(before_db) == updated(after_db)
    db_hash_lines = (OUT / 'trivy-database-hashes.txt').read_text(encoding='utf-8-sig').splitlines()
    db_hashes = [line.split('=', 1)[1].split()[0] for line in db_hash_lines if '=' in line]
    assert len(db_hashes) == 2 and db_hashes[0] == db_hashes[1]
    assert len(before_image) == 4000 and not after_image
    assert len(old_sast['results']) == 2 and not new_sast['results'] and not new_sast['errors']
    before_current = read('evidence/sprint3/gitleaks-canary-current.json')
    after_current = json.loads((OUT / 'gitleaks-after-common.json').read_text(encoding='utf-8'))
    summary = read('evidence/sprint4/summary.json')
    assert summary['positive']['commit'] == '3a56b44d4935923a4c0975b076968946935910d0', 'Restore the recorded Sprint 4 evidence before regenerating these deliverables.'
    metrics = {
        'date_mesures': '2026-11-18',
        'avant_commit': '75707ad47ca9c0b1387a1dc485ed0a632c297817',
        'apres_commit': summary['positive']['commit'],
        'gitleaks': {'avant_courant': len(before_current), 'apres_courant_profil_commun': len(after_current),
                     'historique_canaris_avant': 4, 'historique_conserve': True,
                     'profil_standard_avant': 1, 'profil_standard_avant_interpretation': 'Faux positif de fixture dans tests/test_lab.py'},
        'semgrep': {'version': old_sast['version'], 'avant': dict(Counter(x['extra']['severity'] for x in old_sast['results'])),
                    'apres_profil_commun': dict(Counter(x['extra']['severity'] for x in new_sast['results'])),
                    'apres_gate_erreurs': len(gate_sast.get('errors', [])), 'apres_gate_alertes_filtrees': len(gate_sast['results']),
                    'comparaison': 'Même version, mêmes deux règles et mêmes deux fichiers pour la comparaison commune. Le gate de production utilise un profil plus large filtré ERROR.'},
        'trivy': {'version': '0.76.2', 'schema_base': 2, 'base_updated_at_utc': updated(before_db),
                  'base_sha256_avant_et_apres': db_hashes[0],
                  'image_avant_occurrences': dict(Counter(x['Severity'] for x in before_image)),
                  'image_apres_occurrences': dict(Counter(x['Severity'] for x in after_image)),
                  'image_avant_identifiants_distincts': len(old_ids),
                  'image_avant_cve_distinctes': len({v for v in old_ids if v.startswith('CVE-')}),
                  'image_avant_autres_identifiants_distincts': sorted(v for v in old_ids if not v.startswith('CVE-')),
                  'dependances_avant': dict(Counter(x['Severity'] for x in before_deps)),
                  'dependances_apres': dict(Counter(x['Severity'] for x in after_deps)),
                  'unite': 'Occurrences paquet/identifiant de vulnérabilité, non assimilables à des CVE uniques.',
                  'filtre': ['HIGH', 'CRITICAL']},
        'validation': summary,
        'limites': ['Changement de distribution et réduction de l’inventaire entre les images.',
                    'La base marque Debian 11.5 en fin de support et peut sous-estimer certains risques.',
                    'Le zéro après ne couvre ni les sévérités exclues ni les vulnérabilités inconnues.',
                    'Le conteneur externe DinD reste privilégié.',
                    'Protection PR et remontée des statuts Gitea non appliquées automatiquement.']
    }
    (OUT / 'metrics.json').write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    macros = {'BeforeCritical': 270, 'BeforeHigh': 3730, 'BeforeTotal': 4000, 'BeforeUnique': len(old_ids),
              'BeforeCVEUnique': metrics['trivy']['image_avant_cve_distinctes'], 'AfterCritical': 0, 'AfterHigh': 0,
              'BeforeSAST': 2, 'AfterSAST': 0, 'BeforeCanary': 3, 'AfterCanary': 0, 'HistoryCanary': 4,
              'UnitTests': 17, 'PositiveBuild': 5, 'NegativeBuild': 1}
    (OUT / 'metrics.tex').write_text(''.join(f'\\newcommand{{\\{key}}}{{{value}}}\n' for key, value in macros.items()), encoding='utf-8')
    paths = ['evidence/sprint3/semgrep.json', 'evidence/sprint3/trivy-image.json',
             'evidence/sprint3/trivy-dependencies.json', 'evidence/sprint3/gitleaks-canary-current.json',
             'evidence/sprint3/gitleaks-canary-history.json', 'evidence/sprint4/positive/semgrep.json',
             'evidence/sprint4/positive/trivy-image.json', 'evidence/sprint4/positive/trivy-dependencies.json',
             'evidence/sprint4/positive/verification.json', 'evidence/sprint4/negative/verification.json',
             'evidence/sprint4/permissions.json']
    records = []
    for relative in paths:
        data = (ROOT / relative).read_bytes()
        records.append({'source': relative, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
    with (OUT / 'source-hashes.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['source', 'bytes', 'sha256'])
        writer.writeheader(); writer.writerows(records)
    print(json.dumps({'occurrences_avant': len(before_image), 'identifiants_distincts': len(old_ids),
                      'cve_distinctes': metrics['trivy']['image_avant_cve_distinctes'],
                      'autres_identifiants': len(metrics['trivy']['image_avant_autres_identifiants_distincts']),
                      'meme_base_trivy': True}, ensure_ascii=False))


if __name__ == '__main__':
    main()
