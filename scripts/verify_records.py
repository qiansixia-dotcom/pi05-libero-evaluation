import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'records' / 'benchmark-20261121T122455Z'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_episode(directory, episode):
    for field in ('video', 'actions'):
        path = directory / episode[field]
        require(path.resolve().is_relative_to(ARCHIVE.resolve()), f'Unsafe path: {path}')
        require(path.is_file() and path.stat().st_size > 0, f'Missing or empty {field}: {path}')
    video = directory / episode['video']
    with video.open('rb') as stream:
        require(stream.read(12)[4:8] == b'ftyp', f'Invalid MP4 header: {video}')
    actions = directory / episode['actions']
    lines = actions.read_text().splitlines()
    require(len(lines) == episode['steps'], f'Action count mismatch: {actions}')
    for index, line in enumerate(lines):
        record = json.loads(line)
        require(record['step'] == index, f'Action step mismatch: {actions}:{index + 1}')
        require(len(record['action']) == 7, f'Invalid action dimensions: {actions}:{index + 1}')
        require(all(math.isfinite(value) for value in record['action']), f'Nonfinite action: {actions}:{index + 1}')


def main():
    manifest = json.loads((ROOT / 'RECORDS_SHA256.json').read_text())
    expected_paths = set(manifest['files'])
    actual_paths = {
        str(path.relative_to(ROOT))
        for directory in (ROOT / 'records', ROOT / 'assets')
        for path in directory.rglob('*')
        if path.is_file()
    }
    require(actual_paths == expected_paths, 'Archived file list differs from the integrity manifest')
    for name, expected in manifest['files'].items():
        path = ROOT / name
        require(path.resolve().is_relative_to(ROOT), f'Unsafe manifest path: {name}')
        with path.open('rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        require(actual == expected, f'File-integrity mismatch: {name}')
    reports = sorted(ARCHIVE.glob('*/task_*/*/results.json'))
    require(len(reports) == 50, f'Expected 50 task reports; found {len(reports)}')
    suites = {}
    sensitivity = []
    benchmark_episodes = 0
    for path in reports:
        report = json.loads(path.read_text())
        require(report['mode'] == 'pi05_policy', f'Non-policy run: {path}')
        require(report['status'] == 'completed', f'Incomplete run: {path}')
        variant = path.relative_to(ARCHIVE).parts[0]
        episodes = report['episodes']
        benchmark_episodes += len(episodes)
        expected_count = 5 if variant.startswith('main_') else 2
        require(len(episodes) == expected_count, f'Episode-count mismatch: {path}')
        require([episode['initial_state_index'] for episode in episodes] == list(range(expected_count)), f'Initial-state mismatch: {path}')
        for episode in episodes:
            check_episode(path.parent, episode)
        if variant.startswith('main_'):
            suites.setdefault(report['suite'], []).extend(episodes)
        else:
            require(variant == 'sensitivity_replan1', f'Unknown variant: {variant}')
            sensitivity.extend(episodes)
    expected_successes = {'libero_spatial': 47, 'libero_object': 49, 'libero_goal': 48, 'libero_10': 46}
    require(set(suites) == set(expected_successes), 'Main suite list differs')
    for name, successes in expected_successes.items():
        episodes = suites[name]
        require(len(episodes) == 50, f'Expected 50 episodes for {name}')
        require(sum(episode['success'] is True for episode in episodes) == successes, f'Success count mismatch: {name}')
    require(benchmark_episodes == 220, 'Expected 220 benchmark episodes')
    require(len(sensitivity) == 20 and all(episode['success'] is True for episode in sensitivity), 'Sensitivity result mismatch')
    summary = json.loads((ARCHIVE / 'summary.json').read_text())
    require(summary['main_overall']['episodes'] == 200, 'Summary episode-count mismatch')
    require(summary['main_overall']['successes'] == 190, 'Summary success-count mismatch')
    demo_path = ARCHIVE / 'pi05-pick-place-20261121T120238.990392Z' / 'results.json'
    demo = json.loads(demo_path.read_text())
    require(len(demo['episodes']) == 3, 'Expected three separate demo episodes')
    for episode in demo['episodes']:
        check_episode(demo_path.parent, episode)
    print(f'File hashes verified: {len(expected_paths)} files')
    print('Main evaluation: 40 tasks, 200 episodes, 190 successes (95%)')
    print('Sensitivity comparison: 20 episodes, 20 successes')
    print('Separate demonstration: 3 episodes; all episode videos and action records present')


if __name__ == '__main__':
    main()
