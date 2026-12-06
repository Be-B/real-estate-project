# Study v2 private output hashes (recorded 2026-11-30, at code freeze)

```
668a585007907319eb4ff65844fe01f63d889d47083744433bd95ec381079ec5 data/raw/kb/202611-월간-주택-시계열.xlsx
3f06bd1a1471039bddceb63ba13be5c0ce034d22766dde4a76d621a6dacdfe6b data/raw/kb/20261123-주간시계열.xlsx
8d12229a76a8aa8fe5a09092c4c53e231c32a9da4c2ea25adf30d3cec442637a data/processed/direction-v1/summary.json
b61ae91944c6bce772f35f31ca98f37f5a54f68429e36ca35a1dee393d3f42d5 data/processed/direction-v1/district_month_index.csv
745e8f86bab4626ad3ddb67180542d2653ce051b92ed93b756ffdf4858f5552e data/processed/direction-v1/title_scores_private.csv
bf40fc494109933409c6b68d4b1167a4e5c72e990ffba3da06433b75a12a2c66 data/processed/kb-v1/kb_monthly.csv
657e4c8ca994bf50e78e0ed5b98616e3e0a20e3798695b02244e0a7590430a4e data/processed/kb-v1/kb_weekly.csv
4eff337ae72135fde68a05e6b0a9ce10b75061796a1852ef3f30ffb7e6b314a1 data/processed/study-v2/power.json
78162de8a45ce5d4a1db2fd48b4402e8f1d81bc98cfe55494dfadae033808ba0 data/processed/study-v2/sentiment_stage.json
bf4c8350be9f1dbbaa4283ffbba601aba51bdfb7787d2cbc87284504b8483514 data/processed/study-v2/predictions_base.csv
f6edd1849b5666cd62bfda4b7f72092274c045890e53c11faff4469fa5bd1ffd data/processed/study-v2/predictions_sentiment.csv
e3c4a4496073791d7fc6fa8ad3344b2336f4481f7f9dedb7008c324cfd6b0ec6 data/processed/study-v2/results.json
f0de5a3ca690cc90e052bb9cd4014d28d5aca69a05ac83081788aebc31993f35 data/processed/study-v2/robustness_results.json
```

## §9–§10 outputs (recorded 2026-11-30, at code freeze before independent verification)

```
4aa8c8a3544c561534a2a9b5ddef42e285d54ccd440b2dba9694c6791093c112 data/processed/study-v2/replication_results.json
c00f29ab4785834fd3ae7af2a82fb7fea1dac16485f8f793ac24d2d4bfbaac4e data/processed/study-v2/replication_predictions.csv
897599887e52013b9fd7ded4b7e25c9b89e364df13d59d7b17c974b030b96f91 data/processed/study-v2/replication_placebo.csv
8c330641cd3120604ce5a763ffb7c60dff2e4eab0609846a2409633a6e89f374 data/processed/study-v2/youtube_results.json
3e2fb6b1a7bd3468662ce8e7ac65bbde8963deb1a2d4bd56d0b6eb116bc8ebcb data/processed/study-v2/youtube_predictions.csv
1077ab3197158c9cd98e511eeb303c2be1a424744b7e3be9ca52ec05759f58ae data/processed/study-v2/dl_q2_results.json
d9e2e64ef27ea8c32688930a62478e31dbd0f5424cc861d88c07a4972e5cdce0 data/processed/study-v2/dl_weekly_timing.json
0f432c71bedeae5e7a12945d961ef42dbfaaa09330d89cbd5d035c19e5df8f32 data/processed/study-v2/dl_extensions.json
6c96b9f18b694266828faed897f3bbf7126fae56f18f9524a411278233307f65 data/processed/direction-dl-v1/summary.json
ea20c0fa8090dcb21775239053683695c32ce97f8f797157642cbe9685d4a655 data/processed/direction-dl-v1/title_scores_private.csv
d39e09007b564b9fa412c8450d7d145a3e1d7c2eff1ff22357cebbc1ab2df4e5 data/processed/direction-dl-v1/district_month_index.csv
```

## §10.2 outputs (recorded 2026-12-01, after analysis)

```
d0a03e95d2d81cf831789c80e7bb8f0a54acfd9c9cc4a8704ad62af68793e3b2 data/raw/youtube-study-v3/manifest.json
511728a0359c51030e22caea36f27fa8a9852fc9f0c611d770a0565db8b82518 data/processed/study-v2/youtube_x_ar1_private.json
3b8eaf5805e7036dab2d7caee3d0296cbc1987eefd7a497ca15a2419b669043c data/processed/study-v2/youtube_x_index_summary.json
e313e4108f374e8688524e07bcbf48e5c450e125b6deacdeb7542b86ff87784d data/processed/study-v2/youtube_x_results.json
```

## §12 outputs (recorded 2026-12-03, after the runs; protocol 53848ce, code freeze 525469a + fix ecbae9e)

Inputs unchanged from the code-freeze table above (`kb_monthly.csv` bf40fc49…, `kb_weekly.csv` 657e4c8c…).
The label-kit files were written at 21:16 KST, between the protocol commit and the code freeze (sampling only, no labels).
The workbook hash changes once people fill in labels; the value below is the blank kit.

```
b71cd534ab474d40d1370eb4af79f45f72b50c02fca40ed51e009365f55a1bef data/processed/study-v2/more_items_predictions.csv
e1028081b2c12d8f869cbe59d961bc66d81696b5f843acd710e72c32975b673d data/processed/study-v2/more_items_results.json
2e5b69f9421f865e1fe1bf5a42d96e1f10765b774ca3e96bed3e54fe8af984ef data/processed/study-v2/more_direction_results.json
348851ccd852149ca069977782c6f66b09e4aa5bf41964595e398fbfbcda2660 data/processed/study-v2/more_combine_results.json
dea36cd01f1028700dbe511ffe5cebf3698cbf18c9fb850c19c06da0f3bab1a8 public_artifacts/current/study_v2_prospective_2026-11.csv
933b40a9b9a890576ede0d7441889d6239e57a614bf46195a26504cf24379255 public_artifacts/current/study_v2_prospective_2026-11.json
db75b1daa93668a9837b4bb814c8e7a109b70a127d35fd70d54e0273eb94cae1 data/processed/label-kit-v2/key_private.csv
7d861b2780cc12f04c5b5ec927d5021d0d51a425d45c04ce859a41b0960399c2 data/processed/label-kit-v2/sheet.csv
95bea472b6a3d74dc3b808c6c94320ea649d70f00e42a6bd1d2afb293d886d94 data/processed/label-kit-v2/뉴스제목-라벨링.xlsx
fe2e227e4e4f04f08fb88723ffbd47f8da80b74ab0ba27a833198c3b959722d5 data/processed/label-kit-v2/kit_summary.json
```

## §13 outputs (recorded 2026-12-04, after the runs; protocol 4001cd2, code freeze 938f77e + fix in this commit)

Raw re-download: 155 monthly files in git-ignored `data/raw/bigkinds-wide-v2` (per-file sha256 in each sidecar JSON).
Workspaces `tmp/x13-ws/{T,D,B}` hold the v2 outputs for each measure. The label-kit workbook hash is the blank kit.
Fixes after the freeze: the RQ3 result key used in a print statement and in the packager (`joint_wald`), and the packager's JSON indent (2, as in the other study_v2 packagers); no computed value changed.

```
c8484e4a1ec199a3d19298b53f5e9f6b672cdfc2b902d025ec46e973cc123e6a data/processed/x13/corpus_check.json
80a5e0ad955ff40cdec3b03d532592b3e356d000dba912ed5993ed65ad6f0a13 data/processed/direction-x13-tfidf/summary.json
cae90dc36eafb5eed24b3d9b21b37cd89c420f73b395490163a01a92ea390876 data/processed/direction-x13-tfidf/district_month_index.csv
6a42da5383714172bd36692fd511d197e2876e2ab3708a9826c20c3ae008a20b data/processed/direction-x13-tfidf/title_scores_private.csv
95d21bbf2acc567a88e52d1c37ae0f7d74efb96cf34af433a68154ec02a6efff data/processed/direction-x13-tfidf/model_private.joblib
113eae1e1675c3f46dc764f15320b1247d3bc0c213ce0c168c233fab12f1b472 data/processed/direction-x13-tfidf15/summary.json
61c3638d800492b36692a5afa024c1e3026686dcfa4ea95e3f2fc51ebc061fe5 data/processed/direction-x13-tfidf15/district_month_index.csv
764d63de60244fe6a6d75d1d67f2d478553990adc1dabea939aec53cca572ab8 data/processed/direction-x13-dl/summary.json
7ee3f916aa45a4bf95df07e4aaef8039f1e9131126045727a8569fb966238f92 data/processed/direction-x13-dl/district_month_index.csv
4ae1ce2a64e468f3afdbad0e976c64b560795d22d2adef77e03caedd6d48a082 data/processed/direction-x13-dl/title_scores_private.csv
3fe8e34ad7e591c77cc8b736343d85b10daca1ad88df3f53548b9e821ac626a8 data/processed/direction-x13-dl/training.json
dfbb47f6de7e649575185e89beefd22a24ad7e2eaf15fe722614690b6e214a27 data/processed/direction-x13-dl/model_private/model.safetensors
bd8f376b53e60aede14b5e0cc79f78d6144734fd385d2a51c21bfc64d3dae41f data/processed/direction-x13-bridge/summary.json
bf7dd1c2df813f6bd37f3f9ed9a5dcf0bb4d1b7addf7fdb6d3d592a4d46924dc data/processed/direction-x13-bridge/district_month_index.csv
6e455e4a0ff55196582338434e6e8ab31b11046e710486438afa084bdf78abad tmp/x13-ws/T/data/processed/study-v2/results.json
b2e55b7043c123580aa2b388c0b26c99ad0a2fdb02949b9462de3723a2557b83 tmp/x13-ws/T/data/processed/study-v2/robustness_results.json
9f071f421e7464e9ad816f7b92c80bd60d366331cdfa44ca41c197a9b358cadc tmp/x13-ws/T/data/processed/study-v2/replication_results.json
d9422f23801c33a5bbe9b2b3d543ed0de1591b6a1fae7238f65fba59565624a0 tmp/x13-ws/T/data/processed/study-v2/dl_q2_results.json
5a30605239841f2b4bccf75ea4353d3836ba74a6677b9d2914e53404079a48c4 tmp/x13-ws/T/data/processed/study-v2/dl_weekly_timing.json
4679ee32fd93999d898f3650c0d0b54fbd06ba3adcb5cb1c3f3fc3d6f2e1b28c tmp/x13-ws/D/data/processed/study-v2/results.json
c7de7f0dae3f463002837516b40b73c86445d78c6c075f0c3cc801f5afaadad6 tmp/x13-ws/D/data/processed/study-v2/robustness_results.json
44984c96020f1d18ff777c04b605626cd64bac074b63b94ea8e8aed1602858b6 tmp/x13-ws/D/data/processed/study-v2/replication_results.json
c6ee52526f9046afa408fc3671aa57467d9615f1bd6635fac3cb593458bc0de8 tmp/x13-ws/D/data/processed/study-v2/dl_q2_results.json
6db071cba85aa54e8649165b3ad10b6f4b4d32ece67e3fc436f3606c4e118967 tmp/x13-ws/D/data/processed/study-v2/dl_weekly_timing.json
f6824993dfa65721bb9f301df18d98ab48f584bdd04b08d4043eabdbef2ac4fa tmp/x13-ws/B/data/processed/study-v2/results.json
88e78a18a4a61bd84068737132562266b348801657fcfae0c966366df22eecc2 tmp/x13-ws/B/data/processed/study-v2/robustness_results.json
2e152cf6fbbe0932446794756457bf80ad700b2ac2ae86e66e438552242cd278 tmp/x13-ws/B/data/processed/study-v2/replication_results.json
b15edb3ab3b49363133b1ed63710157bc53e272fd1433b58cc108a3ef4fba7bc tmp/x13-ws/B/data/processed/study-v2/dl_q2_results.json
dbe6fbd2329eb18e2c262c8b12a953ccd33eab417286c99a94475470779d61d6 tmp/x13-ws/B/data/processed/study-v2/dl_weekly_timing.json
33e09057a511171ab67a9638aff85c2e880ab7fe7b72ec54858b6dc9f46dbeee data/processed/x13/c2news_results.json
fdfb1423be5f1fc2b141f1bc8293b84dd2021e47440062e563f87ff17411bcd4 data/processed/x13/v1_rq3.json
eb982a6fa2b67b2fd9db22be8a1d9e8f1115e9a9ce0c26caa309d2ca81644c1c data/processed/x13/v1_placebo_h6.json
e6fdc41ddcf3e2d95b6ecdaabd649a5bf58e0493c9a743978908a97e309b2f8b artifacts/seoul-x13t-v1-panel/district_month.csv
85337c32b14d0b3a67b8d2f8deba5dfc90c47a902eef78b094869451e1433616 artifacts/seoul-x13t-h6-models/predictions.csv
cf9bb7d88a567ece473729ce4318738cd8cb79561a2412f67ae6eaec51a5ed36 artifacts/seoul-x13t-h12-models/predictions.csv
0b85a555bb8e1665984ccf94c080e8ac0def9f672323c3ecab4ac19057feb710 artifacts/seoul-x13t-h24-models/predictions.csv
b2a71a82327df248c7b01bbf255efbb0bd4fe96fd3aee100c98d8ab8bbee765c data/processed/label-kit-v3/key_private.csv
ce296a5cba1b8849f8dc31d825693f197a172913ccd6e99e0f9cfbe4e9d8b12b data/processed/label-kit-v3/sheet.csv
834bd8e2b613a0228a44f1e630bb7aaf17abef2fc9b47dfee2dd55457622eb66 data/processed/label-kit-v3/kit_summary.json
024f960f1170aed4ce0ab686183f71e813ea5590cc1c2c42e979df6e846ac72d data/processed/label-kit-v3/뉴스제목+발췌-라벨링.xlsx
```

## §13.6 AI-label scoring (recorded 2026-12-04; amendment 5cef2bb/760a4f1, scorer e242541)

Labels by `claude-opus-5-5` in-session subagents (not human). The blank kit files above are unchanged (same hashes). The scores JSON records `labeler: ai:claude-opus-5-5`; its bootstrap CIs use seed 42.

```
99afe4e60fb72a5c3810c8b9c2d3bf5dd467f2690971d4cc988f13ccf45b30f9 data/processed/label-kit-v3/ai_labels/opus_part1.csv
9bf834acfc1df7956f336b4207aedad681014eb6dcf5ca0249c4248b1687691a data/processed/label-kit-v3/ai_labels/opus_part2.csv
e38738ee0e066db69228b62e7212d6ef4c649b7f847d1aa9cdc76e7c9a13d5ac data/processed/label-kit-v3/뉴스제목+발췌-라벨링_AI라벨-opus.xlsx
c89f82f17895dc8e7252a8d9ca5074db11f97a2f3fac97fee1c79f8ef32f6530 data/processed/x13/label_scores_ai-claude-opus-5-5.json
```

## §14 bridge outputs (recorded 2026-12-05, after the runs; protocol 3153fb2 + b1bc176 + 831f1e3, code freeze a6c818e + 6f4da5b)

housing-nsi inputs (read-only, commit 0a91b44) were verified against the protocol hashes before the measures were built.
Workspaces `tmp/nsi-ws/{NSI,NSIU,ENSI}` hold the v2 outputs for each measure. The packaged `bridge` key is in `public_artifacts/current/study_v2.json`.

```
91f9f4fe9b2619a66cde32e58f24e8970ffa0b9160bf38a06044a1c6ff2263bd  ../housing-nsi/data/scores-v1/scores_private.parquet
a6c33011396db3a19ea76e0996a71a91746d1c87cc85207c13042de8614335e0  ../housing-nsi/data/scores-v1/summary.json
8cdc6be44fd888f82a55f661f68cda785d56e39eb4a4c1a51712ee70985a1091  ../housing-nsi/data/scores-v1/corpus_private.parquet
056ef50dc670f40f011a3050fdc436817dedf8ee350e75813b9b1d6f12191938  ../housing-nsi/data/index-v1/monthly_private.csv
55e3117b889f1565f95a257aa9fd63a53a9e71bc367081d21daaff8af80356d8  ../housing-nsi/data/index-v1/gu_monthly_private.csv
db114580fcec8177854d0457e411a8136dc404de37e436f1d58f1dd1aa8fb980  data/processed/direction-nsi-nsi/summary.json
e37fda0ae02a51494c4b3938594e87d68c792f5ebd5075ab8d15e8593c9706d8  data/processed/direction-nsi-nsi/district_month_index.csv
1db906f4afa5f502fc3b71070132be33f5fb747b56792ab30ac6462763d135dd  data/processed/direction-nsi-nsi/scope_private.parquet
d03e4224a7416209583d39aa25d33b07219365610c00d874b936c862b6a4274d  data/processed/direction-nsi-nsiu/summary.json
9ad0c93b3a56abc6aef8695ec7167e63c0da04ae92cbb7ae49cf11354219546f  data/processed/direction-nsi-nsiu/district_month_index.csv
62a23c7c47521bba0e535cefa9e0b690facf64c818406d5c85db2ce74dfb2bcf  data/processed/direction-nsi-nsiu/scope_private.parquet
13d4874e5969e9beb2b0519c4daa152468a38dd9cebc40fac3ff4a5fd46cec94  data/processed/direction-nsi-ensi/summary.json
b41f608c9de292c228f433b35876e28d3720c6e027d1107895060620faf7e350  data/processed/direction-nsi-ensi/district_month_index.csv
875b6a57a06d46fa5394c69f6eeac9f121c045bc11aee7e8e047f79be69683a7  data/processed/direction-nsi-ensi/scope_private.parquet
d1d6bb6de72c4fb19840dc4c76dee161d34d382cb67efcba9c18ea4d21464a83  tmp/nsi-ws/NSI/data/processed/study-v2/model_table.csv
0c6d52af098efba1b0bce87b0536de6e8c75e56c667061b989e7befa4d5de087  tmp/nsi-ws/NSI/data/processed/study-v2/bridge_checks.json
a6c16c87a309a259de2ebd182e0410b830540df81c4d90b72b7449b164cd3b17  tmp/nsi-ws/NSI/data/processed/study-v2/results.json
c8006248b899b8e54d7a53c658d99ceccc3ba198f82c8a6b981abd267743ae05  tmp/nsi-ws/NSI/data/processed/study-v2/robustness_results.json
263a4ae3a7c35aab4a401684665167a29d1d6233d854510845fbb7254557dbf7  tmp/nsi-ws/NSI/data/processed/study-v2/replication_results.json
83fa2b392d5fc857d1c72f7b9e0cbb90f71b649d706b445a36bf0c3da19881f9  tmp/nsi-ws/NSI/data/processed/study-v2/dl_q2_results.json
faadbfd8efdbb6d203b448b5d2b2eae8ba54a84c6d0aacb551f77e44bb836c88  tmp/nsi-ws/NSI/data/processed/study-v2/dl_weekly_timing.json
d46f6f043758875a5b4403598da7670e8bca40a88be30cacb86a84023ab995b8  tmp/nsi-ws/NSIU/data/processed/study-v2/model_table.csv
9872c132f10c6ed937d7fc88af857b087135c2d6dd0ffdd82515df1eddb3c8d4  tmp/nsi-ws/NSIU/data/processed/study-v2/bridge_checks.json
ca95503934da7a697398ee802ecff98ef86027d04185baf667ae8c30a4c8d199  tmp/nsi-ws/NSIU/data/processed/study-v2/results.json
6b4b7cecf2b6f2349dd06b87ea1da4791534515cf4e858d4a4b69835fd11d67e  tmp/nsi-ws/NSIU/data/processed/study-v2/robustness_results.json
58e82134b85597ae5ab9ac1ae956e0c7490edda7cf97f6bf7f72b118fd519260  tmp/nsi-ws/NSIU/data/processed/study-v2/replication_results.json
5a8061dabe22eaa876e9d228718312e9b8bd1a51fc36bf26344868c8b457ba05  tmp/nsi-ws/NSIU/data/processed/study-v2/dl_q2_results.json
0e49bf717c2858a629c1f93bfd7b3af02f646ebb8c80836ddc0ad21a54902fcd  tmp/nsi-ws/NSIU/data/processed/study-v2/dl_weekly_timing.json
9b5ecc7ad53b8b820da8dc293db28fe72ed1869ecf822e3e9409addccf305e25  tmp/nsi-ws/ENSI/data/processed/study-v2/model_table.csv
1abf91bcb4903bfcfb4b5c8091cfde2321dcefbde40232eea375f7be5abe3d93  tmp/nsi-ws/ENSI/data/processed/study-v2/bridge_checks.json
aae665ed70eef6a980ed1d037cb377a1dff58d18dbd691b812215e93cf1dbae6  tmp/nsi-ws/ENSI/data/processed/study-v2/results.json
a9f36a5bdedf8f39dac10e8f40ee732262d8c5516d07ec9f5eb3ae726b37ad52  tmp/nsi-ws/ENSI/data/processed/study-v2/robustness_results.json
4fe9d5d08bcfe7e6bf3eb00996556ed8f29fca74eb60875d3f7bb5be69b95416  tmp/nsi-ws/ENSI/data/processed/study-v2/replication_results.json
c1a66f22a638e028d37f82878631569e761a4d52aea7d87039f7fdfebd33707a  tmp/nsi-ws/ENSI/data/processed/study-v2/dl_q2_results.json
ba610c53a9ea2cce57384465670b1d0f58fcaf1ccf07c8f891903bb634204d25  tmp/nsi-ws/ENSI/data/processed/study-v2/dl_weekly_timing.json
```

## §15 channel clustering outputs (recorded 2026-12-06, after the runs; protocol 81005e9, code freeze 804087f)

```
8cf2c3a7925e80db40330f37a346d4273f10dbf0b9fdc0aa315623d6905d601b data/processed/study-v2/channels_features_private.csv
70c3caa04c93e89f4ba282942298121b6e52fb8b431bbf491b786a7862e777ed data/processed/study-v2/channels_monthly_index_private.csv
4875ae05915046dc2b13fc4758842fdd5ea1c246b20a47c336b5389d05f30f8e data/processed/study-v2/channels_clusters.json
c72ce321bdc9e9358317aea59844540fc6026d82f5d3b7bb47d74dc12e597252 data/processed/study-v2/channels_predictions.csv
e3094daa46d54cc6fc2f0bfe2ce9d8895bd5b712e9ab3b8d72df52b77460c0b9 data/processed/study-v2/channels_placebo.csv
a10fb2dfa0ba6331941b4acb2bbbecd682ea4d107538413d0d8c39c6a15e6e12 data/processed/study-v2/channels_ar1_private.json
8cf301d1d9870f607a5d9df6ac4cc1f7ae0f7b28f1e63275ba51316bfdc2fe67 data/processed/study-v2/channels_results.json
```

## §16 proposal §5 leftovers (recorded 2026-12-06, after the runs; protocol 605e20d + adbd15b, code freeze e1e5579)

```
a3724d6cbaa4a831ac0c590080ff48349c816cb833c6b4dd1b0d8f2212c3b3ed data/processed/proposal-s5/proposal_s5.json
c4d4b5781afa2102502ebbeec3e51e90e9a3cd248a4935e69b74e4bf91b770be public_artifacts/current/study_v2.json
caeb573fca6717d0b8e41ba08467e07b5275fdc0d0341b5e41377c6247475d85 artifacts/study-v2-figures/proposal_s5_regime_elbow.png
8814bd7c5f832689b8f137068285aa02d9979f57bb80b77a29e7e7f06cb824e9 artifacts/study-v2-figures/proposal_s5_boxplots.png
```

The private result file was byte-identical across two runs (deterministic). `research.json` was not changed.
