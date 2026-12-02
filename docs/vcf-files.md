# VCF 文件情况

路径模式: `$DATA_DIR/<species>/vcf/<species>.vcf.gz`

## 正常物种（1 个 VCF，可直接用于 add_pi）— 50 个

| 物种 | VCF 大小 |
|------|----------|
| Acanthochlamys_bracteata | 883M |
| Allium_fistulosum | 143G |
| Amborella_trichopoda | 1.4G |
| Ananas_comosus | 5.6G |
| Arabis_alpina | 4.4G |
| Arachis_hypogaea | 27G |
| Benincasa_hispida | 11G |
| Brachypodium_distachyon | 2.1G |
| Brassica_oleracea | 12G |
| Cajanus_cajan | 14G |
| Citrus | 9.6G |
| cotton | 2.8G |
| Cucumis_melo | 100G |
| Dimocarpus_longan | 18G |
| Dioscorea_rotundata | 40G |
| Echinochloa_crusgalli | 44G |
| Erigeron_breviscapus | 9.4G |
| Eucalyptus_albens | 12M |
| Fagopyrum_tataricum | 15G |
| Fragaria_spp | 568M |
| Ginkgo_biloba | 441G |
| Lablab_purpureus | 1.5G |
| Lacryma_jobi | 4.1G |
| Lotus_japonicus | 4.2G |
| Macadamia_integrifolia | 33G |
| Mangifera_indica | 7.2G |
| Medicago_sativa | 69G |
| Medicago_truncatula | 2.7G |
| Melilotus_albus | 11G |
| Panicum_hallii | 14G |
| Phaseolus_lunatus | 130M |
| Pisum_sativum | 58G |
| Populus_davidiana | 5.8M |
| Populus_euphratica | 46G |
| Populus_tremula | 22G |
| Prunus_armeniaca | 58G |
| Prunus_mume | 26G |
| Prunus_salicina | 6.0G |
| Raphanus_sativus | 13G |
| Ricinus_communis | 27G |
| Saccharum_spontaneum | 7.7G |
| Sapindus_mukorossi | 7.6G |
| Solanum_tuberosum | 9.7G |
| Theobroma_cacao | 3.4G |
| Trapa_spp_Lythraceae | 3.8G |
| Vanilla_planifolia | 1.5G |
| Vigna_radiata | 13G |
| Vigna_umbellata | 26G |
| Vigna_unguiculata | 8.9G |
| Vitis_vinifera | 229G |

## 异常物种 — 3 个

| 物种 | VCF 数 | 大小 | 说明 |
|------|--------|------|------|
| Brassica_rapa | 3 | 101G | 拆分 VCF，需合并或逐个处理 |
| Cucurbita_pepo | 0 | 5.5G | 无 .vcf.gz 文件，跳过 |
| Secale_cereale | 0 | 351G | 无 .vcf.gz 文件，跳过 |

## 汇总

- 物种总数: 53
- VCF 文件总数: 53
- VCF 总大小: ~3.7T
