"""Score complete entity sets including singletons and blocked-out matches."""


def evaluate(db, part, thresholds, unique=True):
    db.execute(
        """create or replace temp table ranked as
        select sid,cid,score,label,row_number() over(partition by cid order by score desc,sid) winner
        from scores where part=?""",
        [part],
    )
    db.execute(
        """create or replace temp table totals as
        select id sid,count(g.cid) actual from records r left join truth g on r.id=g.sid
        where ref and part=? group by id""",
        [part],
    )
    if not db.sql("select count(*) from totals").fetchone()[0]:
        raise ValueError(f"Empty {part} split. More labeled records required.")
    actual = db.sql("select sum(actual) from totals").fetchone()[0]
    hits, pairs = db.sql(
        "select coalesce(sum(label),0),count(*) from ranked"
    ).fetchone()
    results = []
    for t in thresholds:
        row = db.execute(
            """
            with pred as (select sid,count(*) n,sum(label) tp from ranked
              where score>=? and (winner=1 or not ?) group by sid)
            select count(*), avg(case when actual+coalesce(n,0)=0 then 1
                   else 1.25*coalesce(tp,0)/(.25*actual+coalesce(n,0)) end),
                   coalesce(sum(tp),0),coalesce(sum(n),0)
            from totals left join pred using(sid)""",
            [float(t), unique],
        ).fetchone()
        count, f, tp, predicted = row
        results.append(
            dict(
                threshold=float(t),
                macro_f05=f,
                precision=tp / max(1, predicted),
                recall=tp / max(1, actual),
                entities=count,
                candidates=pairs,
                blocking_recall=hits / max(1, actual),
                false_positives=predicted - tp,
                missed=actual - tp,
            )
        )
    return results
