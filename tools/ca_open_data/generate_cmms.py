#!/usr/bin/env python3
"""
SYNTHETIC CMMS GENERATOR  --  every output is FAKE (synthetic) test data.
Builds a synthetic asset register + work orders from a treatment-train JSON (see ../trains/*.json and train_template.json).
No real utility, vendor, product, person or cost data is used. Same --seed => byte-identical output.

  python generate_cmms.py --train ../trains/slo.json --seed 20261205 --out out/slo

Hierarchy: L1 site > L2 process area > L3 asset (a unit instance, e.g. 'Primary Clarifier 2' or 'Influent Pump 3') > L4 sub-asset (motor, drive, analyzer...).
Planted quirks (for vocabulary-discovery / data-quality tests) are listed ONLY in SYNTHETIC_quirks_answer_key.json, never in the data files.
"""
import argparse, csv, datetime as dt, hashlib, json, math, os, random, re

GENERATOR_VERSION = '0.1.0'
AREA_NAMES = {'PRE':'Preliminary Treatment','PRI':'Primary Treatment','BIO':'Secondary / Biological Treatment','TERT':'Tertiary Treatment','DIS':'Disinfection',
              'OUT':'Effluent & Outfall','REC':'Recycled Water','STO':'Storage / Equalization','SOL':'Solids Handling'}
# generic placeholders only -- NOT real products
MAKES = ['Make-A','Make-B','Make-C','Make-D','Make-E','Make-F','Make-G','Make-H']
CRAFTS = {'MECH':95.0,'ELEC':105.0,'INST':110.0,'OPS':80.0}   # synthetic $/hr
# kind -> (L3 label, class, [(sub-asset label, class, craft, pm_days, failures_per_year, parts_cost_median)])
CAT = {
 'screen':        ('Bar Screen','Preliminary',[('Drive motor & gearbox','Motor','MECH',180,0.25,1800),('Washer compactor','Conveyor','MECH',90,0.4,2500),('Level sensor','Instrument','INST',365,0.15,600)]),
 'grit':          ('Grit Tank','Preliminary',[('Grit pump','Pump','MECH',90,0.35,3200),('Pump motor','Motor','ELEC',180,0.2,2200),('Classifier drive','Drive','MECH',180,0.2,1500)]),
 'pri_clarifier': ('Primary Clarifier','Clarifier',[('Drive motor & gearbox','Motor','MECH',180,0.15,4500),('Sludge collector mechanism','Mechanism','MECH',365,0.1,9000),('Scum skimmer','Mechanism','MECH',180,0.2,1200),('Sludge pump motor','Motor','ELEC',180,0.2,2400)]),
 'aeration':      ('Aeration Basin','Biological',[('Diffuser grid','Diffuser','MECH',365,0.1,7000),('Mixer motor','Motor','ELEC',180,0.2,2600),('DO probe','Instrument','INST',30,0.8,450)]),
 'sec_clarifier': ('Secondary Clarifier','Clarifier',[('Drive motor & gearbox','Motor','MECH',180,0.15,5200),('Sludge scraper mechanism','Mechanism','MECH',365,0.1,10000),('RAS pump motor','Motor','ELEC',180,0.2,3200),('Scum pump','Pump','MECH',90,0.3,1800)]),
 'mle_bioreactor':('MLE Bioreactor','Biological',[('Mixer motor','Motor','ELEC',180,0.2,3000),('Internal recycle pump motor','Motor','ELEC',180,0.2,3500),('DO probe','Instrument','INST',30,0.8,450),('Diffuser grid','Diffuser','MECH',365,0.1,8000)]),
 'membrane':      ('Membrane Tank','Membrane',[('Membrane cassette','Membrane','MECH',365,0.15,30000),('Permeate pump motor','Motor','ELEC',180,0.2,3800),('Scour blower motor','Motor','ELEC',180,0.2,5200),('Transmembrane pressure sensor','Instrument','INST',180,0.2,700)]),
 'uv':            ('UV Disinfection Channel','Disinfection',[('Lamp bank','UV','ELEC',180,0.5,12000),('Power supply cabinet','Electrical','ELEC',365,0.15,6000),('Wiper system','Mechanism','MECH',90,0.3,1800),('UV transmittance analyzer','Instrument','INST',30,0.6,1400)]),
 'chlor_disinf':  ('Chlorination System','Disinfection',[('Hypochlorite storage tank','Tank','MECH',365,0.05,4000),('Metering pump','Pump','MECH',90,0.5,1600),('Static mixer','Mixer','MECH',365,0.05,900),('Chlorine residual analyzer','Instrument','INST',30,0.7,1200)]),
 'dechlor':       ('Dechlorination System','Disinfection',[('Bisulfite storage tank','Tank','MECH',365,0.05,3500),('Metering pump','Pump','MECH',90,0.5,1600),('Residual analyzer','Instrument','INST',30,0.7,1200)]),
 'filter':        ('Tertiary Filter','Filtration',[('Media bed','Media','MECH',730,0.05,15000),('Backwash pump motor','Motor','ELEC',180,0.2,3000),('Valve actuator','Actuator','INST',180,0.3,1100),('Effluent turbidimeter','Instrument','INST',30,0.6,1500)]),
 'reaeration':    ('Reaeration Structure','Effluent',[('Blower motor','Motor','ELEC',180,0.2,3000),('DO probe','Instrument','INST',30,0.8,450)]),
 'pump_station':  ('Pump','Pump',[('Motor','Motor','ELEC',180,0.2,3500),('Variable frequency drive','Electrical','ELEC',365,0.15,4200),('Seal & coupling','Mechanical','MECH',90,0.4,1400)]),
 'thickener':     ('Thickener','Solids',[('Drive motor','Motor','ELEC',180,0.2,3000),('Polymer feed pump','Pump','MECH',90,0.4,1500),('Screw / drum assembly','Mechanism','MECH',365,0.15,9000)]),
 'digester':      ('Anaerobic Digester','Solids',[('Mixer / recirculation pump motor','Motor','ELEC',180,0.2,4200),('Heat exchanger','Heat Exchanger','MECH',365,0.1,7000),('Gas flow meter','Instrument','INST',180,0.2,1400),('Pressure relief valve','Valve','MECH',365,0.05,1800)]),
 'press':         ('Dewatering Press','Solids',[('Drive motor','Motor','ELEC',180,0.2,3200),('Belt / screw assembly','Mechanism','MECH',180,0.4,6000),('Polymer feed pump','Pump','MECH',90,0.4,1500),('Wash water pump','Pump','MECH',90,0.3,1800)]),
 'odor':          ('Odor Control Unit','Odor',[('Fan motor','Motor','ELEC',180,0.15,2800),('Media bed','Media','MECH',730,0.05,12000),('Chemical feed pump','Pump','MECH',90,0.3,1400)]),
 'pond':          ('Pond / Basin','Storage',[('Level sensor','Instrument','INST',180,0.2,700),('Transfer pump motor','Motor','ELEC',365,0.15,3500)]),
 'storage_tank':  ('Storage Tank / Structure','Storage',[('Level sensor','Instrument','INST',180,0.2,700),('Mixer / valve actuator','Mechanical','MECH',365,0.1,2200)]),
 'outfall':       ('Outfall / Discharge Pipeline','Effluent',[('Flow meter','Instrument','INST',180,0.2,3000),('Isolation valve actuator','Actuator','INST',365,0.1,1800)]),
}
CM_TEXT = {'Motor':['Replace failed bearings','Rewind/replace motor after overheating alarm','Tighten loose conduit and re-megger'],
 'Pump':['Replace worn impeller','Repack/replace mechanical seal','Clear partial blockage, reset'],
 'Instrument':['Replace drifting sensor','Recalibrate after failed check','Replace damaged cable'],
 'Mechanism':['Replace worn chain/wear shoes','Realign and re-lubricate','Weld repair of bracket'],
 'default':['Investigate alarm and repair','Replace worn part','Adjust and test']}
PM_TEXT = {'Instrument':'Calibration check against reference','Motor':'Motor inspection, lubrication, vibration reading','Pump':'Pump inspection, seal check, lubrication','default':'Scheduled preventive maintenance inspection'}

def stable_int(*parts):
    return int(hashlib.sha256('|'.join(map(str, parts)).encode()).hexdigest()[:8], 16)
def d2s(d): return d.isoformat() if d else ''
def variants(name, n):
    """name-style variants of an asset name, as different users/systems might type them"""
    base = name
    v = [base, base.upper(), re.sub(r'\bClarifier\b','Clar.',base), re.sub(r'\b(\w+) (\d)$',r'\1 #\2',base), re.sub(r'Primary','Prim',base), re.sub(r'Secondary','Sec',base),
         re.sub(r'\bPump\b','Pmp',base), re.sub(r'\s+(\d)$',r'-\1',base), base.replace(' ','')]
    out = []
    for x in v:
        if x not in out and x != base: out.append(x)
    return out

def generate(train, seed, start, end):
    rng = random.Random(seed)
    P = train; site = P['short']
    design = P['flows']['design_adwf_mgd']
    plant_lo, plant_hi = P['era']['plant']; up_lo, up_hi = P['era']['upgrade']
    assets = []; links = []; counters = {}
    def new_id(area, lvl):
        counters[(area, lvl)] = counters.get((area, lvl), 0) + 1
        return f"SYN-{site}-{area}-{counters[(area,lvl)]:04d}" if lvl == 3 else None
    def add(**kw):
        kw.setdefault('alt_name',''); kw.setdefault('monitoring_point',''); kw.setdefault('retire_year',''); kw.setdefault('status','Active')
        assets.append(kw); return kw
    root = add(asset_id=f"SYN-{site}-SITE", parent_id='', level=1, process_area='SITE', asset_name=P['site'] + ' (SYNTHETIC REGISTER)', asset_class='Site', install_year=plant_lo,
               make='', model='', nameplate='', criticality=5, criticality_basis='site root', permit_unit_id='', source_basis='n/a')
    area_ids = {}
    def area_node(a):
        if a not in area_ids:
            n = add(asset_id=f"SYN-{site}-{a}", parent_id=root['asset_id'], level=2, process_area=a, asset_name=AREA_NAMES.get(a, a), asset_class='Process Area', install_year=plant_lo,
                    make='', model='', nameplate='', criticality=4, criticality_basis='process area', permit_unit_id='', source_basis='n/a')
            area_ids[a] = n['asset_id']
        return area_ids[a]
    def era_year(u, force_new=False):
        if u.get('install_era'): lo, hi = u['install_era']
        elif force_new or u['area'] in ('TERT',) or u['count_basis'] == 'planned': lo, hi = up_lo, up_hi
        else:
            lo, hi = (plant_lo, plant_hi) if rng.random() < 0.65 else (up_lo, up_hi)
        return rng.randint(lo, hi)
    def crit_for(u, lvl, parent_crit=None, cls=''):
        if lvl == 3:
            if u['kind'] in ('chlor_disinf','uv','dechlor','outfall'): return 5, 'disinfection/discharge path (permit compliance point)'
            if u['kind'] in ('pri_clarifier','sec_clarifier','aeration','mle_bioreactor','membrane','filter'): return 4, 'core treatment process'
            if u['kind'] in ('pump_station','screen','grit'): return 4 if u['area'] in ('PRE','OUT') else 3, 'hydraulic path / protects downstream'
            if u['kind'] in ('thickener','digester','press','odor'): return 3, 'solids handling (storage buffer available)'
            return 2, 'storage / non-critical'
        return max(1, min(5, parent_crit - (1 if cls in ('Instrument','Valve','Actuator') and parent_crit < 5 else (0 if cls == 'Instrument' else 1)))), 'inherited from parent, adjusted by component type'
    def nameplate(kind, label):
        gpm = design * 694.0
        if kind == 'pump_station':
            q = gpm * (1.5 if 'Influent' in label else 1.2) / max(1, 3)
            hp = max(5, int(round(q * 40 / (3960 * 0.65) / 5.0) * 5))
            return f"approx {int(round(q,-1))} gpm, {hp} hp (synthetic)"
        if kind in ('pri_clarifier','sec_clarifier'): return f"approx diameter {int(40 + design*6)} ft (synthetic)"
        if kind in ('aeration','mle_bioreactor'): return f"approx volume {int(design*0.18*1000)}k gal (synthetic)"
        if kind == 'digester': return f"approx volume {int(design*0.2*1000)}k gal (synthetic)"
        return 'synthetic'
    def sub_assets(parent, u, lvl_parent_crit, cat):
        for (lab, cls, craft, pm, fpy, parts) in cat[2]:
            i = counters.get(('sub', parent['asset_id']), 0) + 1; counters[('sub', parent['asset_id'])] = i
            yr = max(parent['install_year'], parent['install_year'] + (rng.randint(0, 6) if rng.random() < 0.35 else 0))
            if yr > 2024: yr = 2024
            c, cb = crit_for(u, 4, lvl_parent_crit, cls)
            sa = add(asset_id=f"{parent['asset_id']}-S{i:02d}", parent_id=parent['asset_id'], level=4, process_area=parent['process_area'], asset_name=f"{parent['asset_name']} - {lab}", asset_class=cls,
                     install_year=yr, make=rng.choice(MAKES), model=f"{cls[:3].upper()}-{rng.choice([100,150,200,250,300,400])}", nameplate='synthetic', criticality=c, criticality_basis=cb,
                     permit_unit_id=u['id'], source_basis='synthetic subcomponent (not in permit)', _craft=craft, _pm=pm, _fpy=fpy, _parts=parts)
            if cls == 'Instrument' and parent.get('monitoring_point'): sa['monitoring_point'] = parent['monitoring_point']
    for u in P['units']:
        cat = CAT.get(u['kind'])
        if not cat or u['status'] == 'Planned': continue
        area = area_node(u['area']); n = int(u['count'])
        status = 'Retired' if u['status'] == 'Retired' else 'Active'
        label = cat[0]
        base_name = re.sub(r'^RETIRED:\s*', '', u['name'])
        for k in range(1, n + 1):
            if u['kind'] == 'pump_station':
                st = re.sub(r'\s*(\(.*|pump station|station|pumps?)\s*$', '', base_name, flags=re.I).strip() or 'Pump'
                nm = f"{st} Pump {k}"
            else:
                counters[('kindn', u['kind'])] = counters.get(('kindn', u['kind']), 0) + 1
                nm = f"{label} {counters[('kindn', u['kind'])]}"
            yr = era_year(u)
            ret = ''
            if status == 'Retired': ret = rng.randint(up_lo, up_hi); yr = rng.randint(plant_lo - 10, plant_lo + 5)
            c, cb = crit_for(u, 3)
            a = add(asset_id=new_id(u['area'], 3), parent_id=area, level=3, process_area=u['area'], asset_name=nm, asset_class=cat[1], install_year=yr, retire_year=ret, status=status,
                    make=rng.choice(MAKES), model=f"{u['kind'][:4].upper()}-{rng.choice([100,150,200,250,300,400])}", nameplate=nameplate(u['kind'], nm), criticality=c, criticality_basis=cb,
                    permit_unit_id=u['id'], source_basis=f"permit train count_basis={u['count_basis']}", monitoring_point='|'.join(u['monitoring_points']) if u['monitoring_points'] and k == 1 else '', _craft='MECH', _pm=365, _fpy=0.1, _parts=1500)
            if u['monitoring_points'] and k == 1:
                for mp in u['monitoring_points']: links.append(dict(asset_id=a['asset_id'], permit_code=mp, link_type='process unit upstream of / at monitoring point'))
            if status == 'Active': sub_assets(a, u, c, cat)
    # instruments at permit monitoring locations
    mon_instr = []
    def inst(code, label, cls='Instrument', craft='INST', pm=30, fpy=0.5, parts=1400, area=None):
        a_ = area or next((m['process_area'] for m in P['monitoring'] if m['code'] == code), 'OUT') or 'OUT'
        parent = area_node(a_)
        counters[('inst', code)] = counters.get(('inst', code), 0) + 1
        a = add(asset_id=f"SYN-{site}-INS-{code}-{counters[('inst', code)]:02d}", parent_id=parent, level=3, process_area=a_, asset_name=f"{label} @ {code}", asset_class=cls, install_year=rng.randint(up_lo - 4, up_hi),
                make=rng.choice(MAKES), model=f"INS-{rng.choice([100,200,300])}", nameplate='synthetic', criticality=5 if code.startswith('EFF') else 3, criticality_basis='permit compliance monitoring instrument',
                monitoring_point=code, permit_unit_id='', source_basis='permit monitoring location (Table E-1) + synthetic instrument', _craft=craft, _pm=pm, _fpy=fpy, _parts=parts)
        links.append(dict(asset_id=a['asset_id'], permit_code=code, link_type='instrument serving monitoring point')); mon_instr.append(a); return a
    for m in P['monitoring']:
        c = m['code']
        if c.startswith('INF'): inst(c, 'Influent flow meter', fpy=0.2, parts=3500, pm=180); inst(c, 'Composite sampler', fpy=0.4, parts=2500, pm=90)
        elif c.startswith('EFF') or c.startswith('REC') or c.startswith('FIL') or c.startswith('WTL-001'):
            if any(x in c for x in ('EFF-001', 'EFF-001A', 'EFF-001D')) or c == 'FIL-001': inst(c, 'Composite sampler', fpy=0.4, parts=2500, pm=90)
            if c in ('EFF-001', 'EFF-001A', 'EFF-002', 'REC-001'): inst(c, 'pH / temperature analyzer', fpy=0.6, parts=1100)
            if c in ('EFF-001', 'EFF-001D', 'EFF-001A', 'EFF-002'): inst(c, 'Chlorine residual analyzer', fpy=0.7, parts=1400)
            if c in ('EFF-001', 'EFF-001B'): inst(c, 'Effluent flow meter', fpy=0.2, parts=3500, pm=180)
    # ---- planted quirks on assets
    quirks = []
    act = [a for a in assets if a['level'] >= 3 and a['status'] == 'Active']
    # Q-NAMEVAR: alternate / inconsistent names across systems
    l3 = [a for a in assets if a['level'] == 3 and a['status'] == 'Active' and not a['asset_id'].startswith(f"SYN-{site}-INS")]
    for a in rng.sample(l3, min(6, len(l3))):
        vs = variants(a['asset_name'], 1)
        if vs: a['alt_name'] = rng.choice(vs); quirks.append(dict(type='name_variant', asset_id=a['asset_id'], detail=f"canonical '{a['asset_name']}' also known as '{a['alt_name']}'"))
    # Q-DUP: duplicate asset records (same equipment registered twice with different IDs/names)
    dup_src = rng.sample([a for a in l3 if a['level'] == 3], min(2, len(l3)))
    for a in dup_src:
        d = dict(a); d['asset_id'] = a['asset_id'] + '-DUP'; vs = variants(a['asset_name'], 1) or [a['asset_name'] + ' (copy)']
        d['asset_name'] = vs[0]; d['alt_name'] = ''; d['source_basis'] = 'DUPLICATE RECORD (planted quirk)'
        d['_dup_of'] = a['asset_id']; assets.append(d)
        quirks.append(dict(type='duplicate_asset', asset_id=d['asset_id'], duplicate_of=a['asset_id'], detail='same equipment registered twice; work orders split across both ids'))
    # Q-NOMON: instrument/analyzer with no monitoring point
    nm = [a for a in mon_instr if 'analyzer' in a['asset_name']]
    for a in rng.sample(nm, min(2, len(nm))):
        a['monitoring_point'] = ''; quirks.append(dict(type='asset_without_monitoring_point', asset_id=a['asset_id'], detail=f"{a['asset_name']}: monitoring_point left blank (should serve {a['asset_name'].split('@ ')[-1]})"))
        links[:] = [l for l in links if l['asset_id'] != a['asset_id']]
    # ---- work orders
    wos = []; n_wo = 0
    d0 = dt.date.fromisoformat(start); d1 = dt.date.fromisoformat(end); span = (d1 - d0).days
    def wid():
        nonlocal n_wo; n_wo += 1; return f"SYN-WO-{site}-{n_wo:05d}"
    def money(v): return round(v, 2)
    for a in assets:
        if a['level'] < 3 or a.get('_dup_of'): continue
        life_end = dt.date(int(a['retire_year']), 6, 30) if a['retire_year'] else d1
        inst_date = dt.date(min(int(a['install_year']), 2025), 1, 1)
        pm = a.get('_pm', 365); craft = a.get('_craft', 'MECH'); fpy = a.get('_fpy', 0.1); parts_med = a.get('_parts', 1500)
        if a['level'] == 3 and a['asset_class'] not in ('Instrument',) and not a['asset_id'].startswith(f"SYN-{site}-INS"):
            pm, fpy = 365, 0.1
        cur = d0 + dt.timedelta(days=rng.randint(0, min(pm, span)))
        while cur <= d1:
            if cur >= inst_date and cur <= life_end:
                hrs = round(rng.uniform(0.5, 3.0) * (1 if pm <= 90 else 1.5), 1); lab = money(hrs * CRAFTS[craft]); parts = money(rng.lognormvariate(math.log(max(parts_med * 0.03, 20)), 0.6)) if rng.random() < 0.4 else 0.0
                wos.append(dict(wo_id=wid(), asset_id=a['asset_id'], wo_type='PM', priority=4, opened=cur, closed=cur + dt.timedelta(days=rng.randint(0, 6)), craft=craft, labor_hours=hrs, labor_cost=lab, parts_cost=parts, contractor_cost=0.0,
                                description=PM_TEXT.get(a['asset_class'], PM_TEXT['default']) + f" ({pm}-day interval)"))
            cur += dt.timedelta(days=pm + rng.randint(-int(pm * 0.1), int(pm * 0.15)))
        age = max(0, 2025 - int(a['install_year'])); rate = fpy * (1 + min(age, 30) / 15.0) * (0.6 + 0.2 * a['criticality'])
        n_cm = 0; t = 0.0
        # Poisson-ish via exponential gaps (years)
        while True:
            t += rng.expovariate(rate) if rate > 0 else 99
            when = d0 + dt.timedelta(days=int(t * 365.25))
            if when > d1: break
            if when < inst_date or when > life_end: continue
            hrs = round(rng.lognormvariate(math.log(4), 0.7), 1); lab = money(hrs * CRAFTS[craft]); parts = money(rng.lognormvariate(math.log(parts_med * 0.5), 0.8))
            contr = money(rng.lognormvariate(math.log(4000), 0.7)) if rng.random() < 0.08 else 0.0
            txt = rng.choice(CM_TEXT.get(a['asset_class'], CM_TEXT['default']))
            wos.append(dict(wo_id=wid(), asset_id=a['asset_id'], wo_type='CM', priority=rng.choice([1, 2, 2, 3, 3]), opened=when, closed=when + dt.timedelta(days=rng.randint(0, 18)), craft=craft, labor_hours=hrs, labor_cost=lab,
                            parts_cost=parts, contractor_cost=contr, description=txt))
    # dup assets get a share of the WOs of their source (split history)
    for d in [x for x in assets if x.get('_dup_of')]:
        src = [w for w in wos if w['asset_id'] == d['_dup_of']]
        for w in rng.sample(src, min(len(src), max(1, len(src) // 2))): w['asset_id'] = d['asset_id']
    # asset_ref_text variants (how the tech typed the asset) -- name-variant quirk at WO level
    byid = {a['asset_id']: a for a in assets}
    for w in wos:
        a = byid[w['asset_id']]; w['asset_ref_text'] = a['asset_name']
        if rng.random() < 0.12:
            vs = variants(a['asset_name'], 1)
            if vs: w['asset_ref_text'] = rng.choice(vs)
    nv = sum(1 for w in wos if w['asset_ref_text'] != byid[w['asset_id']]['asset_name'])
    quirks.append(dict(type='work_order_name_variants', count=nv, detail='wo.asset_ref_text differs from register asset_name (typed variants: case, abbreviations, #n, dashes)'))
    # dangling WOs
    for i in range(3):
        base = rng.choice([w for w in wos if w['wo_type'] == 'CM'])
        w = dict(base); w['wo_id'] = wid(); w['asset_id'] = f"SYN-{site}-{rng.choice(['OLD','XX','TMP'])}-{rng.randint(1000,9999)}"; w['asset_ref_text'] = 'decommissioned / unknown asset'; w['description'] += ' (asset id not found)'
        wos.append(w); quirks.append(dict(type='dangling_work_order', wo_id=w['wo_id'], asset_id=w['asset_id'], detail='asset_id does not exist in register'))
    # work after retirement
    ret = [a for a in assets if a['status'] == 'Retired']
    for a in ret[:2]:
        base = rng.choice([w for w in wos if w['wo_type'] == 'CM'])
        w = dict(base); w['wo_id'] = wid(); w['asset_id'] = a['asset_id']; w['asset_ref_text'] = a['asset_name']; w['opened'] = dt.date(int(a['retire_year']) + 1, 3, 15); w['closed'] = w['opened'] + dt.timedelta(days=3)
        if w['opened'] > d1: w['opened'] = d1 - dt.timedelta(days=5); w['closed'] = d1
        w['description'] = 'Work logged against retired/removed asset'; wos.append(w)
        quirks.append(dict(type='work_order_after_asset_retired', wo_id=w['wo_id'], asset_id=a['asset_id'], detail=f"opened {w['opened']} after retire_year {a['retire_year']}"))
    # date / cost anomalies
    cand = [w for w in wos if w['wo_type'] == 'CM' and byid.get(w['asset_id'])]
    for w in rng.sample(cand, min(2, len(cand))):
        w['closed'] = w['opened'] - dt.timedelta(days=rng.randint(1, 20)); quirks.append(dict(type='closed_before_opened', wo_id=w['wo_id']))
    bad_tot = rng.sample(cand, min(3, len(cand)))
    for w in wos:
        w['total_cost'] = money(w['labor_cost'] + w['parts_cost'] + w['contractor_cost'])
    for w in bad_tot:
        w['total_cost'] = money(w['total_cost'] * rng.choice([0.5, 1.25, 2.0])); quirks.append(dict(type='total_cost_not_sum_of_components', wo_id=w['wo_id']))
    for w in wos: w['status'] = 'Closed'
    for w in wos:
        if w['closed'] > d1: w['status'] = 'Open'; w['closed'] = None
    # permit locations without any asset (natural gaps from the permit)
    served = {l['permit_code'] for l in links}
    for m in P['monitoring']:
        if m['code'] not in served:
            quirks.append(dict(type='permit_location_without_asset', permit_code=m['code'], detail=f"{m['type']}: no asset in register serves this monitoring location (field/grab sample or not yet built)"))
    wos.sort(key=lambda w: (w['opened'], w['wo_id']))
    return assets, wos, links, quirks

def write(out, P, seed, assets, wos, links, quirks, args):
    os.makedirs(out, exist_ok=True)
    acols = ['synthetic','asset_id','parent_id','level','process_area','asset_name','alt_name','asset_class','status','install_year','retire_year','make','model','nameplate','criticality','criticality_basis','monitoring_point','permit_unit_id','source_basis']
    with open(f'{out}/SYNTHETIC_assets.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, acols, extrasaction='ignore'); w.writeheader()
        for a in assets: a = dict(a); a['synthetic'] = 'SYNTHETIC'; w.writerow(a)
    wcols = ['synthetic','wo_id','asset_id','asset_ref_text','wo_type','priority','status','opened','closed','craft','labor_hours','labor_cost','parts_cost','contractor_cost','total_cost','description']
    with open(f'{out}/SYNTHETIC_work_orders.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, wcols, extrasaction='ignore'); w.writeheader()
        for x in wos:
            x = dict(x); x['synthetic'] = 'SYNTHETIC'; x['opened'] = d2s(x['opened']); x['closed'] = d2s(x['closed']); w.writerow(x)
    with open(f'{out}/SYNTHETIC_asset_monitoring_links.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, ['synthetic','asset_id','permit_code','link_type']); w.writeheader()
        for l in links: l = dict(l); l['synthetic'] = 'SYNTHETIC'; w.writerow(l)
    json.dump(dict(synthetic=True, note='ANSWER KEY - lists planted data-quality quirks. Not part of the data a vocabulary agent should see.', plant=P['short'], seed=seed, quirks=quirks), open(f'{out}/SYNTHETIC_quirks_answer_key.json', 'w'), indent=1)
    open(f'{out}/SYNTHETIC_README.txt', 'w').write(
        "*** SYNTHETIC DATA - NOT REAL ***\n"
        f"Plant template: {P['site']} (order {P['order']}). Generated by generate_cmms.py v{GENERATOR_VERSION}, seed={seed}.\n"
        "The asset list is derived from the PUBLIC permit's described treatment train; all IDs, makes, models, install years, criticality, work orders, costs and dates are FABRICATED.\n"
        "They do not describe the real utility's equipment, maintenance history, spend or condition. Makes/models are generic placeholders, not products.\n"
        "Do not cite, publish or use this as evidence about any real facility.\n")
    files = ['SYNTHETIC_assets.csv', 'SYNTHETIC_work_orders.csv', 'SYNTHETIC_asset_monitoring_links.csv', 'SYNTHETIC_quirks_answer_key.json', 'SYNTHETIC_README.txt']
    man = dict(synthetic=True, generator_version=GENERATOR_VERSION, seed=seed, train=os.path.basename(args.train), window=[args.start, args.end],
               counts=dict(assets=len(assets), assets_by_level={str(l): sum(1 for a in assets if a['level'] == l) for l in (1, 2, 3, 4)}, retired=sum(1 for a in assets if a['status'] == 'Retired'),
                           work_orders=len(wos), wo_pm=sum(1 for w in wos if w['wo_type'] == 'PM'), wo_cm=sum(1 for w in wos if w['wo_type'] == 'CM'), links=len(links), quirks=len(quirks),
                           total_cost_usd_synthetic=round(sum(w['total_cost'] for w in wos), 2)),
               sha256={fn: hashlib.sha256(open(f'{out}/{fn}', 'rb').read()).hexdigest() for fn in files})
    json.dump(man, open(f'{out}/SYNTHETIC_manifest.json', 'w'), indent=1)
    return man

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--train', required=True); ap.add_argument('--seed', type=int, default=20261205); ap.add_argument('--out', required=True)
    ap.add_argument('--start', default='2023-01-01'); ap.add_argument('--end', default='2025-12-31'); args = ap.parse_args()
    P = json.load(open(args.train))
    assets, wos, links, quirks = generate(P, args.seed, args.start, args.end)
    m = write(args.out, P, args.seed, assets, wos, links, quirks, args)
    print(json.dumps(m['counts']))
