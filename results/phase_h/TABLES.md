# Phase H key tables (generated from aggregate CSVs)
## H2 primary (blind, h2_idx >= 50, seed 8101, paired correct uncapped)
| model | outcome | n pairs (all / correct-uncapped / used) | estimate [95% CI] | 98.75% simult. | p | p Holm |
|---|---|---|---|---|---|---|
| tml | coverage_D_minus_S | 3015 / 2879 / 2879 | 0.0104 [-0.0001, 0.0212] | [-0.0030, 0.0242] | 0.0555 | 0.1665 |
| tml | first_update_tokens_S_minus_D | 3015 / 2879 / 2717 | 0.2853 [-0.0671, 0.6310] | [-0.1559, 0.7308] | 0.1087 | 0.1665 |
| dory | coverage_D_minus_S | 3015 / 2936 / 2936 | -0.0099 [-0.0162, -0.0036] | [-0.0177, -0.0020] | 0.0019 | 0.0076 |
| dory | first_update_tokens_S_minus_D | 3015 / 2936 / 2908 | -0.3621 [-0.7342, 0.0101] | [-0.8373, 0.1191] | 0.0571 | 0.1665 |

## H2 sensitivity / decomposition (all blind, seed 8101)
| model | outcome | n | estimate [95% CI] | q_bh |
|---|---|---|---|---|
| tml | coverage_D_minus_S | 3454 | 0.011 [0.002, 0.021] | 0.0388 |
| tml | first_update_tokens_S_minus_D | 3258 | 0.244 [-0.077, 0.563] | 0.1838 |
| tml | coverage_D_minus_S_allpairs | 3618 | 0.027 [0.018, 0.037] | 0.0002 |
| tml | coverage_upper_D_minus_S | 3454 | 0.010 [0.001, 0.019] | 0.0383 |
| tml | first_update_tokens_S_minus_D_allpairs | 3387 | 0.310 [-0.019, 0.637] | 0.0906 |
| tml | accuracy_D_minus_S | 3618 | 0.042 [0.035, 0.048] | 0.0002 |
| tml | gen_tokens_S_minus_D_allpairs | 3618 | 149.253 [128.355, 171.219] | 0.0002 |
| tml | bucket_tokens_S_minus_D:first_update | 3454 | 1.860 [-1.722, 5.396] | 0.3703 |
| tml | bucket_tokens_S_minus_D:restatement | 3454 | 21.247 [17.102, 25.380] | 0.0002 |
| tml | bucket_tokens_S_minus_D:wrong | 3454 | 12.243 [9.531, 15.116] | 0.0002 |
| tml | bucket_tokens_S_minus_D:connective | 3454 | 80.434 [67.118, 94.517] | 0.0002 |
| tml | bucket_tokens_S_minus_D:unknown | 3454 | 3.577 [0.447, 6.738] | 0.0388 |
| tml | bucket_tokens_S_minus_D:final | 3454 | 5.206 [4.398, 5.994] | 0.0002 |
| tml | first_update_tokens_shared_S_minus_D_total | 3454 | 2.219 [-0.610, 5.037] | 0.1623 |
| tml | first_update_tokens_S_only | 3454 | 10.133 [8.733, 11.576] | 0.0002 |
| tml | first_update_tokens_minus_D_only | 3454 | -10.492 [-11.925, -9.101] | 0.0002 |
| dory | coverage_D_minus_S | 3522 | -0.009 [-0.015, -0.004] | 0.0023 |
| dory | first_update_tokens_S_minus_D | 3487 | -0.377 [-0.720, -0.037] | 0.0501 |
| dory | coverage_D_minus_S_allpairs | 3618 | -0.005 [-0.011, 0.001] | 0.1236 |
| dory | coverage_upper_D_minus_S | 3522 | -0.009 [-0.014, -0.004] | 0.0011 |
| dory | first_update_tokens_S_minus_D_allpairs | 3579 | -0.365 [-0.699, -0.023] | 0.0501 |
| dory | accuracy_D_minus_S | 3618 | 0.016 [0.011, 0.021] | 0.0002 |
| dory | gen_tokens_S_minus_D_allpairs | 3618 | 375.627 [338.079, 412.893] | 0.0002 |
| dory | bucket_tokens_S_minus_D:first_update | 3522 | -2.699 [-6.007, 0.446] | 0.1326 |
| dory | bucket_tokens_S_minus_D:restatement | 3522 | 46.391 [38.068, 54.628] | 0.0002 |
| dory | bucket_tokens_S_minus_D:wrong | 3522 | 36.876 [31.131, 42.693] | 0.0002 |
| dory | bucket_tokens_S_minus_D:connective | 3522 | 230.738 [201.556, 258.816] | 0.0002 |
| dory | bucket_tokens_S_minus_D:unknown | 3522 | 15.705 [10.883, 20.605] | 0.0002 |
| dory | bucket_tokens_S_minus_D:final | 3522 | 0.000 [0.000, 0.000] | 1.0000 |
| dory | first_update_tokens_shared_S_minus_D_total | 3522 | -3.667 [-6.744, -0.644] | 0.0315 |
| dory | first_update_tokens_S_only | 3522 | 4.577 [3.871, 5.344] | 0.0002 |
| dory | first_update_tokens_minus_D_only | 3522 | -3.609 [-4.320, -2.947] | 0.0002 |

## H2 adjacent depths (blind, both seeds)
| model | S | D | outcome | n | estimate [95% CI] |
|---|---|---|---|---|---|
| tml | 1 | 3 | coverage_D_minus_S | 6921 | 0.005 [-0.002, 0.012] |
| tml | 1 | 3 | gen_tokens_S_minus_D_allpairs | 7236 | 151.917 [136.928, 167.217] |
| tml | 3 | 5 | coverage_D_minus_S | 7212 | 0.005 [-0.001, 0.012] |
| tml | 3 | 5 | gen_tokens_S_minus_D_allpairs | 7236 | 6.807 [-0.729, 14.338] |
| dory | 1 | 2 | coverage_D_minus_S | 7030 | -0.004 [-0.008, 0.000] |
| dory | 1 | 2 | gen_tokens_S_minus_D_allpairs | 7236 | 317.535 [291.160, 344.283] |
| dory | 2 | 4 | coverage_D_minus_S | 7120 | -0.000 [-0.004, 0.004] |
| dory | 2 | 4 | gen_tokens_S_minus_D_allpairs | 7236 | 55.179 [34.996, 75.533] |

## H3 arms
| model | P | arm | n | correct | cap | gen tok | reason tok | coverage | fu tok/step | fmt complete | fmt exact | fmt only in final |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dory | 1 | compact | 1200 | 0.818 | 0.177 | 6337 | 6270 | 0.992 | 15.9 | 0.990 | 0.800 | 0.000 |
| dory | 1 | natural | 1200 | 0.978 | 0.016 | 2763 | 2756 | 0.966 | 15.3 | – | – | – |
| dory | 1 | prose | 1200 | 0.497 | 0.503 | 7240 | 6932 | 0.993 | 16.2 | – | – | – |
| dory | 2 | natural | 1200 | 0.992 | 0.004 | 2489 | 2482 | 0.965 | 15.8 | – | – | – |
| dory | 4 | compact | 1200 | 0.878 | 0.119 | 6092 | 6017 | 0.995 | 15.6 | 0.994 | 0.852 | 0.000 |
| dory | 4 | natural | 1200 | 0.994 | 0.003 | 2424 | 2417 | 0.968 | 15.4 | – | – | – |
| dory | 4 | prose | 1200 | 0.581 | 0.417 | 6955 | 6585 | 0.997 | 16.1 | – | – | – |
| tml | 1 | compact | 1200 | 0.956 | 0.006 | 1361 | 1264 | 0.970 | 13.7 | 0.945 | 0.894 | 0.276 |
| tml | 1 | natural | 1200 | 0.953 | 0.004 | 864 | 844 | 0.900 | 13.7 | – | – | – |
| tml | 1 | prose | 1200 | 0.981 | 0.002 | 1657 | 1227 | 0.976 | 13.8 | – | – | – |
| tml | 3 | natural | 1200 | 0.998 | 0.000 | 716 | 700 | 0.938 | 12.9 | – | – | – |
| tml | 5 | compact | 1200 | 0.996 | 0.000 | 1126 | 1030 | 0.994 | 13.3 | 0.917 | 0.912 | 0.258 |
| tml | 5 | natural | 1200 | 0.998 | 0.001 | 714 | 699 | 0.936 | 13.2 | – | – | – |
| tml | 5 | prose | 1200 | 0.995 | 0.000 | 1507 | 1040 | 0.975 | 13.9 | – | – | – |

| model | contrast | n | estimate [95% CI] | q_bh |
|---|---|---|---|---|
| tml | depth_saving_tokens_natural | 1200 | 150.5 [111.6, 191.3] | 0.0002 |
| tml | accuracy_D_minus_S_natural | 1200 | 0.0 [0.0, 0.1] | 0.0002 |
| tml | depth_saving_tokens_compact | 1200 | 234.8 [193.4, 277.6] | 0.0002 |
| tml | accuracy_D_minus_S_compact | 1200 | 0.0 [0.0, 0.1] | 0.0002 |
| tml | depth_saving_tokens_prose | 1200 | 150.3 [114.6, 187.6] | 0.0002 |
| tml | accuracy_D_minus_S_prose | 1200 | 0.0 [0.0, 0.0] | 0.0032 |
| tml | saving_natural_minus_compact | 1200 | -84.3 [-140.1, -27.7] | 0.0050 |
| tml | reason_saving_natural_minus_compact | 1200 | -89.3 [-145.1, -32.9] | 0.0034 |
| tml | saving_natural_minus_prose | 1200 | 0.2 [-53.7, 55.6] | 0.9943 |
| tml | reason_saving_natural_minus_prose | 1200 | -42.1 [-95.2, 12.3] | 0.1503 |
| dory | depth_saving_tokens_natural | 1200 | 338.4 [274.7, 403.1] | 0.0002 |
| dory | accuracy_D_minus_S_natural | 1200 | 0.0 [0.0, 0.0] | 0.0006 |
| dory | depth_saving_tokens_compact | 1200 | 245.1 [190.7, 298.0] | 0.0002 |
| dory | accuracy_D_minus_S_compact | 1200 | 0.1 [0.0, 0.1] | 0.0002 |
| dory | depth_saving_tokens_prose | 1200 | 285.5 [243.3, 327.6] | 0.0002 |
| dory | accuracy_D_minus_S_prose | 1200 | 0.1 [0.1, 0.1] | 0.0002 |
| dory | saving_natural_minus_compact | 1200 | 93.4 [11.5, 176.0] | 0.0341 |
| dory | reason_saving_natural_minus_compact | 1200 | 85.5 [2.4, 168.7] | 0.0534 |
| dory | saving_natural_minus_prose | 1200 | 53.0 [-24.3, 131.7] | 0.2030 |
| dory | reason_saving_natural_minus_prose | 1200 | -8.3 [-89.6, 74.3] | 0.8903 |

## H4 arms
| model | P | budget | arm | n | correct | cap | mid regenerated | wrong answer | net tokens |
|---|---|---|---|---|---|---|---|---|---|
| dory | 1 | 4096 | deleted | 1600 | 0.974 | 0.022 | 0.976 | 0.002 | 1721 |
| dory | 1 | 4096 | incorrect | 1600 | 0.818 | 0.091 | 0.924 | 0.091 | 2390 |
| dory | 1 | 4096 | intact | 1600 | 0.982 | 0.016 | 0.941 | 0.001 | 1654 |
| dory | 1 | 4096 | neutral | 1600 | 0.921 | 0.071 | 0.956 | 0.004 | 2081 |
| dory | 1 | 4096 | superseded | 1600 | 0.968 | 0.032 | 0.927 | 0.000 | 1757 |
| dory | 1 | 8192 | deleted | 168 | 0.988 | 0.000 | 0.970 | 0.006 | 1759 |
| dory | 1 | 8192 | incorrect | 168 | 0.905 | 0.006 | 0.929 | 0.089 | 2373 |
| dory | 1 | 8192 | intact | 168 | 1.000 | 0.000 | 0.970 | 0.000 | 1501 |
| dory | 1 | 8192 | neutral | 168 | 0.976 | 0.018 | 0.958 | 0.006 | 2063 |
| dory | 1 | 8192 | superseded | 168 | 0.994 | 0.000 | 0.934 | 0.006 | 1659 |
| dory | 4 | 4096 | deleted | 1600 | 0.946 | 0.044 | 0.962 | 0.004 | 1727 |
| dory | 4 | 4096 | incorrect | 1600 | 0.797 | 0.150 | 0.908 | 0.050 | 2562 |
| dory | 4 | 4096 | intact | 1600 | 0.977 | 0.020 | 0.810 | 0.000 | 1546 |
| dory | 4 | 4096 | neutral | 1600 | 0.907 | 0.083 | 0.951 | 0.006 | 1964 |
| dory | 4 | 4096 | superseded | 1600 | 0.983 | 0.014 | 0.868 | 0.001 | 1597 |
| dory | 4 | 8192 | deleted | 168 | 0.982 | 0.000 | 0.958 | 0.006 | 1643 |
| dory | 4 | 8192 | incorrect | 168 | 0.899 | 0.006 | 0.857 | 0.083 | 2357 |
| dory | 4 | 8192 | intact | 168 | 0.994 | 0.000 | 0.827 | 0.006 | 1453 |
| dory | 4 | 8192 | neutral | 168 | 0.982 | 0.000 | 0.934 | 0.006 | 1783 |
| dory | 4 | 8192 | superseded | 168 | 0.994 | 0.000 | 0.887 | 0.006 | 1551 |
| tml | 1 | 4096 | deleted | 1600 | 0.807 | 0.039 | 0.870 | 0.037 | 883 |
| tml | 1 | 4096 | incorrect | 1600 | 0.306 | 0.004 | 0.311 | 0.576 | 765 |
| tml | 1 | 4096 | intact | 1600 | 0.892 | 0.006 | 0.465 | 0.015 | 623 |
| tml | 1 | 4096 | neutral | 1600 | 0.818 | 0.036 | 0.821 | 0.043 | 926 |
| tml | 1 | 4096 | superseded | 1600 | 0.855 | 0.021 | 0.454 | 0.013 | 652 |
| tml | 1 | 8192 | deleted | 168 | 0.827 | 0.000 | 0.875 | 0.054 | 692 |
| tml | 1 | 8192 | incorrect | 168 | 0.298 | 0.000 | 0.244 | 0.607 | 662 |
| tml | 1 | 8192 | intact | 168 | 0.899 | 0.000 | 0.512 | 0.012 | 527 |
| tml | 1 | 8192 | neutral | 168 | 0.804 | 0.042 | 0.809 | 0.059 | 1014 |
| tml | 1 | 8192 | superseded | 168 | 0.857 | 0.018 | 0.518 | 0.018 | 677 |
| tml | 5 | 4096 | deleted | 1600 | 0.865 | 0.028 | 0.728 | 0.023 | 763 |
| tml | 5 | 4096 | incorrect | 1600 | 0.320 | 0.018 | 0.211 | 0.599 | 701 |
| tml | 5 | 4096 | intact | 1600 | 0.911 | 0.004 | 0.291 | 0.016 | 494 |
| tml | 5 | 4096 | neutral | 1600 | 0.902 | 0.030 | 0.780 | 0.019 | 790 |
| tml | 5 | 4096 | superseded | 1600 | 0.916 | 0.001 | 0.337 | 0.003 | 508 |
| tml | 5 | 8192 | deleted | 168 | 0.893 | 0.018 | 0.738 | 0.024 | 796 |
| tml | 5 | 8192 | incorrect | 168 | 0.262 | 0.000 | 0.155 | 0.649 | 528 |
| tml | 5 | 8192 | intact | 168 | 0.923 | 0.000 | 0.321 | 0.006 | 437 |
| tml | 5 | 8192 | neutral | 168 | 0.946 | 0.018 | 0.798 | 0.018 | 776 |
| tml | 5 | 8192 | superseded | 168 | 0.929 | 0.000 | 0.417 | 0.000 | 446 |

| model | budget | contrast | n | estimate [95% CI] | p | q_bh |
|---|---|---|---|---|---|---|
| tml | 4096 | PRIMARY_EXPLORATORY_intact_minus_neutral_S_minus_D | 800 | 0.065 [0.036, 0.094] | 0.0001 | 0.0002 |
| tml | 4096 | intact_minus_deleted_S_minus_D | 800 | 0.039 [0.009, 0.069] | 0.0120 | 0.0229 |
| tml | 4096 | incorrect_minus_intact_S_minus_D | 800 | 0.005 [-0.029, 0.040] | 0.7818 | 0.8123 |
| tml | 4096 | superseded_minus_intact_S_minus_D | 800 | -0.042 [-0.068, -0.016] | 0.0015 | 0.0032 |
| tml | 4096 | neutral_minus_deleted_S_minus_D | 800 | -0.026 [-0.058, 0.006] | 0.1065 | 0.1607 |
| tml | 4096 | wrong_state_propagation_P1 | 800 | 0.576 [0.553, 0.600] | 0.0001 | 0.0002 |
| tml | 4096 | wrong_state_propagation_P5 | 800 | 0.599 [0.576, 0.623] | 0.0001 | 0.0002 |
| tml | 4096 | wrong_state_propagation_S_minus_D | 800 | -0.023 [-0.051, 0.006] | 0.1104 | 0.1635 |
| dory | 4096 | PRIMARY_EXPLORATORY_intact_minus_neutral_S_minus_D | 800 | -0.009 [-0.026, 0.009] | 0.3396 | 0.4453 |
| dory | 4096 | intact_minus_deleted_S_minus_D | 800 | -0.023 [-0.037, -0.009] | 0.0012 | 0.0026 |
| dory | 4096 | incorrect_minus_intact_S_minus_D | 800 | 0.016 [-0.010, 0.043] | 0.2285 | 0.3098 |
| dory | 4096 | superseded_minus_intact_S_minus_D | 800 | -0.020 [-0.034, -0.007] | 0.0052 | 0.0107 |
| dory | 4096 | neutral_minus_deleted_S_minus_D | 800 | -0.014 [-0.032, 0.004] | 0.1181 | 0.1701 |
| dory | 4096 | wrong_state_propagation_P1 | 800 | 0.091 [0.076, 0.106] | 0.0001 | 0.0002 |
| dory | 4096 | wrong_state_propagation_P4 | 800 | 0.050 [0.040, 0.061] | 0.0001 | 0.0002 |
| dory | 4096 | wrong_state_propagation_S_minus_D | 800 | 0.041 [0.023, 0.058] | 0.0001 | 0.0002 |
| tml | 8192 | PRIMARY_EXPLORATORY_intact_minus_neutral_S_minus_D | 84 | 0.117 [0.019, 0.214] | 0.0178 | 0.0324 |
| tml | 8192 | intact_minus_deleted_S_minus_D | 84 | 0.008 [-0.070, 0.080] | 0.8401 | 0.8508 |
| tml | 8192 | incorrect_minus_intact_S_minus_D | 84 | 0.099 [0.013, 0.182] | 0.0214 | 0.0380 |
| tml | 8192 | superseded_minus_intact_S_minus_D | 84 | -0.018 [-0.085, 0.049] | 0.5951 | 0.6640 |
| tml | 8192 | neutral_minus_deleted_S_minus_D | 84 | -0.109 [-0.212, -0.006] | 0.0365 | 0.0596 |
| tml | 8192 | wrong_state_propagation_P1 | 84 | 0.589 [0.530, 0.647] | 0.0001 | 0.0002 |
| tml | 8192 | wrong_state_propagation_P5 | 84 | 0.664 [0.609, 0.721] | 0.0001 | 0.0002 |
| tml | 8192 | wrong_state_propagation_S_minus_D | 84 | -0.075 [-0.146, -0.007] | 0.0339 | 0.0577 |
| dory | 8192 | PRIMARY_EXPLORATORY_intact_minus_neutral_S_minus_D | 84 | 0.027 [0.001, 0.053] | 0.0398 | 0.0637 |
| dory | 8192 | intact_minus_deleted_S_minus_D | 84 | -0.008 [-0.050, 0.025] | 0.6227 | 0.6645 |
| dory | 8192 | incorrect_minus_intact_S_minus_D | 84 | -0.012 [-0.067, 0.044] | 0.6932 | 0.7297 |
| dory | 8192 | superseded_minus_intact_S_minus_D | 84 | -0.008 [-0.027, 0.008] | 0.5091 | 0.5990 |
| dory | 8192 | neutral_minus_deleted_S_minus_D | 84 | -0.035 [-0.086, 0.010] | 0.1530 | 0.2147 |
| dory | 8192 | wrong_state_propagation_P1 | 84 | 0.107 [0.060, 0.156] | 0.0001 | 0.0002 |
| dory | 8192 | wrong_state_propagation_P4 | 84 | 0.089 [0.061, 0.118] | 0.0001 | 0.0002 |
| dory | 8192 | wrong_state_propagation_S_minus_D | 84 | 0.019 [-0.035, 0.073] | 0.5021 | 0.5990 |

## H5 paired gain by deadline
| model | contrast | deadline | n q | estimate [95% CI] | p | q_bh |
|---|---|---|---|---|---|---|
| tml | all_D-all_S | 2048 | 480 | 0.080 [0.059, 0.102] | 0.0001 | 0.0003 |
| tml | all_D-all_S | 4096 | 480 | 0.059 [0.037, 0.082] | 0.0001 | 0.0003 |
| tml | all_D-all_S | 8192 | 480 | 0.066 [0.044, 0.086] | 0.0001 | 0.0003 |
| tml | all_D-all_S | 16384 | 480 | 0.078 [0.055, 0.101] | 0.0001 | 0.0003 |
| tml | all_D-all_S | change_4096_to_16384 | 480 | 0.019 [-0.004, 0.041] | 0.1130 | 0.1474 |
| tml | deep512-sham512 | 2048 | 480 | 0.036 [0.018, 0.055] | 0.0001 | 0.0003 |
| tml | deep512-sham512 | 4096 | 480 | 0.033 [0.016, 0.051] | 0.0002 | 0.0006 |
| tml | deep512-sham512 | 8192 | 480 | 0.030 [0.013, 0.049] | 0.0014 | 0.0032 |
| tml | deep512-sham512 | 16384 | 480 | 0.022 [0.003, 0.041] | 0.0251 | 0.0396 |
| tml | deep512-sham512 | change_4096_to_16384 | 480 | -0.011 [-0.028, 0.005] | 0.1918 | 0.2301 |
| tml | deep2048-sham2048 | 2048 | 480 | 0.075 [0.055, 0.096] | 0.0001 | 0.0003 |
| tml | deep2048-sham2048 | 4096 | 480 | 0.058 [0.037, 0.080] | 0.0001 | 0.0003 |
| tml | deep2048-sham2048 | 8192 | 480 | 0.046 [0.026, 0.066] | 0.0001 | 0.0003 |
| tml | deep2048-sham2048 | 16384 | 480 | 0.040 [0.021, 0.058] | 0.0001 | 0.0003 |
| tml | deep2048-sham2048 | change_4096_to_16384 | 480 | -0.019 [-0.035, -0.002] | 0.0389 | 0.0557 |
| dory | all_D-all_S | 2048 | 480 | 0.032 [0.016, 0.049] | 0.0005 | 0.0013 |
| dory | all_D-all_S | 4096 | 480 | 0.036 [0.018, 0.056] | 0.0002 | 0.0006 |
| dory | all_D-all_S | 8192 | 480 | 0.033 [0.014, 0.054] | 0.0020 | 0.0040 |
| dory | all_D-all_S | 16384 | 480 | 0.025 [0.006, 0.045] | 0.0127 | 0.0212 |
| dory | all_D-all_S | change_4096_to_16384 | 480 | -0.011 [-0.040, 0.017] | 0.4274 | 0.4748 |
| dory | deep512-sham512 | 2048 | 480 | 0.019 [0.005, 0.033] | 0.0113 | 0.0199 |
| dory | deep512-sham512 | 4096 | 480 | -0.001 [-0.019, 0.018] | 0.9451 | 0.9451 |
| dory | deep512-sham512 | 8192 | 480 | 0.018 [0.002, 0.034] | 0.0390 | 0.0557 |
| dory | deep512-sham512 | 16384 | 480 | 0.004 [-0.013, 0.021] | 0.6607 | 0.7079 |
| dory | deep512-sham512 | change_4096_to_16384 | 480 | 0.005 [-0.020, 0.030] | 0.6937 | 0.7177 |
| dory | deep2048-sham2048 | 2048 | 480 | 0.013 [-0.004, 0.029] | 0.1507 | 0.1883 |
| dory | deep2048-sham2048 | 4096 | 480 | 0.031 [0.010, 0.052] | 0.0023 | 0.0043 |
| dory | deep2048-sham2048 | 8192 | 480 | 0.029 [0.011, 0.047] | 0.0020 | 0.0040 |
| dory | deep2048-sham2048 | 16384 | 480 | 0.015 [-0.002, 0.031] | 0.0990 | 0.1350 |
| dory | deep2048-sham2048 | change_4096_to_16384 | 480 | -0.017 [-0.043, 0.009] | 0.2190 | 0.2527 |

| file | n | exact reproduction | mean first divergence | mean length |
|---|---|---|---|---|
| h5repro_dory_p1.jsonl | 40 | 0.0 | 144.3 | 2816.0 |
| h5repro_dory_p4.jsonl | 40 | 0.0 | 123.9 | 3840.0 |
| h5repro_tml_p1.jsonl | 40 | 0.0 | 14.9 | 2918.4 |
| h5repro_tml_p5.jsonl | 40 | 0.0 | 21.9 | 3840.0 |

## H6 generation (S vs D)
| model | contrast | order | n q | estimate [95% CI] | q_bh |
|---|---|---|---|---|---|
| tml | correct_D_minus_S | original | 300 | 0.148 [0.111, 0.186] | 0.0002 |
| tml | correct_D_minus_S | balanced | 300 | 0.158 [0.123, 0.196] | 0.0002 |
| tml | correct_D_minus_S | both | 600 | 0.153 [0.127, 0.180] | 0.0002 |
| tml | n_gen_S_minus_D | original | 300 | 3255.802 [2513.980, 4050.956] | 0.0002 |
| tml | n_gen_S_minus_D | balanced | 300 | 3287.054 [2576.050, 4060.883] | 0.0002 |
| tml | n_gen_S_minus_D | both | 600 | 3271.428 [2755.573, 3809.694] | 0.0002 |
| tml | options_considered_S_minus_D | original | 300 | 0.142 [0.009, 0.273] | 0.0377 |
| tml | options_considered_S_minus_D | balanced | 300 | 0.168 [0.048, 0.287] | 0.0080 |
| tml | options_considered_S_minus_D | both | 600 | 0.155 [0.067, 0.244] | 0.0012 |
| tml | returns_to_rejected_S_minus_D | original | 300 | 6.602 [3.834, 9.798] | 0.0004 |
| tml | returns_to_rejected_S_minus_D | balanced | 300 | 6.082 [4.136, 8.296] | 0.0002 |
| tml | returns_to_rejected_S_minus_D | both | 600 | 6.342 [4.581, 8.294] | 0.0002 |
| tml | answer_revisions_S_minus_D | original | 300 | 0.760 [0.273, 1.373] | 0.0118 |
| tml | answer_revisions_S_minus_D | balanced | 300 | 0.396 [0.135, 0.741] | 0.0150 |
| tml | answer_revisions_S_minus_D | both | 600 | 0.578 [0.288, 0.925] | 0.0021 |
| dory | correct_D_minus_S | original | 300 | 0.038 [0.013, 0.065] | 0.0077 |
| dory | correct_D_minus_S | balanced | 300 | 0.040 [0.019, 0.063] | 0.0014 |
| dory | correct_D_minus_S | both | 600 | 0.039 [0.022, 0.057] | 0.0002 |
| dory | n_gen_S_minus_D | original | 300 | 1181.483 [845.325, 1539.904] | 0.0002 |
| dory | n_gen_S_minus_D | balanced | 300 | 1301.996 [963.772, 1640.810] | 0.0002 |
| dory | n_gen_S_minus_D | both | 600 | 1241.739 [1007.190, 1481.743] | 0.0002 |
| dory | options_considered_S_minus_D | original | 300 | 0.010 [-0.002, 0.023] | 0.1520 |
| dory | options_considered_S_minus_D | balanced | 300 | -0.003 [-0.017, 0.007] | 0.5803 |
| dory | options_considered_S_minus_D | both | 600 | 0.003 [-0.006, 0.013] | 0.4813 |
| dory | returns_to_rejected_S_minus_D | original | 300 | 1.954 [0.686, 3.383] | 0.0090 |
| dory | returns_to_rejected_S_minus_D | balanced | 300 | 2.268 [1.181, 3.383] | 0.0002 |
| dory | returns_to_rejected_S_minus_D | both | 600 | 2.111 [1.258, 3.000] | 0.0002 |
| dory | answer_revisions_S_minus_D | original | 300 | 0.563 [0.317, 0.824] | 0.0005 |
| dory | answer_revisions_S_minus_D | balanced | 300 | 0.385 [0.098, 0.664] | 0.0090 |
| dory | answer_revisions_S_minus_D | both | 600 | 0.474 [0.287, 0.662] | 0.0002 |

## H6 probabilities at reasoning cuts (reader D - reader S on identical prefixes)
| model | src P | cut | contrast | n | estimate [95% CI] |
|---|---|---|---|---|---|
| tml | 1 | 0 | margin_readerD_minus_readerS | 1800 | 2.462 [2.304, 2.620] |
| tml | 1 | 0 | gold_p_readerD_minus_readerS | 1800 | 0.153 [0.139, 0.167] |
| tml | 1 | 0 | entropy_readerD_minus_readerS | 1800 | -0.221 [-0.240, -0.201] |
| tml | 1 | 0 | reader_disagreement | 1800 | 0.284 [0.262, 0.306] |
| tml | 1 | 0 | repeat_noise_abs_margin_reader1 | 171 | 0.004 |
| tml | 1 | 0 | repeat_noise_abs_margin_reader5 | 171 | 0.011 |
| tml | 1 | 256 | margin_readerD_minus_readerS | 1712 | 2.998 [2.826, 3.169] |
| tml | 1 | 256 | gold_p_readerD_minus_readerS | 1712 | 0.152 [0.138, 0.167] |
| tml | 1 | 256 | entropy_readerD_minus_readerS | 1712 | -0.179 [-0.198, -0.160] |
| tml | 1 | 256 | reader_disagreement | 1712 | 0.223 [0.202, 0.244] |
| tml | 1 | 256 | repeat_noise_abs_margin_reader1 | 165 | 0.015 |
| tml | 1 | 256 | repeat_noise_abs_margin_reader5 | 165 | 0.016 |
| tml | 1 | 512 | margin_readerD_minus_readerS | 1394 | 2.217 [2.049, 2.386] |
| tml | 1 | 512 | gold_p_readerD_minus_readerS | 1394 | 0.098 [0.085, 0.112] |
| tml | 1 | 512 | entropy_readerD_minus_readerS | 1394 | -0.081 [-0.100, -0.062] |
| tml | 1 | 512 | reader_disagreement | 1394 | 0.158 [0.138, 0.178] |
| tml | 1 | 512 | repeat_noise_abs_margin_reader1 | 137 | 0.017 |
| tml | 1 | 512 | repeat_noise_abs_margin_reader5 | 137 | 0.026 |
| tml | 1 | 1024 | margin_readerD_minus_readerS | 947 | 1.500 [1.323, 1.676] |
| tml | 1 | 1024 | gold_p_readerD_minus_readerS | 947 | 0.070 [0.056, 0.084] |
| tml | 1 | 1024 | entropy_readerD_minus_readerS | 947 | -0.024 [-0.042, -0.005] |
| tml | 1 | 1024 | reader_disagreement | 947 | 0.138 [0.114, 0.163] |
| tml | 1 | 1024 | repeat_noise_abs_margin_reader1 | 87 | 0.039 |
| tml | 1 | 1024 | repeat_noise_abs_margin_reader5 | 87 | 0.031 |
| tml | 1 | 2048 | margin_readerD_minus_readerS | 617 | 1.185 [0.971, 1.408] |
| tml | 1 | 2048 | gold_p_readerD_minus_readerS | 617 | 0.045 [0.028, 0.062] |
| tml | 1 | 2048 | entropy_readerD_minus_readerS | 617 | 0.026 [0.005, 0.049] |
| tml | 1 | 2048 | reader_disagreement | 617 | 0.124 [0.095, 0.154] |
| tml | 1 | 2048 | repeat_noise_abs_margin_reader1 | 61 | 0.026 |
| tml | 1 | 2048 | repeat_noise_abs_margin_reader5 | 61 | 0.034 |
| tml | 5 | 0 | margin_readerD_minus_readerS | 1800 | 2.462 [2.301, 2.625] |
| tml | 5 | 0 | gold_p_readerD_minus_readerS | 1800 | 0.153 [0.139, 0.167] |
| tml | 5 | 0 | entropy_readerD_minus_readerS | 1800 | -0.221 [-0.240, -0.202] |
| tml | 5 | 0 | reader_disagreement | 1800 | 0.282 [0.261, 0.305] |
| tml | 5 | 0 | repeat_noise_abs_margin_reader1 | 179 | 0.003 |
| tml | 5 | 0 | repeat_noise_abs_margin_reader5 | 179 | 0.006 |
| tml | 5 | 256 | margin_readerD_minus_readerS | 1682 | 2.608 [2.447, 2.773] |
| tml | 5 | 256 | gold_p_readerD_minus_readerS | 1682 | 0.123 [0.110, 0.136] |
| tml | 5 | 256 | entropy_readerD_minus_readerS | 1682 | -0.165 [-0.183, -0.146] |
| tml | 5 | 256 | reader_disagreement | 1682 | 0.206 [0.185, 0.226] |
| tml | 5 | 256 | repeat_noise_abs_margin_reader1 | 152 | 0.008 |
| tml | 5 | 256 | repeat_noise_abs_margin_reader5 | 152 | 0.022 |
| tml | 5 | 512 | margin_readerD_minus_readerS | 1184 | 1.791 [1.623, 1.959] |
| tml | 5 | 512 | gold_p_readerD_minus_readerS | 1184 | 0.077 [0.063, 0.092] |
| tml | 5 | 512 | entropy_readerD_minus_readerS | 1184 | -0.103 [-0.124, -0.083] |
| tml | 5 | 512 | reader_disagreement | 1184 | 0.147 [0.126, 0.169] |
| tml | 5 | 512 | repeat_noise_abs_margin_reader1 | 117 | 0.019 |
| tml | 5 | 512 | repeat_noise_abs_margin_reader5 | 117 | 0.029 |
| tml | 5 | 1024 | margin_readerD_minus_readerS | 648 | 1.277 [1.048, 1.528] |
| tml | 5 | 1024 | gold_p_readerD_minus_readerS | 648 | 0.033 [0.019, 0.050] |
| tml | 5 | 1024 | entropy_readerD_minus_readerS | 648 | -0.056 [-0.081, -0.033] |
| tml | 5 | 1024 | reader_disagreement | 648 | 0.084 [0.061, 0.108] |
| tml | 5 | 1024 | repeat_noise_abs_margin_reader1 | 68 | 0.025 |
| tml | 5 | 1024 | repeat_noise_abs_margin_reader5 | 68 | 0.035 |
| tml | 5 | 2048 | margin_readerD_minus_readerS | 300 | 0.937 [0.558, 1.314] |
| tml | 5 | 2048 | gold_p_readerD_minus_readerS | 300 | 0.017 [-0.003, 0.039] |
| tml | 5 | 2048 | entropy_readerD_minus_readerS | 300 | 0.007 [-0.020, 0.037] |
| tml | 5 | 2048 | reader_disagreement | 300 | 0.076 [0.047, 0.114] |
| tml | 5 | 2048 | repeat_noise_abs_margin_reader1 | 29 | 0.033 |
| tml | 5 | 2048 | repeat_noise_abs_margin_reader5 | 29 | 0.028 |
| tml |  |  | option_switch_rate_reader1 | 3394 | 0.232 [0.220, 0.243] |
| tml |  |  | option_switch_rate_reader5 | 3394 | 0.133 [0.124, 0.141] |
| dory | 1 | 0 | margin_readerD_minus_readerS | 1800 | 0.546 [0.419, 0.672] |
| dory | 1 | 0 | gold_p_readerD_minus_readerS | 1800 | 0.030 [0.019, 0.041] |
| dory | 1 | 0 | entropy_readerD_minus_readerS | 1800 | -0.030 [-0.044, -0.016] |
| dory | 1 | 0 | reader_disagreement | 1800 | 0.180 [0.162, 0.199] |
| dory | 1 | 0 | repeat_noise_abs_margin_reader1 | 175 | 0.064 |
| dory | 1 | 0 | repeat_noise_abs_margin_reader4 | 175 | 0.007 |
| dory | 1 | 256 | margin_readerD_minus_readerS | 1800 | 0.704 [0.608, 0.798] |
| dory | 1 | 256 | gold_p_readerD_minus_readerS | 1800 | 0.052 [0.044, 0.061] |
| dory | 1 | 256 | entropy_readerD_minus_readerS | 1800 | -0.043 [-0.056, -0.031] |
| dory | 1 | 256 | reader_disagreement | 1800 | 0.145 [0.128, 0.161] |
| dory | 1 | 256 | repeat_noise_abs_margin_reader1 | 198 | 0.065 |
| dory | 1 | 256 | repeat_noise_abs_margin_reader4 | 198 | 0.000 |
| dory | 1 | 512 | margin_readerD_minus_readerS | 1800 | 0.651 [0.570, 0.732] |
| dory | 1 | 512 | gold_p_readerD_minus_readerS | 1800 | 0.041 [0.034, 0.048] |
| dory | 1 | 512 | entropy_readerD_minus_readerS | 1800 | -0.038 [-0.049, -0.027] |
| dory | 1 | 512 | reader_disagreement | 1800 | 0.118 [0.103, 0.133] |
| dory | 1 | 512 | repeat_noise_abs_margin_reader1 | 179 | 0.053 |
| dory | 1 | 512 | repeat_noise_abs_margin_reader4 | 179 | 0.005 |
| dory | 1 | 1024 | margin_readerD_minus_readerS | 1797 | 0.448 [0.389, 0.509] |
| dory | 1 | 1024 | gold_p_readerD_minus_readerS | 1797 | 0.029 [0.023, 0.034] |
| dory | 1 | 1024 | entropy_readerD_minus_readerS | 1797 | -0.024 [-0.032, -0.016] |
| dory | 1 | 1024 | reader_disagreement | 1797 | 0.087 [0.074, 0.100] |
| dory | 1 | 1024 | repeat_noise_abs_margin_reader1 | 177 | 0.065 |
| dory | 1 | 1024 | repeat_noise_abs_margin_reader4 | 177 | 0.010 |
| dory | 1 | 2048 | margin_readerD_minus_readerS | 1745 | 0.258 [0.209, 0.307] |
| dory | 1 | 2048 | gold_p_readerD_minus_readerS | 1745 | 0.014 [0.011, 0.018] |
| dory | 1 | 2048 | entropy_readerD_minus_readerS | 1745 | -0.011 [-0.017, -0.005] |
| dory | 1 | 2048 | reader_disagreement | 1745 | 0.042 [0.033, 0.051] |
| dory | 1 | 2048 | repeat_noise_abs_margin_reader1 | 172 | 0.068 |
| dory | 1 | 2048 | repeat_noise_abs_margin_reader4 | 172 | 0.013 |
| dory | 4 | 0 | margin_readerD_minus_readerS | 1800 | 0.546 [0.421, 0.672] |
| dory | 4 | 0 | gold_p_readerD_minus_readerS | 1800 | 0.030 [0.019, 0.041] |
| dory | 4 | 0 | entropy_readerD_minus_readerS | 1800 | -0.030 [-0.044, -0.015] |
| dory | 4 | 0 | reader_disagreement | 1800 | 0.180 [0.162, 0.198] |
| dory | 4 | 0 | repeat_noise_abs_margin_reader1 | 179 | 0.083 |
| dory | 4 | 0 | repeat_noise_abs_margin_reader4 | 179 | 0.001 |
| dory | 4 | 256 | margin_readerD_minus_readerS | 1800 | 0.661 [0.568, 0.754] |
| dory | 4 | 256 | gold_p_readerD_minus_readerS | 1800 | 0.043 [0.035, 0.051] |
| dory | 4 | 256 | entropy_readerD_minus_readerS | 1800 | -0.059 [-0.071, -0.046] |
| dory | 4 | 256 | reader_disagreement | 1800 | 0.135 [0.118, 0.151] |
| dory | 4 | 256 | repeat_noise_abs_margin_reader1 | 207 | 0.072 |
| dory | 4 | 256 | repeat_noise_abs_margin_reader4 | 207 | 0.002 |
| dory | 4 | 512 | margin_readerD_minus_readerS | 1800 | 0.585 [0.510, 0.662] |
| dory | 4 | 512 | gold_p_readerD_minus_readerS | 1800 | 0.030 [0.023, 0.036] |
| dory | 4 | 512 | entropy_readerD_minus_readerS | 1800 | -0.052 [-0.061, -0.042] |
| dory | 4 | 512 | reader_disagreement | 1800 | 0.101 [0.087, 0.115] |
| dory | 4 | 512 | repeat_noise_abs_margin_reader1 | 187 | 0.069 |
| dory | 4 | 512 | repeat_noise_abs_margin_reader4 | 187 | 0.003 |
| dory | 4 | 1024 | margin_readerD_minus_readerS | 1790 | 0.443 [0.385, 0.502] |
| dory | 4 | 1024 | gold_p_readerD_minus_readerS | 1790 | 0.017 [0.012, 0.022] |
| dory | 4 | 1024 | entropy_readerD_minus_readerS | 1790 | -0.041 [-0.048, -0.034] |
| dory | 4 | 1024 | reader_disagreement | 1790 | 0.075 [0.063, 0.087] |
| dory | 4 | 1024 | repeat_noise_abs_margin_reader1 | 181 | 0.066 |
| dory | 4 | 1024 | repeat_noise_abs_margin_reader4 | 181 | 0.011 |
| dory | 4 | 2048 | margin_readerD_minus_readerS | 1687 | 0.355 [0.304, 0.405] |
| dory | 4 | 2048 | gold_p_readerD_minus_readerS | 1687 | 0.008 [0.005, 0.011] |
| dory | 4 | 2048 | entropy_readerD_minus_readerS | 1687 | -0.028 [-0.033, -0.023] |
| dory | 4 | 2048 | reader_disagreement | 1687 | 0.034 [0.026, 0.043] |
| dory | 4 | 2048 | repeat_noise_abs_margin_reader1 | 153 | 0.095 |
| dory | 4 | 2048 | repeat_noise_abs_margin_reader4 | 153 | 0.016 |
| dory |  |  | option_switch_rate_reader1 | 3600 | 0.124 [0.118, 0.131] |
| dory |  |  | option_switch_rate_reader4 | 3600 | 0.112 [0.106, 0.119] |

## H1 parser audit (local LLM judges)
| judge | family | n | n_pos | n_neg | coverage | precision | npv | recall_weighted | passes_90 | agreement | kappa |
|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen | bool | 50 | 25 | 25 | 1.0 | 0.96 | 0.36 | 0.922 | True |  |  |
| qwen | logiqa | 44 | 34 | 10 | 0.886 | 0.931 | 0.2 | 0.945 | True |  |  |
| qwen | modaff | 38 | 25 | 13 | 1.0 | 1.0 | 0.231 | 0.989 | True |  |  |
| qwen | pointer | 25 | 25 | 0 | 1.0 | 1.0 |  |  | False |  |  |
| qwen | reclor | 55 | 15 | 40 | 0.927 | 0.727 | 0.075 | 0.854 | False |  |  |
| qwen | swap | 50 | 25 | 25 | 1.0 | 0.96 | 0.08 | 0.496 | False |  |  |
| qwen | swap_v2fresh | 50 | 25 | 25 | 1.0 | 0.96 | 0.08 | 0.895 | False |  |  |
| qwen | all_synthetic | 213 | 125 | 88 | 1.0 | 0.976 | 0.182 |  | False |  |  |
| qwen | all_logic | 99 | 49 | 50 | 0.909 | 0.875 | 0.1 |  | False |  |  |
| glm | bool | 50 | 25 | 25 | 1.0 | 1.0 | 0.28 | 0.916 | True |  |  |
| glm | logiqa | 45 | 35 | 10 | 1.0 | 0.829 | 0.2 | 0.939 | False |  |  |
| glm | modaff | 38 | 25 | 13 | 1.0 | 1.0 | 0.231 | 0.989 | True |  |  |
| glm | pointer | 25 | 25 | 0 | 1.0 | 1.0 |  |  | False |  |  |
| glm | reclor | 55 | 15 | 40 | 1.0 | 0.933 | 0.1 | 0.886 | False |  |  |
| glm | swap | 50 | 25 | 25 | 1.0 | 0.96 | 0.04 | 0.486 | False |  |  |
| glm | swap_v2fresh | 50 | 25 | 25 | 1.0 | 1.0 | 0.04 | 0.895 | False |  |  |
| glm | all_synthetic | 213 | 125 | 88 | 1.0 | 0.992 | 0.136 |  | False |  |  |
| glm | all_logic | 100 | 50 | 50 | 1.0 | 0.86 | 0.12 |  | False |  |  |
| consensus | bool | 47 | 24 | 23 | 1.0 | 1.0 | 0.304 | 0.918 | True |  |  |
| consensus | logiqa | 35 | 25 | 10 | 1.0 | 0.96 | 0.2 | 0.947 | True |  |  |
| consensus | modaff | 38 | 25 | 13 | 1.0 | 1.0 | 0.231 | 0.989 | True |  |  |
| consensus | pointer | 25 | 25 | 0 | 1.0 | 1.0 |  |  | False |  |  |
| consensus | reclor | 46 | 9 | 37 | 1.0 | 0.889 | 0.054 | 0.875 | False |  |  |
| consensus | swap | 47 | 25 | 22 | 1.0 | 0.96 | 0.0 | 0.476 | False |  |  |
| consensus | swap_v2fresh | 48 | 24 | 24 | 1.0 | 1.0 | 0.042 | 0.895 | False |  |  |
| consensus | all_synthetic | 205 | 123 | 82 | 1.0 | 0.992 | 0.134 |  | False |  |  |
| consensus | all_logic | 81 | 34 | 47 | 1.0 | 0.941 | 0.085 |  | False |  |  |
| qwen~glm | all | 312 |  |  |  |  |  |  |  | 0.917 | 0.555 |
| qwen | modaff_parser_v2 | 38 |  |  |  | 1.0 |  | 0.989 | True |  |  |
| qwen | swap_parser_v2 | 50 |  |  |  | 0.935 |  | 0.934 | True |  |  |
| qwen | pointer_parser_v2 | 25 |  |  |  | 1.0 |  | 1.0 | True |  |  |
| qwen | bool_parser_v2 | 50 |  |  |  | 0.96 |  | 0.922 | True |  |  |
| glm | modaff_parser_v2 | 38 |  |  |  | 1.0 |  | 0.989 | True |  |  |
| glm | swap_parser_v2 | 50 |  |  |  | 0.957 |  | 0.936 | True |  |  |
| glm | pointer_parser_v2 | 25 |  |  |  | 1.0 |  | 1.0 | True |  |  |
| glm | bool_parser_v2 | 50 |  |  |  | 1.0 |  | 0.916 | True |  |  |
| consensus | modaff_parser_v2 | 38 |  |  |  | 1.0 |  | 0.989 | True |  |  |
| consensus | swap_parser_v2 | 47 |  |  |  | 0.978 |  | 0.933 | True |  |  |
| consensus | pointer_parser_v2 | 25 |  |  |  | 1.0 |  | 1.0 | True |  |  |
| consensus | bool_parser_v2 | 47 |  |  |  | 1.0 |  | 0.922 | True |  |  |

## Natural-data proxies (G1, exploratory)
| proxy | model | contrast | n q | estimate [95% CI] | q_bh |
|---|---|---|---|---|---|
| math_equations | tml | eq_unique_verified_S_minus_D | 600 | -0.166 [-0.558, 0.187] | 0.4033 |
| math_equations | tml | eq_wrong_S_minus_D | 600 | 1.412 [-0.281, 4.325] | 0.3049 |
| math_equations | tml | n_reason_tok_S_minus_D | 600 | 775.716 [476.457, 1103.409] | 0.0002 |
| math_equations | dory | eq_unique_verified_S_minus_D | 600 | 0.271 [0.028, 0.529] | 0.0432 |
| math_equations | dory | eq_wrong_S_minus_D | 600 | 0.236 [0.066, 0.410] | 0.0097 |
| math_equations | dory | n_reason_tok_S_minus_D | 600 | 447.669 [290.917, 610.760] | 0.0002 |
| logic_arguments | tml | options_considered_S_minus_D | 800 | 0.132 [0.062, 0.202] | 0.0002 |
| logic_arguments | tml | returns_to_rejected_S_minus_D | 800 | 7.646 [5.921, 9.496] | 0.0002 |
| logic_arguments | tml | answer_revisions_S_minus_D | 800 | 0.714 [0.432, 1.035] | 0.0003 |
| logic_arguments | tml | n_gen_S_minus_D | 800 | 3402.827 [3000.317, 3823.786] | 0.0002 |
| logic_arguments | dory | options_considered_S_minus_D | 800 | 0.002 [-0.004, 0.008] | 0.5259 |
| logic_arguments | dory | returns_to_rejected_S_minus_D | 800 | 2.588 [1.743, 3.472] | 0.0002 |
| logic_arguments | dory | answer_revisions_S_minus_D | 800 | 0.459 [0.286, 0.632] | 0.0002 |
| logic_arguments | dory | n_gen_S_minus_D | 800 | 1384.511 [1174.656, 1599.308] | 0.0002 |

