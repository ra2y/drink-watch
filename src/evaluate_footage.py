"""Summarize annotated observation results without running or tuning models."""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path


SPLITS = ('tuning', 'held_out')
ATTENTION = ('attentive', 'looking_away', 'unknown')


def ratio(correct, total):
    return {'correct': correct, 'total': total, 'value': correct / total if total else None}


def binary_metrics(rows):
    if any(not isinstance(row.get(key), bool) for row in rows for key in ('truth', 'observed')):
        raise ValueError('binary observations need boolean truth and observed labels')
    tp = sum(row['truth'] is True and row['observed'] is True for row in rows)
    fp = sum(row['truth'] is False and row['observed'] is True for row in rows)
    fn = sum(row['truth'] is True and row['observed'] is False for row in rows)
    precision_total, recall_total = tp + fp, tp + fn
    return {
        'true_positives': tp,
        'false_positives': fp,
        'false_negatives': fn,
        'precision': ratio(tp, precision_total),
        'recall': ratio(tp, recall_total),
    }


def evaluate_split(sessions):
    drinks, relinks, attention, contacts, handoffs, incidents = [], [], [], [], [], []
    inference_ms = [sample for session in sessions for sample in session.get('inference_ms', [])]
    track_kinds = ('people', 'drinks')
    continuity = {}
    for session in sessions:
        tracks = {kind: defaultdict(list) for kind in track_kinds}
        previous_frame = None
        for frame in session.get('frames', []):
            number = frame['frame']
            if previous_frame is not None and number <= previous_frame:
                raise ValueError(f"frames must increase in session {session['session_id']}")
            previous_frame = number
            for kind in ('people', 'drinks'):
                for item in frame.get(kind, []):
                    if kind == 'drinks':
                        drinks.append(item)
                    tracks[kind][item['truth_id']].append((number, item['track_id']))
        for kind, identities in tracks.items():
            switches = fragmentations = transitions = 0
            for observations in identities.values():
                previous_track = None
                missed = False
                transitions += max(0, len(observations) - 1)
                for _, track in observations:
                    if track is None:
                        missed = True
                        continue
                    if previous_track is not None and track != previous_track:
                        switches += 1
                    if missed:
                        fragmentations += 1
                    previous_track, missed = track, False
            bucket = continuity.setdefault(kind, [0, 0, 0])
            bucket[0] += switches
            bucket[1] += fragmentations
            bucket[2] += transitions
        for relink in session.get('relinks', []):
            kind = relink.get('kind', 'people')
            if kind not in track_kinds or not isinstance(relink.get('correct'), bool):
                raise ValueError('relinks need kind people or drinks and a boolean correct label')
            relinks.append(relink)
        attention.extend(session.get('attention', []))
        contacts.extend(session.get('contacts', []))
        handoffs.extend(session.get('handoffs', []))
        incidents.extend(session.get('incidents', []))

    confusion = {truth: {observed: 0 for observed in ATTENTION} for truth in ATTENTION}
    for item in attention:
        truth, observed = item['truth'], item['observed']
        if truth not in confusion or observed not in ATTENTION:
            raise ValueError('attention labels must be attentive, looking_away, or unknown')
        confusion[truth][observed] += 1
    relink_count = len(relinks)
    false_relinks = sum(not item['correct'] for item in relinks)
    false_relinks_by_kind = {}
    for kind in track_kinds:
        kind_relinks = [item for item in relinks if item.get('kind', 'people') == kind]
        false = sum(not item['correct'] for item in kind_relinks)
        false_relinks_by_kind[kind] = {
            'false': false, 'links': len(kind_relinks),
            'value': false / len(kind_relinks) if kind_relinks else None,
        }
    incident_metrics = binary_metrics(incidents)
    identity_switches, identity_fragmentations = {}, {}
    for kind in track_kinds:
        switches, fragmentations, transitions = continuity.get(kind, (0, 0, 0))
        identity_switches[kind] = {
            'count': switches, 'transitions': transitions,
            'rate': switches / transitions if transitions else None,
        }
        identity_fragmentations[kind] = {
            'count': fragmentations, 'transitions': transitions,
            'rate': fragmentations / transitions if transitions else None,
        }
    return {
        'sessions': len(sessions),
        'inference_cost_ms': {
            'samples': len(inference_ms),
            'total_ms': sum(inference_ms),
            'mean_ms': sum(inference_ms) / len(inference_ms) if inference_ms else None,
        },
        'drink_recall': ratio(sum(item['track_id'] is not None for item in drinks), len(drinks)),
        'identity_switches': identity_switches,
        'identity_fragmentations': identity_fragmentations,
        'false_relinks': {
            'false': false_relinks,
            'links': relink_count,
            'value': false_relinks / relink_count if relink_count else None,
        },
        'false_relinks_by_kind': false_relinks_by_kind,
        'attention': {'confusion': confusion, 'observations': len(attention)},
        'contacts': binary_metrics(contacts),
        'handoffs': binary_metrics(handoffs),
        'incidents': {
            'false_alarms': incident_metrics['false_positives'],
            'misses': incident_metrics['false_negatives'],
            'actual_incidents': incident_metrics['recall']['total'],
            'predicted_incidents': incident_metrics['precision']['total'],
            'false_alarm_rate': ratio(incident_metrics['false_positives'],
                                      len(incidents) - incident_metrics['recall']['total']),
            'miss_rate': ratio(incident_metrics['false_negatives'], incident_metrics['recall']['total']),
        },
    }


def evaluate(document):
    sessions = document.get('sessions')
    if not isinstance(sessions, list):
        raise ValueError('document must contain a sessions list')
    seen = {}
    grouped = {split: [] for split in SPLITS}
    systems_seen = set()
    for session in sessions:
        session_id, split = session.get('session_id'), session.get('split')
        system = session.get('system', 'default')
        if not session_id or split not in grouped:
            raise ValueError('each session needs a session_id and split of tuning or held_out')
        if not isinstance(system, str) or not system:
            raise ValueError('system must be a non-empty name')
        key = (session_id, system)
        if key in seen:
            detail = 'more than one split' if seen[key] != split else 'duplicate session_id and system'
            raise ValueError(f'session {session_id} system {system} appears in {detail}')
        seen[key] = split
        samples = session.get('inference_ms', [])
        if not isinstance(samples, list) or any(
                isinstance(sample, bool) or not isinstance(sample, (int, float)) or
                not math.isfinite(sample) or sample < 0 for sample in samples):
            raise ValueError('inference_ms must be a list of finite nonnegative numbers')
        systems_seen.add(system)
        grouped[split].append(session)
    result = {}
    for split in SPLITS:
        systems = defaultdict(list)
        for session in grouped[split]:
            systems[session.get('system', 'default')].append(session)
        reports = {system: evaluate_split(items) for system, items in systems.items()}
        result[split] = (next(iter(reports.values())) if len(systems_seen) == 1 else
                         {'systems': reports} if reports else evaluate_split([]))
    return {'splits': result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('observations', type=Path, help='JSON observations and annotations')
    parser.add_argument('--output', type=Path, help='write report JSON to this path (default: stdout)')
    args = parser.parse_args()
    report = json.dumps(evaluate(json.loads(args.observations.read_text())), indent=2, sort_keys=True) + '\n'
    if args.output:
        args.output.write_text(report)
    else:
        print(report, end='')


if __name__ == '__main__':
    main()
