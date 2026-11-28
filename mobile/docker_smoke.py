"""Build the allowlisted Linux image and replay an explicit test WAV over TCP.

Requires an existing local Linux Docker engine. Does not install Docker, touch
the Windows demo, use production credentials, or enable external STT.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import time
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]


def docker(*args, capture=True, timeout=120, **kwargs):
    result = subprocess.run(['docker', *args], check=True, cwd=ROOT,
                            capture_output=capture, timeout=timeout, **kwargs)
    return result.stdout.decode('utf-8').strip() if capture else ''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav', type=Path, help='Explicit public/test WAV; never bundled in the image')
    parser.add_argument('--models', type=Path, required=True)
    parser.add_argument('--provision', action='store_true', help='Explicitly download pinned model assets')
    parser.add_argument('--image', default='hearvis-mobile:linux-smoke')
    parser.add_argument('--seconds', type=int, default=30)
    parser.add_argument('--port', type=int, default=18766)
    parser.add_argument('--cpus', default='2')
    parser.add_argument('--memory', default='3g')
    args = parser.parse_args()
    wav, models = args.wav.resolve(strict=True), args.models.resolve()
    if not 1 <= args.port <= 65535 or args.port == 8766 or args.seconds < 10:
        parser.error('Use a separate port (default 18766), and at least 10 seconds')
    # Reject remote contexts: this command is specifically a local acceptance run.
    endpoint = os.environ.get('DOCKER_HOST') or json.loads(docker('context', 'inspect'))[0]['Endpoints']['docker']['Host']
    if not endpoint.startswith(('unix://', 'npipe://')):
        raise RuntimeError('A local Docker context is required')
    engine = json.loads(docker('info', '--format', '{{json .}}'))
    if engine['OSType'] != 'linux':
        raise RuntimeError('Docker engine must run Linux containers')
    from mobile.package_server import main as package
    package()
    archive = ROOT/'mobile/artifacts/server-context.tar.gz'
    print('Building Linux image from reviewed source archive', flush=True)
    with archive.open('rb') as source:
        docker('build', '--platform', 'linux/amd64', '--target', 'base',
               '-f', 'mobile/deploy/Dockerfile', '-t', args.image, '-',
               stdin=source, capture=False, timeout=3600)
    models.mkdir(parents=True, exist_ok=True)
    model_mount = f'type=bind,source={models},target=/models'
    if args.provision:
        docker('run', '--rm', '--user', '0', '--mount', model_mount,
               args.image, 'python', '-m', 'mobile.provision', '--root', '/models', '--download',
               capture=False, timeout=1200)
    docker('run', '--rm', '--mount', model_mount+',readonly', args.image,
           'python', '-m', 'mobile.provision', '--root', '/models', '--verify', capture=False)
    run_id = uuid.uuid4().hex[:12]
    work = ROOT/'mobile/local-data'/('linux-smoke-'+run_id)
    work.mkdir(parents=True)
    data = work/'data'; data.mkdir()
    data_mount = f'type=bind,source={data},target=/data'
    docker('run', '--rm', '--user', '0', '--mount', data_mount,
           args.image, 'chown', '10001:10001', '/data')
    token = secrets.token_urlsafe(32)
    env_file = work/'runtime.env'
    env_file.write_text('HEARVIS_TOKEN='+token+'\nHEARVIS_ALLOW_GOOGLE=0\n', encoding='utf-8')
    env_file.chmod(0o600)
    name = 'hearvis-smoke-'+run_id
    created = False
    report = {'scope':'Linux Docker local real VAD/CED; Google disabled; no phone/glasses',
              'limits':{'cpus':args.cpus,'memory':args.memory,'port':args.port},
              'engine':{'version':engine['ServerVersion'],'os':engine['OperatingSystem'],
                        'kernel':engine['KernelVersion'],'memory_bytes':engine['MemTotal']},
              'fixture_sha256':hashlib.sha256(wav.read_bytes()).hexdigest(),
              'source_archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest()}
    try:
        start = time.monotonic()
        docker('run', '-d', '--name', name, '--cpus', args.cpus, '--memory', args.memory,
               '--read-only', '--tmpfs', '/tmp:size=256m,mode=1777', '--cap-drop', 'ALL',
               '--security-opt', 'no-new-privileges:true', '--env-file', str(env_file),
               '--mount', data_mount, '--mount', model_mount+',readonly',
               '--mount', f'type=bind,source={wav},target=/fixture.wav,readonly',
               '-p', f'127.0.0.1:{args.port}:8766', args.image)
        created = True
        request = urllib.request.Request(f'http://127.0.0.1:{args.port}/health',
                                         headers={'Authorization':'Bearer '+token})
        health = {}
        while time.monotonic()-start < 180:
            try:
                with urllib.request.urlopen(request, timeout=3) as response:
                    health = json.load(response)
                if health.get('ready'): break
            except (OSError, urllib.error.URLError): pass
            if docker('inspect','--format','{{.State.Running}}',name) != 'true':
                raise RuntimeError('Linux container exited before model readiness')
            time.sleep(.5)
        if not health.get('ready'): raise RuntimeError('Linux model readiness timed out')
        report['cold_ready_seconds'] = time.monotonic()-start
        report['image_id'] = docker('inspect','--format','{{.Image}}',name)
        # Inspect app contents, never docker inspect Config.Env (it contains the token).
        inspect_code = "import json,pathlib; print(json.dumps([str(p.relative_to('/app')) for p in pathlib.Path('/app').rglob('*') if p.is_file()]))"
        contents = json.loads(docker('exec',name,'python','-c',inspect_code))
        if any(any(x in p.lower() for x in ('participant_data','human_study','.wav','.env','.venv')) for p in contents):
            raise RuntimeError('Unexpected private-data path in app image')
        report['app_image_files'] = contents
        # This uses the built Linux dependencies, normalizes only the supplied WAV,
        # and exercises an actual WebSocket in the container (not an ASGI double).
        replay_code = (
            "import argparse,asyncio,librosa,soundfile as sf; from mobile.replay import replay; "
            "a,_=librosa.load('/fixture.wav',sr=16000,mono=True); "
            "sf.write('/tmp/replay.wav',a,16000,subtype='PCM_16'); "
            f"asyncio.run(replay(argparse.Namespace(wav='/tmp/replay.wav',url='ws://127.0.0.1:8766/live',seconds={args.seconds})))"
        )
        output = docker('exec',name,'python','-B','-c',replay_code, timeout=args.seconds+180)
        report['replay'] = json.loads(output.splitlines()[-1])
        result = report['replay']
        if result['nonempty_event_counts'].get('environmental_sound',0) < 1:
            raise RuntimeError('Replay returned no nonempty CED HUD label')
        if result['model_metrics']['dropped_frames'] or result['model_metrics']['ced_windows_dropped']:
            raise RuntimeError('Replay dropped audio or CED windows')
        report['passed'] = True
    finally:
        if created:
            report['container_state'] = json.loads(docker('inspect','--format','{{json .State}}',name))
            docker('logs', name, capture=False)
            docker('rm','-f',name)
        env_file.unlink(missing_ok=True)
        (work/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print('Evidence:',work/'result.json',flush=True)
    print('Linux model readiness and real-time WebSocket replay passed',flush=True)


if __name__=='__main__': main()
