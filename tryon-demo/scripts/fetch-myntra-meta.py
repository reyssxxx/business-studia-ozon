# Метаданные и ссылки каталога Myntra (датасеты ceyda/fashion-products-small и ashraq/fashion-product-images-small на Hugging Face).
# Нужен pyarrow и fsspec: python3 -m venv venv && venv/bin/pip install pyarrow fsspec aiohttp requests
# Запуск: venv/bin/python scripts/fetch-myntra-meta.py <папка> → links.json, meta.json
import fsspec, pyarrow.parquet as pq, json, sys
OUT = (sys.argv[1] if len(sys.argv) > 1 else '.') + '/'
fs=fsspec.filesystem('https')
def read(ds, cols):
    out=[]
    for i in range(2):
        u=f"https://huggingface.co/api/datasets/{ds}/parquet/default/train/{i}.parquet"
        with fs.open(u, 'rb', block_size=4*1024*1024) as f:
            t=pq.ParquetFile(f)
            print(ds,i,t.metadata.num_rows,'rows', t.metadata.num_row_groups,'groups', flush=True)
            out+=t.read(columns=cols).to_pylist()
    return out
links=read('ceyda/fashion-products-small',['id','link'])
json.dump({str(r['id']):r['link'] for r in links},open(OUT+'links.json','w'))
meta=read('ashraq/fashion-product-images-small',['id','gender','masterCategory','subCategory','articleType','baseColour','season','usage','productDisplayName'])
json.dump(meta,open(OUT+'meta.json','w'))
print(len(links),len(meta))
