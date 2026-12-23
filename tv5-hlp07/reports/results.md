# Kết quả đánh giá HLP-AI-02 (test set)

Test: 100 contexts (60 seen, 40 cold-start; 84 answerable, 16 unanswerable). Chỉ số là mean [CI95 bootstrap].

## Bảng 1. Production regime (ACL + validity filter bật)

| Hệ thống | Hit@5 | Recall@5 | MRR@10 | nDCG@10 | invalid top5 | ACL vi phạm | false abstain | abstain recall |
|---|---|---|---|---|---|---|---|---|
| S1 BM25 (baseline 1) | 0.762 [0.667, 0.845] | 0.584 [0.491, 0.670] | 0.731 [0.641, 0.811] | 0.643 [0.560, 0.714] | 0.000 | 0 | 0.095 | 0.750 |
| S2 Frozen embeddings LSA (baseline 2) | 0.869 [0.786, 0.929] | 0.633 [0.555, 0.707] | 0.755 [0.670, 0.829] | 0.679 [0.610, 0.740] | 0.000 | 0 | 0.119 | 0.125 |
| S3 Fine-tuned encoder, no reranker (ablation: -reranker) | 0.905 [0.833, 0.964] | 0.683 [0.611, 0.750] | 0.808 [0.735, 0.873] | 0.717 [0.648, 0.777] | 0.000 | 0 | 0.131 | 0.250 |
| S4 FULL: fine-tuned + hybrid + reranker + abstain | 0.976 [0.940, 1.000] | 0.853 [0.798, 0.900] | 0.913 [0.861, 0.956] | 0.873 [0.823, 0.915] | 0.000 | 0 | 0.167 | 0.750 |
| S5 Ablation: -hard negatives (encoder+reranker) | 0.976 [0.940, 1.000] | 0.859 [0.802, 0.905] | 0.881 [0.825, 0.929] | 0.849 [0.796, 0.892] | 0.000 | 0 | 0.083 | 0.500 |
| S6 Ablation: -version/validity filter (ACL kept) | 0.976 [0.940, 1.000] | 0.853 [0.797, 0.901] | 0.914 [0.861, 0.957] | 0.869 [0.819, 0.910] | 0.008 | 0 | 0.202 | 0.812 |
| S7 Ablation: -hard negatives, encoder only (compare with S3) | 0.893 [0.821, 0.952] | 0.701 [0.631, 0.765] | 0.786 [0.704, 0.853] | 0.732 [0.667, 0.789] | 0.000 | 0 | 0.250 | 0.500 |

## Bảng 2. Stress regime (validity filter TẮT, ACL vẫn bật): đo khả năng tự phân biệt phiên bản

| Hệ thống | Hit@5 | Recall@5 | MRR@10 | invalid top5 |
|---|---|---|---|---|
| S1 BM25 (baseline 1) | 0.714 [0.619, 0.798] | 0.445 [0.364, 0.527] | 0.542 [0.444, 0.628] | 0.510 |
| S2 Frozen embeddings LSA (baseline 2) | 0.786 [0.690, 0.869] | 0.476 [0.400, 0.551] | 0.598 [0.507, 0.680] | 0.510 |
| S3 Fine-tuned encoder, no reranker (ablation: -reranker) | 0.893 [0.821, 0.952] | 0.605 [0.529, 0.678] | 0.762 [0.677, 0.827] | 0.210 |
| S7 Ablation: -hard negatives, encoder only (compare with S3) | 0.857 [0.774, 0.929] | 0.581 [0.504, 0.654] | 0.683 [0.597, 0.761] | 0.312 |
| S4 FULL: fine-tuned + hybrid + reranker + abstain | 0.976 [0.940, 1.000] | 0.853 [0.797, 0.901] | 0.914 [0.861, 0.957] | 0.008 |

## Bảng 3. Slices của hệ thống FULL

| Slice | n_ans | Hit@5 | Recall@5 | MRR@10 | abstain recall |
|---|---|---|---|---|---|
| seen issues | 48 | 0.958 | 0.826 | 0.879 | 0.833 |
| cold-start issues | 36 | 1.000 | 0.888 | 0.958 | 0.500 |
| condition: multi_issue | 21 | 0.952 | 0.795 | 0.910 | nan |
| condition: mixed_language | 39 | 1.000 | 0.871 | 0.962 | 0.500 |
| condition: abbreviation | 18 | 0.944 | 0.859 | 0.917 | 0.667 |
| condition: typo | 13 | 0.923 | 0.790 | 0.803 | nan |
| condition: no_diacritics | 27 | 0.926 | 0.827 | 0.868 | 1.000 |
| condition: misleading_old_version | 17 | 1.000 | 0.878 | 0.917 | nan |
| condition: version_only_in_metadata | 24 | 1.000 | 0.872 | 0.958 | 0.500 |
| condition: permission_only | 0 | nan | nan | nan | 1.000 |
| condition: out_of_scope | 0 | nan | nan | nan | 0.700 |
| user group: portal | 23 | 1.000 | 0.978 | 0.971 | 0.750 |
| user group: agent | 42 | 0.952 | 0.823 | 0.901 | 0.833 |
| user group: internal | 19 | 1.000 | 0.766 | 0.868 | 0.500 |

## Phân tích lỗi: 100 ca (test + val), xem error_analysis.csv

- false_abstain: 23
- false_answer_unanswerable:oos: 22
- rank1_correct_but_recall_gap: 18
- false_answer_unanswerable:perm_only: 13
- multi_issue_partial_coverage: 11
- different_feature_confusion: 5
- same_feature_wrong_failure_mode: 4
- false_answer_unanswerable:normal: 4
