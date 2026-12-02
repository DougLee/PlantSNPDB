#!/usr/bin/env python3
"""
stage34_cn_pipeline.py: comparisons_new 流水线 Stage3+4+入库 (流水加速版)

全程写 /data + 流水线(add_pi IO 与 mk CPU 并行) + mk 并发 + 入库串行:
  - 阶段2 用 producer/consumer 双线程: producer 跑 add_pi(IO), consumer 跑 mk(CPU)
    两者并行重叠, wall-clock = max(add_pi, mk) 而非 sum
  - mk 并发(CONCURRENCY_MK), 入库串行(避免SQLite并发写)
  - add_pi merge 并发(CONCURRENCY_MERGE)
  - rw 落源物种对目录, 入库后删; mk 留底
  - 临时批目录在 /data(同分区 mv 瞬间)

断点续跑: 已有mk文件 / 已入库(DB) → 跳过; 已有rw → 只Stage4; 无rw → Stage3+4

用法:
    cd scripts/202606
    BATCH_N=30 CONCURRENCY_MK=30 CONCURRENCY_MERGE=30 \
      nohup python3 -u stage34_cn_pipeline.py > cn_pipeline.log 2>&1 &
"""
import os, sys, subprocess, sqlite3, shutil, time, threading, queue
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

WORK = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(os.path.dirname(WORK))
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(PROJECT_DIR, "data"))
CN = os.environ.get("COMPARISONS_DIR", os.path.join(DATA_DIR, "comparisons"))
TMP = os.environ.get("STAGE34_TMP", os.path.join(PROJECT_DIR, ".local", "stage34_tmp"))
ADDPI = os.path.join(WORK, "add_pi_batch_v2.py")
MK = os.path.join(WORK, "batch_mk_test.py")
IMP = os.environ.get("MK_IMPORTER")
DB = os.environ.get("DB_PATH", os.path.join(PROJECT_DIR, "backend", "plantsnpdb.sqlite"))
BATCH_N = int(os.environ.get("BATCH_N", "30"))
CONCURRENCY_MK = int(os.environ.get("CONCURRENCY_MK", "30"))
CONCURRENCY_MERGE = int(os.environ.get("CONCURRENCY_MERGE", "30"))
MIN_SZ = 1048576


def log(m):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {m}", flush=True)


def in_db(sp_a, sp_b):
    for attempt in range(3):
        try:
            conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=30)
            cur = conn.cursor()
            cur.execute("SELECT count(*) FROM mk_results WHERE species_a=? AND species_b=?", (sp_a, sp_b))
            n = cur.fetchone()[0]
            conn.close()
            return n > 0
        except Exception as e:
            if attempt == 2:
                log(f"  DB查重异常 {sp_a}_vs_{sp_b}: {e}")
                return False
            time.sleep(2)
    return False


def collect():
    need_s3, need_s4 = [], []
    for name in sorted(os.listdir(CN)):
        d = os.path.join(CN, name)
        if not os.path.isdir(d) or name.startswith("."):
            continue
        try:
            fs = os.listdir(d)
        except Exception:
            continue
        if any(f.startswith("mk_results_batch") for f in fs):
            continue
        rt = os.path.join(d, "result.tsv")
        if not os.path.exists(rt):
            continue
        try:
            if os.path.getsize(rt) <= MIN_SZ:
                continue
        except Exception:
            continue
        sp = name.split("_vs_", 1)
        if len(sp) != 2:
            continue
        if in_db(sp[0], sp[1]):
            continue
        rw = os.path.join(d, "result_with_pi.tsv")
        if os.path.exists(rw) and os.path.getsize(rw) > MIN_SZ:
            need_s4.append(name)
        else:
            need_s3.append(name)
    return need_s3, need_s4


def run_mk(name):
    d = os.path.join(CN, name)
    rw = os.path.join(d, "result_with_pi.tsv")
    mk = os.path.join(d, "mk_results_batch.tsv")
    if not os.path.exists(rw) or os.path.getsize(rw) < 1000:
        return (name, 0)
    with open(mk, "w") as f:
        subprocess.run(["python3", MK, rw], stdout=f, cwd=WORK)
    try:
        mkn = sum(1 for _ in open(mk))
    except Exception:
        mkn = 0
    return (name, mkn)


def import_one(name, mkn):
    d = os.path.join(CN, name)
    rw = os.path.join(d, "result_with_pi.tsv")
    if mkn <= 1:
        try:
            os.remove(rw)
        except Exception:
            pass
        return False
    mk = os.path.join(d, "mk_results_batch.tsv")
    sp_a, sp_b = name.split("_vs_", 1)
    if in_db(sp_a, sp_b):
        pass
    else:
        rr = subprocess.run(["python3", IMP, mk, sp_a, sp_b], cwd=WORK)
        log(f"  {name}: 入库{mkn}行 (imp{rr.returncode})")
    try:
        os.remove(rw)
    except Exception:
        pass
    return True


def run_mks_concurrent(names):
    results = {}
    workers = min(CONCURRENCY_MK, len(names)) or 1
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(run_mk, n): n for n in names}
        for fut in as_completed(futs):
            try:
                name, mkn = fut.result()
                results[name] = mkn
            except Exception as e:
                results[futs[fut]] = 0
    return results


def main():
    if not IMP or not os.path.isfile(IMP):
        sys.exit("Set MK_IMPORTER to a per-pair importer accepting TSV, species A and species B. "
                 "The full-table import_mk_results.py has a different interface.")
    os.makedirs(TMP, exist_ok=True)
    need_s3, need_s4 = collect()
    log(f"待处理: Stage3+4 {len(need_s3)}对, 仅Stage4 {len(need_s4)}对, "
        f"每批{BATCH_N}, mk并发{CONCURRENCY_MK}, merge并发{CONCURRENCY_MERGE}, 流水")

    # 阶段1: 已有rw, mk并发+入库串行
    if need_s4:
        log(f"=== 阶段1: {len(need_s4)}对已有rw, mk并发 ===")
        t0 = time.time()
        mks = run_mks_concurrent(need_s4)
        log(f"  阶段1 mk完成({(time.time()-t0)/60:.1f}min), 入库...")
        done = sum(1 for n in need_s4 if import_one(n, mks.get(n, 0)))
        log(f"阶段1完成: {done}/{len(need_s4)}")

    if not need_s3:
        log("无Stage3待处理, 退出")
        return
    total = len(need_s3)
    nbatch = (total + BATCH_N - 1) // BATCH_N
    log(f"=== 阶段2: {total}对流水Stage3+4, 共{nbatch}批 ===")

    q = queue.Queue(maxsize=2)  # 限制rw积压(控空间): 最多2批
    done_cnt = [0]
    lock = threading.Lock()

    def producer():
        for i in range(0, total, BATCH_N):
            batch = need_s3[i:i + BATCH_N]
            bname = f"batch_{i // BATCH_N:03d}"
            bdir = os.path.join(TMP, bname)
            shutil.rmtree(bdir, ignore_errors=True)
            os.makedirs(bdir, exist_ok=True)
            for name in batch:
                os.makedirs(os.path.join(bdir, name))
                os.symlink(os.path.join(CN, name, "result.tsv"), os.path.join(bdir, name, "result.tsv"))
            t0 = time.time()
            log(f"{bname}: add_pi {len(batch)}对 (merge{CONCURRENCY_MERGE}) ...")
            env = dict(os.environ, OUTPUT_DIR=bdir, CONCURRENCY_PHASE3=str(CONCURRENCY_MERGE))
            r = subprocess.run(["python3", "-u", ADDPI], env=env, cwd=WORK)
            log(f"{bname}: add_pi 退出{r.returncode} ({(time.time()-t0)/60:.1f}min)")
            for name in batch:
                rw_b = os.path.join(bdir, name, "result_with_pi.tsv")
                rw_d = os.path.join(CN, name, "result_with_pi.tsv")
                if os.path.exists(rw_b) and not os.path.exists(rw_d):
                    shutil.move(rw_b, rw_d)
            shutil.rmtree(bdir, ignore_errors=True)
            q.put(batch)
        q.put(None)

    def consumer():
        while True:
            batch = q.get()
            if batch is None:
                break
            t0 = time.time()
            mks = run_mks_concurrent(batch)
            for name in batch:
                if import_one(name, mks.get(name, 0)):
                    with lock:
                        done_cnt[0] += 1
            with lock:
                log(f"  mk+入库 ({(time.time()-t0)/60:.1f}min), 累计{done_cnt[0]}/{total}")

    pt = threading.Thread(target=producer, name="add_pi")
    ct = threading.Thread(target=consumer, name="mk")
    pt.start(); ct.start()
    pt.join(); ct.join()
    log(f"=== 阶段2全部完成: {done_cnt[0]}/{total} ===")


if __name__ == "__main__":
    main()
