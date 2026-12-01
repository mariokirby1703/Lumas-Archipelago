"""Import the checkpoint logic table exported from Sheets."""
import argparse
import csv
import json
from pathlib import Path


COLUMNS = ('Checkpoint ID', 'World', 'Act', 'Checkpoint', 'Normal Logic', 'Movement Logic',
           'Advanced Normal Logic', 'Advanced Movement Logic', 'Notes', 'Mission', 'Object ID',
           'Instance', 'Layer', 'X', 'Y', 'Z')


def routes(text, advanced=False):
    text = text.strip()
    if not text:
        return [] if advanced else None
    result = []
    for alternative in text.split('|'):
        alternative = alternative.strip()
        if not alternative:
            raise ValueError('Empty alternative; use none for an unrestricted route')
        result.append([] if alternative.casefold() == 'none' else
                      [token.strip() for token in alternative.split('+')])
    from ..checkpoints import validate_routes
    validate_routes(result)
    return result


def import_logic(source, destination=None):
    from ..world_constants import load_data
    document = json.loads(json.dumps(load_data('checkpoints.json')))
    catalog = {row['key']: row for row in document['checkpoints']}
    seen = set()
    with Path(source).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(COLUMNS):
            raise ValueError('Unexpected checkpoint CSV columns')
        for entry in reader:
            key = entry['Checkpoint ID']
            if key not in catalog or key in seen:
                raise ValueError('Unknown or duplicate checkpoint: ' + key)
            seen.add(key)
            row = catalog[key]
            if (entry['Mission'] != row['mission'] or entry['Layer'].zfill(2) != row['layer']
                    or int(entry['Object ID']) != row['object_id'] or int(entry['Instance']) != row['instance']):
                raise ValueError('Checkpoint identity was changed: ' + key)
            for column, field in (('Normal Logic','normal'), ('Movement Logic','movement'),
                                  ('Advanced Normal Logic','advanced_normal'),
                                  ('Advanced Movement Logic','advanced_movement')):
                row[field] = routes(entry[column], advanced=field.startswith('advanced_'))
            row['notes'] = entry['Notes']
    if seen != set(catalog):
        raise ValueError('Checkpoint CSV is missing rows')
    target = Path(destination) if destination else Path(__file__).parents[1]/'data/checkpoints.json'
    temporary = target.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(document, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    temporary.replace(target)
    return document


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    document = import_logic(args.csv, args.output)
    print(f"Imported {len(document['checkpoints'])} checkpoints")
