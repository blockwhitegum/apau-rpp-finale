"""Material inventory only. Do not classify unreviewed sounds as actual scratches."""
from source import ROOT, LIB, Project, groups, read, write, sha, ensure, csvfile

def main():
    signals = read(ROOT/'review/opportunities.json')['signals']['scratch']
    inventory = []
    counts = {}
    for code in signals['unassigned']:
        project = Project(code)
        notes = project.select(r'\bSCRATCH$')
        hits = groups(notes, .60)
        path = project.p.relative_to(LIB).as_posix()
        items = []
        for num, group in enumerate(hits,1):
            start = min(n.t for n in group)
            end = max(n.stop for n in group)
            length = end-start
            items.append(dict(code=code, group=num, start_s=round(start,7), release_s=round(end,7),
                duration_s=round(length,7), count=len(group), passes_size_only=len(group)>=4 and length>=.45-1e-7,
                tracks=' / '.join(sorted({n.track for n in group})), first_line=group[0].line,
                last_release_line=max(group,key=lambda n:n.stop).end_line, project=path))
        counts[code]=dict(project=path, sha256=sha(project.p), tracks=sorted(set(n.track for n in notes)),
            groups=len(items), onsets=len(notes), passing=sum(i['passes_size_only'] for i in items),
            largest_group_s=max((i['duration_s'] for i in items), default=None))
        inventory.extend(items)
        ensure(sum(i['count'] for i in items)==len(notes),code)
    target=ROOT/'review'
    csvfile(target/'scratch_inventory.csv',inventory)
    write(target/'scratch_inventory.json',dict(
        scope='Seven remaining primary saves with SCRATCH at end of track name. Size screen only. Times are on the media clock.',
        human=False, is_reference=False, thresholds=dict(min_onsets=4,min_length=.45,gap_greater_than=.6),
        summary=counts, rows=len(inventory), csv_sha256=sha(target/'scratch_inventory.csv')))
    for code,v in counts.items():
        print(code,v['groups'],v['onsets'],v['passing'],v['largest_group_s'],v['tracks'])
if __name__=='__main__':
    main()
