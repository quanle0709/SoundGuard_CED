from pathlib import Path

from mobile.package_server import files


def test_deployment_bundle_keeps_required_files_but_not_secrets(tmp_path):
    required = ['mobile/deploy/compose.yaml', 'mobile/deploy/Caddyfile',
                'mobile/deploy/env.example', 'mobile/docker_smoke.py',
                'mobile/package_server.py', 'mobile/README.md']
    forbidden = ['mobile/deploy/.env', 'mobile/local-data/session.json',
                 'mobile/local-data/voice.wav', 'human_study/participant_data/person.json']
    for relative in required + forbidden:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('fixture')
    assert {p.relative_to(tmp_path).as_posix() for p in files(tmp_path)} == set(required)


def test_repository_bundle_contains_complete_deployment():
    root = Path(__file__).resolve().parents[2]
    bundled = {p.relative_to(root).as_posix() for p in files(root)}
    assert {'mobile/deploy/Dockerfile', 'mobile/deploy/requirements.lock',
            'mobile/deploy/compose.yaml', 'mobile/deploy/Caddyfile',
            'mobile/deploy/env.example', 'mobile/docker_smoke.py'} <= bundled
