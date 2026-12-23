import subprocess,re,duckdb
O='https://overturemaps-us-west-2.s3.amazonaws.com'
x=subprocess.run(['curl','-s',O+'/?list-type=2&delimiter=/&prefix=release/'],capture_output=True,text=True).stdout
rel=sorted(set(re.findall(r'release/(20[^/<]+)/',x)))[-1]; print(rel)
import pyarrow.dataset as ds, pyarrow.fs as fs, pyarrow.compute as pc
f=fs.S3FileSystem(anonymous=True,region='us-west-2')
import pyarrow.parquet as pq
b=(6.40,45.22,6.75,45.48)
for th,ty in [('base','land_use'),('base','land'),('base','infrastructure')]:
    d=ds.dataset(f'overturemaps-us-west-2/release/{rel}/theme={th}/type={ty}/',filesystem=f,format='parquet')
    flt=(pc.field('bbox','xmin')<b[2])&(pc.field('bbox','xmax')>b[0])&(pc.field('bbox','ymin')<b[3])&(pc.field('bbox','ymax')>b[1])
    t=d.to_table(filter=flt,columns=['id','subtype','class','names','source_tags','geometry','bbox']+(['elevation'] if ty=='land' else []))
    pq.write_table(t,ty+'.parquet'); print(ty,t.num_rows)
    print(duckdb.sql(f"select subtype,class,count(*) n,count(names.primary) nn from t group by all order by n desc limit 40").fetchall())
