"""MK/MKA 测试 (工具四,阶段4)。

复用 diversity_with_pi 的 22 列位点表,内联 scripts/202606/batch_mk_test.py 的
统计算法(列名访问,非索引;不 subprocess),返回 14 列 MK/MKA 结果。

算法要点(同离线 batch_mk_test,含伪计数平滑 + scipy 检验):
  - Dn/Ds(物种间分歧):pi_a==0 且 pi_b==0(固定差异位点),NT 不同时 AA 同→Ds / 异→Dn
  - Pn/Ps(物种内多态):pi_a>0(多态位点),NT 不同时 AA 同→Ps / 异→Pn
  - MKA:4D 简并位点(deg_a==4)的 Pi 累加(pi_ref_sum)+ 分歧计数(num_ref_div)
  - MK 检验:Fisher 2x2([[Dn,Ds],[Pn,Ps]]) → NI_MK + p_val_MK
  - MKA 检验:chisquare(Pi 占比 vs 分歧占比) → NI_MKA + p_val_MKA
"""
import math

from scipy.stats import chisquare, fisher_exact


def _new_stats() -> dict:
    """伪计数初始值(同 batch_mk_test:避免除0 + fisher 全0)。"""
    return {
        'Dn': 1, 'Ds': 1, 'Pn': 1, 'Ps': 1,
        'num_ref_div': 1, 'num_test_div': 1,
        'num_ref_pol': 1, 'num_test_pol': 1,
        'pi_ref_sum': 0.001, 'pi_test_sum': 0.001,
    }


def _or_none(v):
    """NaN → None(避免 JSON 输出非法 NaN,前端 formatNum 会显示 N/A)。"""
    try:
        if isinstance(v, float) and math.isnan(v):
            return None
    except TypeError:
        pass
    return v


def mk_compute(
    rows: list[dict],
    species_a: str,
    species_b: str,
    query_gene: str,
    target_gene: str,
) -> dict:
    """对单个基因对的 22 列位点表跑 MK/MKA 测试 → 14 列 dict。

    Args:
        rows: diversity_with_pi 返回的 22 列位点表(每行一个核苷酸位点)
        species_a / species_b: 列名前缀(如 cotton / Citrus)
        query_gene / target_gene: 基因对 id(用于输出的 gene1/gene2)

    Returns:
        14 列 dict(字段名对齐前端 ComparisonResult):gene1/gene2/Dn/Ds/Pn/Ps/
        num_test_div/num_ref_div/pi_test_mean/pi_ref_mean/NI_MK/p_val_MK/NI_MKA/p_val_MKA
    """
    stats = _new_stats()
    # 列名:A 物种 aa 用 _aa_base;B 物种 aa 用 _base(align_coords 命名差异,非 _aa_base)
    a_aa = f'{species_a}_aa_base'
    a_nt = f'{species_a}_cds_base'
    a_4d = f'{species_a}_4d'
    a_pi = f'{species_a}_pi'
    b_aa = f'{species_b}_base'
    b_nt = f'{species_b}_cds_base'
    b_pi = f'{species_b}_pi'

    for r in rows:
        AA_a, AA_b = r.get(a_aa), r.get(b_aa)
        if not AA_a or not AA_b or AA_a == '-' or AA_b == '-':
            continue
        NT_a, NT_b = r.get(a_nt), r.get(b_nt)
        try:
            deg_a = int(r.get(a_4d, 0))
            pi_a = float(r.get(a_pi, 0))
            pi_b = float(r.get(b_pi, 0))
        except (ValueError, TypeError):
            continue

        # MK test:分歧(Dn/Ds) vs 多态(Pn/Ps)
        if pi_a == 0 and pi_b == 0:
            if NT_a != NT_b:
                if AA_a == AA_b:
                    stats['Ds'] += 1
                else:
                    stats['Dn'] += 1
        elif pi_a > 0:
            if NT_a != NT_b:
                if AA_a == AA_b:
                    stats['Ps'] += 1
                else:
                    stats['Pn'] += 1

        # MKA test:4D 简并位点的 Pi 累加 + 分歧计数
        if NT_a != NT_b:
            if deg_a == 4:
                stats['num_ref_div'] += 1
            else:
                stats['num_test_div'] += 1
        if deg_a == 4:
            stats['pi_ref_sum'] += pi_a
            stats['num_ref_pol'] += 1
        else:
            stats['pi_test_sum'] += pi_a
            stats['num_test_pol'] += 1

    Dn, Ds, Pn, Ps = stats['Dn'], stats['Ds'], stats['Pn'], stats['Ps']
    num_ref_div, num_test_div = stats['num_ref_div'], stats['num_test_div']
    num_ref_pol, num_test_pol = stats['num_ref_pol'], stats['num_test_pol']
    pi_ref_sum, pi_test_sum = stats['pi_ref_sum'], stats['pi_test_sum']

    # MK 检验(Fisher 精确检验)
    NI_MK = (Dn / Ds) / (Pn / Ps) if Ds > 0 and Ps > 0 else float('nan')
    p_val_MK = fisher_exact([[Dn, Ds], [Pn, Ps]], alternative='two-sided')[1]

    # MKA 检验(chisquare)
    pi_ref_mean = pi_ref_sum / num_ref_pol if num_ref_pol > 0 else 0
    pi_test_mean = pi_test_sum / num_test_pol if num_test_pol > 0 else 0
    if pi_ref_mean > 0 and num_ref_div > 0:
        NI_MKA = (pi_test_mean / pi_ref_mean) / (num_test_div / num_ref_div)
    else:
        NI_MKA = float('nan')
    if pi_ref_mean + pi_test_mean > 0 and num_test_div + num_ref_div > 0:
        p_val_MKA = chisquare(
            f_obs=[pi_test_mean / (pi_ref_mean + pi_test_mean),
                   pi_ref_mean / (pi_ref_mean + pi_test_mean)],
            f_exp=[num_test_div / (num_test_div + num_ref_div),
                   num_ref_div / (num_test_div + num_ref_div)],
        )[1]
    else:
        p_val_MKA = float('nan')

    return {
        'gene1': query_gene,
        'gene2': target_gene,
        'Dn': Dn, 'Ds': Ds, 'Pn': Pn, 'Ps': Ps,
        'num_test_div': num_test_div, 'num_ref_div': num_ref_div,
        'pi_test_mean': pi_test_mean, 'pi_ref_mean': pi_ref_mean,
        'NI_MK': _or_none(NI_MK), 'p_val_MK': p_val_MK,
        'NI_MKA': _or_none(NI_MKA), 'p_val_MKA': _or_none(p_val_MKA),
    }
