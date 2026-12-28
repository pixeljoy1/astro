#!/usr/bin/env python3
"""Builds the run folder name + run_info.txt/json for a finished stack.
usage: make_run_info.py name <target> <lights_dir>            -> prints folder name
       make_run_info.py info <target> <lights_dir> <darks_dir> <out_dir> <stacked_n> <siril_log> <run_ts> <source_dir>"""
import sys, os, re, json, datetime, collections

def scan(lights_dir):
    rows = []
    for f in sorted(os.listdir(lights_dir)):
        if not re.search(r'\.fits?$', f, re.I) or 'stack' in f.lower():
            continue
        m = re.search(r'_(\d+)s(\d+)_', f); d = re.search(r'_(\d{8})-(\d{2})(\d{2})(\d{2})', f)
        if not m or not d:
            continue
        t = datetime.datetime.strptime(d.group(1) + d.group(2) + d.group(3) + d.group(4), '%Y%m%d%H%M%S')
        night = (t - datetime.timedelta(hours=12)).date()      # observing night = date the evening started
        pm = re.search(r'\((\d+)\)_', f)
        if os.environ.get('ONLY_PANELS') and not pm:
            continue
        if not os.environ.get('ONLY_PANELS') and pm:
            continue                       # panel-marked frames belong to a mosaic run, never a normal stack
        if os.environ.get('ONLY_NIGHT') and night.isoformat() != os.environ['ONLY_NIGHT']:
            continue
        w = os.environ.get('EXCLUDE_WINDOW')          # e.g. 01:10-01:45 (clock time of the shot)
        if w:
            a, b = [datetime.datetime.strptime(x, '%H:%M').time() for x in w.split('-')]
            if a <= t.time() < b:
                continue
        rows.append((night, int(m.group(1)), int(m.group(2)), f))
    cnt = collections.Counter((r[1], r[2]) for r in rows)
    return [r for r in rows if cnt[(r[1], r[2])] >= 2]   # single-frame sets are skipped by run_all.sh

def panel_of(f):
    m = re.search(r'\((\d+)\)_', f)
    return int(m.group(1)) if m else None

def dark_for(darks, exp, gain):
    if not os.path.isdir(darks): return None
    fs = sorted(os.listdir(darks))
    m = next((d for d in fs if re.search(r'dark_exp_%d\.0+_gain_%d_' % (exp, gain), d)), None)
    if m: return m
    raw = [d for d in fs if re.match(r'raw_%d s_%d_.*\.fits?$'.replace(' ', '') % (exp, gain), d)]
    return 'master stacked from %d raw darks (raw_%ds_%d_*)' % (len(raw), exp, gain) if len(raw) >= 2 else None

def hm(sec):
    return '%dh%02dm' % (sec // 3600, (sec % 3600) // 60)

def clean(t):
    return t.strip('_ ').replace(' ', '')

def folder_name(target, rows):
    nights = sorted({r[0] for r in rows})
    ns = nights[0].isoformat() if len(nights) == 1 else '%s_to_%s' % (nights[0], nights[-1])
    if os.environ.get('ONLY_PANELS'):
        ns += '_mosaic%dp' % len({panel_of(r[3]) for r in rows})
    return '%s_%s_%dx_%s' % (clean(target), ns, len(rows), hm(sum(r[1] for r in rows)))

if sys.argv[1] == 'select':          # prints "<panel> <file>" lines for the filtered lights
    for r in scan(sys.argv[3]):
        print('%s %s' % (panel_of(r[3]) or 0, r[3]))
    sys.exit()

if sys.argv[1] == 'name':
    print(folder_name(sys.argv[2], scan(sys.argv[3]))); sys.exit()

_, _, target, lights, darks, out, stacked, slog, ts, src = sys.argv
rows = scan(lights); total = sum(r[1] for r in rows)
g = collections.OrderedDict()
for night, exp, gain, f in rows:
    g.setdefault((night, exp, gain, panel_of(f)), []).append(f)
info = {
    'target': clean(target), 'run_timestamp': ts, 'source_folder': src,
    'nights': sorted({r[0].isoformat() for r in rows}),
    'lights_used': len(rows), 'frames_stacked': int(stacked), 'frames_dropped_in_registration': len(rows) - int(stacked),
    'total_integration_all_lights_s': total, 'total_integration_all_lights': hm(total),
    'integration_stacked_estimate': hm(int(total * int(stacked) / len(rows))),
    'sets': [{'night': k[0].isoformat(), 'exposure_s': k[1], 'gain': k[2], 'panel': k[3], 'lights': len(v),
              'dark': dark_for(darks, k[1], k[2])}
             for k, v in g.items()],
    'first_light': rows[0][3], 'last_light': rows[-1][3],
    'excluded': 'FAILED_ folder never read; files containing "stack" ignored' + ('; hazy frames shot %s excluded' % os.environ['EXCLUDE_WINDOW'] if os.environ.get('EXCLUDE_WINDOW') else ''),
    'flats': 'not used (none available)' , 'bias': 'not used (none available)',
    'pipeline': {'debayer': 'RGGB, via calibrate -cfa -equalize_cfa -debayer', 'registration': 'register -2pass + seqapplyreg -framing=cog (homography)',
                 'stack': 'winsorized sigma 3/3, addscale normalisation, noise weighting, rgb equalisation', 'denoise': 'Siril denoise (NL-Bayes, defaults)'},
}
if os.environ.get('ONLY_PANELS'):
    info['pipeline']['registration'] = 'register -2pass (all panels together) + seqapplyreg -framing=max (mosaic canvas)'
    info['pipeline']['stack'] = 'mosaic: winsorized sigma 3/3, addscale normalisation computed on panel overlaps, noise weighting, feathered panel edges, -maximize'
    info['mosaic_panels'] = sorted({panel_of(r[3]) for r in rows})
if os.environ.get('NARROWBAND'):
    info['pipeline'] = {'calibrate': 'dark only, CFA kept (no debayer)', 'extract': 'seqextract_HaOIII -resample=ha (Ha upsampled to full size)',
                        'registration': 'register -2pass + seqapplyreg -framing=cog, per channel; then the two masters are aligned to each other',
                        'stack': 'winsorized sigma 3/3, addscale normalisation, noise weighting, per channel',
                        'background': 'subsky -rbf per channel (clean versions); linear raw masters also kept'}
ver = ''
try:
    ver = re.search(r'siril ([\d.]+)', open(slog, errors='ignore').read()).group(1)
except Exception: pass
info['siril_version'] = ver
json.dump(info, open(os.path.join(out, 'run_info.json'), 'w'), indent=2)
L = ['DWARF STACK RUN', '=' * 60, 'Target:        %s' % info['target'], 'Run:           %s' % ts, 'Source:        %s' % src,
     'Siril:         %s' % ver, 'Nights:        %s' % ', '.join(info['nights']), '',
     'Lights used:   %d   (stacked after registration: %d, dropped: %d)' % (len(rows), int(stacked), len(rows) - int(stacked)),
     'Integration:   %s from all lights used (about %s from stacked frames)' % (info['total_integration_all_lights'], info['integration_stacked_estimate']), '',
     'Sets (night / exposure / gain / lights / dark):']
for s in info['sets']:
    L.append('  %s  %s%3ds  gain %-3d  %4d lights   dark: %s' % (s['night'], ('panel %d  ' % s['panel']) if s['panel'] else '', s['exposure_s'], s['gain'], s['lights'], s['dark'] or 'NONE'))
L += ['', 'First light: %s' % info['first_light'], 'Last light:  %s' % info['last_light'], '',
      'Excluded:  %s' % info['excluded'], 'Flats/bias: not used', '', 'Pipeline:'] + ['  %-13s %s' % (k, v) for k, v in info['pipeline'].items()] + \
     ['', 'Files:', '  *_stacked.fit            linear stack', '  *_stacked_denoised.fit   linear stack after denoise', '  preview_denoised.jpg     auto-stretched preview (not a final edit)', '  siril.log / run.log      full logs']
open(os.path.join(out, 'run_info.txt'), 'w').write('\n'.join(L) + '\n')
