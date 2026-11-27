# IN_BYTES 보존 후속 진단 (CPU·오프라인)

공유 native 학습 reference 20,000행과 기존 생성 CSV 36개만 비교했다. 3개 학습 seed(42·43·44), 각 3개 추출 seed(96001·96002·96003)를 동일 가중했다. FINAL workload, query 정답, oracle label은 읽지 않았다.

`S=N×μ`에서 `N`과 `S`는 20,000행 기준으로 환산했다. `ΔS=ΔN(μg+μr)/2+Δμ(Ng+Nr)/2`의 두 항은 대칭적/Shapley 산술 분해이며 인과 효과가 아니다. 조건부 평균은 CSV별 평균의 평균이며, seed를 합친 pooled 평균과 다를 수 있다.

| mode | 집단 | count | 평균 bytes | 합계 오차 | count 기여 | 평균 기여 |
|---|---|---:|---:|---:|---:|---:|
| native_dense | ALL | 20000.0 | 3982.0 | -19.34% | +0.00pp | -19.34pp |
| native_dense | TCP | 15523.4 | 4084.1 | -36.13% | +0.53pp | -36.66pp |
| native_dense | UDP | 4399.4 | 3802.5 | +1250.76% | -7.52pp | +1258.28pp |
| byte_conditioned | ALL | 20000.0 | 3552.7 | -28.04% | +0.00pp | -28.04pp |
| byte_conditioned | TCP | 15074.4 | 4139.9 | -33.97% | -0.29pp | -33.68pp |
| byte_conditioned | UDP | 2257.1 | 741.6 | -12.05% | -114.13pp | +102.09pp |
| mean_control | ALL | 20000.0 | 3603.1 | -27.02% | +0.00pp | -27.02pp |
| mean_control | TCP | 15074.4 | 4133.8 | -34.37% | -0.45pp | -33.92pp |
| mean_control | UDP | 2257.1 | 748.4 | +9.36% | -104.65pp | +114.01pp |
| mixture_sample | ALL | 20000.0 | 3632.1 | -26.43% | +0.00pp | -26.43pp |
| mixture_sample | TCP | 15074.4 | 4299.4 | -32.19% | -0.66pp | -31.53pp |
| mixture_sample | UDP | 2257.1 | 701.7 | -13.29% | -107.60pp | +94.31pp |

기여의 분모는 각 집단의 reference 합계다. ALL count 기여는 행수 정규화 때문에 0이다.

## 핵심 진단

- TCP: 합계 -32.19% 중 count 기여 -0.66pp, 조건부 평균 기여 -31.53pp다. 평균적으로 부족한 질량은 조건부 크기에서 크게 발생한다.
- TCP ≥64KiB: reference 35행, 25.107 MB(전체 TCP 질량 25.78%). mixture_sample은 평균 25.1행을 만들지만 6.962 MB에 그친다. 이 bin의 부족분은 reference TCP 합계의 18.63pp다.
- TCP 16–64KiB: reference 33.328 MB, mixture_sample 19.346 MB; 차이 -14.35pp다.
- UDP: 합계 오차 -13.29%는 count 기여 -107.60pp와 조건부 평균 기여 +94.31pp의 상쇄다. 합계만으로 categorical 보존을 판단하면 안 된다.
- byte_conditioned/mean_control/mixture_sample의 동일 seed PROTOCOL 배열은 모두 같다. 따라서 이번 byte 수선만으로 protocol count 오차를 고칠 수 없다.

## 학습 seed별 차이

| 학습 seed | TCP count | UDP count | TCP 평균 bytes | UDP 평균 bytes | ALL 합계 MB |
|---|---:|---:|---:|---:|---:|
| 42 | 10511.7 | 4250.3 | 3434.5 | 456.4 | 45.681 |
| 43 | 19819.3 | 63.7 | 4287.8 | 1117.9 | 85.396 |
| 44 | 14892.3 | 2457.3 | 5175.8 | 530.7 | 86.848 |

UDP count 변동의 99.98%는 이 9개 CSV 안에서 학습 seed 평균 차이가 차지한다. 3개 학습 seed뿐이므로 모집단 추정이 아닌 기술통계다.

## 구현에서 확인한 범위와 다음 실험

`train_output_heads.prepare_features`는 encoder posterior 표본의 decoder base feature로 학습한다. byte head와 repair는 실제 archive의 DST/protocol/component를 teacher forcing한다. `repair_generator`는 표준정규 prior의 decoder feature에 생성 category를 넣는다. 따라서 feature 분포와 조건부 label 분포 차이가 후보 원인이다. 이 출력 CSV 감사만으로 원인이 입증되지는 않았다.

후속 학습은 query 정답 대신 native 학습 행에서 protocol/byte mass와 큰-flow 표현을 보존하도록 설계하고, prior feature와 posterior feature에서 categorical 분포가 얼마나 달라지는지 별도 확인하는 것이 타당하다. TCP tail 복원과 UDP count/평균을 각각 보고해야 상쇄와 seed 불안정성을 구분할 수 있다.

## 산출물과 검증

- `diagnosis_brief.json`: 주요 수치와 핵심 진단의 소형 JSON.
- `summary.json`: 3개 주요 집단의 mode·seed별 요약, 크기 bin, 변동, 입력 SHA256.
- `protocol_decomposition.csv`: 관측된 모든 protocol의 2요인 분해. 빈 집단의 평균은 `mean_defined=false`로 표시하며, 0 확장은 산술 계산을 위한 규약이다.
- `protocol_size_bins.csv`: 모든 protocol 및 5개 bytes bin의 동일 분해.
- `reproduce.sh`: 같은 입력으로 CPU 재현.
- 최대 보존식 잔차: protocol 1.12e-08 bytes, bin 5.59e-09 bytes. protocol별 합과 ALL 합의 일치를 확인했다. 기존 run/모델/frozen 파일은 변경하지 않았다.
