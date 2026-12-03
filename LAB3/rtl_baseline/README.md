# LAB 3 Audio Equalizer — RTL baseline

[Giải thích thiết kế và trạng thái nạp FPGA (TXT)](giai_thich_thiet_ke.txt)

## 1.1 Purpose and scope

Lõi PCM mono cho equalizer 3 band 48 kHz. Nguồn thiết kế:

- [Đề LAB 3](../../2025-02-06-DSPonFPGALab3.pdf) yêu cầu ít nhất ba band, chỉnh gain từng band và kiểm tra bằng mô phỏng.
- [Tài liệu kiến trúc LAB 3](../kiếntrúc_hệsố_LAB3.docx) §1–5 và [golden model](../python/golden_eq.py) chốt kiến trúc, hệ số, độ rộng, làm tròn và vector chuẩn.
- [FIR baseline LAB 2](../../filter/fir_baseline.sv) minh họa tích chập trực tiếp và handshake. [FIR folded LAB 2](../../filter/fir_folded.sv) là mẫu cho bộ đếm tap và accumulator. Lõi LAB 3 gộp đường trễ, dùng cặp tap đối xứng và giữ 26 bit giữa hai phép lọc và bộ trộn. [Fixed-point LAB 2](../../filter/fixed_point_saturate.sv) là tham chiếu cho bước làm tròn nửa lên và bão hòa cuối.

## 2.3 Compliance declaration

Giao tiếp valid/ready nội bộ của LAB 3. Áp dụng VLSIT RTL Design Rule v2 cho mã RTL mới.

## 3. Yêu cầu

| ID | Hành vi |
|---|---|
| REQ-001 | Một mẫu PCM 24 bit mỗi 256 clock ở 12,288 MHz, tương ứng 48 kHz. Chỉ dịch lịch sử tại cạnh nhận mẫu. Reset xóa lịch sử và hủy mẫu đang xử lý. |
| REQ-002 | Hai FIR thông thấp dùng chung 503 mẫu lịch sử. LPF 250 Hz có 503 tap. LPF 4 kHz có 49 tap ở vị trí 227–275, đệm 0 ở hai đầu. Dùng 252 hệ số đối xứng, 18 bit Q1.17, accumulator 42 bit. |
| REQ-003 | Làm tròn từng LPF bằng `(acc + 65536) >> 17` theo số có dấu. Tạo bass = L, mid = H − L, treble = x[n−251] − H. Giữ cả ba band ở 26 bit. |
| REQ-004 | Gain từng band lấy từ bảng Q4.14 25 mức, −12 đến +12 dB. Chốt gain lúc nhận mẫu. Cộng đủ ba tích rồi cộng 8192, dịch phải 14 và bão hòa về 24 bit. |
| REQ-005 | Gain cả ba band bằng 0 dB cho `y[n] = x[n−251]` đúng từng bit, với mẫu chỉ số âm bằng 0. |

## 5.1 Block responsibilities

`m_lab3_eq` nối `m_lab3_eq_split` (đường trễ, hai LPF, tách band) với `m_lab3_eq_mix` (chốt gain, cộng, bão hòa, chốt kết quả và các band quan sát).

## 6.1 Interface inventory

Clock/reset, luồng PCM vào, chỉ số gain, luồng PCM ra kèm band quan sát.

## 6.2 Complete port list

| Cổng trên `m_lab3_eq` | Hành vi |
|---|---|
| `i_clk_core`, `i_rst_n_core` | Một miền clock, reset tích cực thấp, assert bất đồng bộ và nhả đồng bộ từ bên ngoài. |
| `i_valid`, `o_ready`, `i_sample[23:0]` | Nhận một mẫu tại cạnh lên khi `i_valid & o_ready`. Mẫu biểu diễn bằng bù hai. |
| `i_gain_bass[4:0]`, `i_gain_mid[4:0]`, `i_gain_treble[4:0]` | 0 → −12 dB, 12 → 0 dB, 24 → +12 dB. Mã dự phòng 25–31 về 0 dB. |
| `o_valid`, `o_sample[23:0]` | Một xung valid cho mỗi mẫu, không có backpressure ở đầu ra. Dữ liệu giữ đến kết quả tiếp theo. |
| `o_bass[25:0]`, `o_mid[25:0]`, `o_treble[25:0]` | Các band bù hai trước gain, đi cùng `o_valid`. |

## 7.1 Clock domains

Một miền `core` ở 12,288 MHz cho toàn bộ lõi.

## 7.3 Reset domains and sequencing

`i_rst_n_core` xuống thấp xóa lịch sử, accumulator, trạng thái và output. Sau khi nhả reset đồng bộ từ bên ngoài, lõi sẵn sàng nhận mẫu mới.

## 8. Parameters and configurations

Một cấu hình cố định theo bộ hệ số handover. Gain thay đổi qua cổng, không cần elaboration lại.

## 9. Data representation and arithmetic

Các bus dữ liệu biểu diễn số bù hai. Cặp mẫu cộng ở 25 bit, tích và accumulator giữ 42 bit theo giới hạn của hệ số handover. Tổng tích gain có 46 bit trước khi làm tròn và bão hòa.

## 10.1 Modes and state transitions

Đợi mẫu → MAC → chốt band → đợi mẫu. Mixer chốt kết quả một clock sau khi chốt band.

## 10.2 Operations

Nếu nhận mẫu tại cạnh E0, E1–E252 thực hiện tap 0–251. Với k < 251, pre-add hai mẫu `x[n−k] + x[n−(502−k)]` rồi nhân với hệ số của mỗi LPF. Tap 251 lấy mẫu giữa đúng một lần. E253 chốt ba band, E254 chốt output và phát `o_valid`. Core có thể nhận mẫu mới ở E254. Trễ 251 mẫu của bộ lọc và 254 clock xử lý là hai đại lượng riêng.

## 12. Error handling and recovery

Mẫu chỉ được nhận khi ready. Gain 25–31 dùng hệ số 0 dB. Reset hủy giao dịch đang xử lý.

## 14.2 RTL hierarchy

`m_lab3_eq` → `m_lab3_eq_split` và `m_lab3_eq_mix`.

## 14.3 Synthesis assumptions

Một shift register dùng chung và hai MAC song song. Timing trên bo mạch cần được kiểm tra với project Quartus của DE10 Standard.

## Tích hợp với DE10 Standard

Top [DE10_Standard_golden_top](../../wave_generator/00_src/DE10_Standard_golden_top.sv) có tham số `LAB3_EQ_EN`. Đặt bằng `1` để đưa mẫu từ DDS qua EQ rồi đến I²S TX. Giá trị mặc định `0` chọn datapath LAB 2.

| Công tắc ở chế độ LAB 3 | Tác dụng |
|---|---|
| SW9 | 0 chọn DDS trực tiếp, 1 chọn đầu ra EQ. Lõi vẫn cập nhật lịch sử trong lúc bypass. |
| SW3 | Bass 0 dB hoặc +6 dB. |
| SW2 | Mid 0 dB hoặc +6 dB. |
| SW1 | Treble 0 dB hoặc +6 dB. |

Các công tắc đi qua luồng đồng bộ và chờ ổn định hiện có của top. SW0 không điều khiển duty trong chế độ LAB 3, duty giữ ở 50%. TX nhận kết quả của frame trước vì EQ phát kết quả sau 254 clock còn TX chốt mẫu mỗi 256 clock.

Mô phỏng đường DDS → EQ → I²S trên top cấp bo từ thư mục `wave_generator/02_sim`:

```sh
xrun -64bit -sv -timescale 1ns/1ps +define+LAB_SIM_PLL \
  -f ../files.f ../01_tb/lab3_de10_tb.sv -top tb_lab3_de10
```

Testbench top đã kiểm tra 2.505 frame (2.000 EQ, 505 bypass), 120.192 bit dữ liệu I²S và hiệu ứng của từng công tắc gain. Mô phỏng dùng mô hình PLL hành vi và quan sát chân số I²S, không mô phỏng tín hiệu analog của codec.

Khi đưa vào Quartus, dùng top cấp bo với tham số trên và kiến trúc PLL phần cứng. Bản tích hợp này dùng DDS nội bộ. Demo từ mic/line-in cần thêm I²S RX và đường ADC. Chưa tạo file nạp hoặc xác nhận timing trên bo.

## 15. Kiểm tra

So từng band và mẫu kết quả với [vector handover](../handover/vectors/README_vectors.txt). Kiểm tra thêm lịch valid/ready, gain đổi theo mẫu, reset giữa chừng và hai biên bão hòa.

| Nhóm kiểm tra | Số lượt | Điều kiện đạt |
|---|---:|---|
| Impulse, multitone mức thấp, multitone mức cao, chirp, nhiễu full-scale, sóng vuông | 24 | Bốn bộ gain cho mỗi tín hiệu. Bass, mid, treble và PCM ra khớp từng bit, kể cả tại hai biên bão hòa. |
| Đổi gain theo từng mẫu và gửi ở khoảng cách 254 clock | 1 | Quét đủ mã gain 0–31. Có cạnh vừa xuất mẫu cũ vừa nhận mẫu mới. |
| Reset giữa phép tích chập | 1 | Hủy mẫu đang xử lý, trở lại ready và tiếp tục chạy loạt impulse. |

Chạy trong `LAB3/rtl_baseline`:

```sh
xrun -64bit -f filelist.f sim/tb_lab3_eq.sv -top tb_lab3_eq
```

Thêm `-access +r +impulse_only +trace` để chạy nhanh các ca impulse và xuất `lab3_impulse.vcd` cho ca impulse 0 dB. Các điểm quan sát chính là `reg_tap`, `reg_acc_low`, `reg_acc_high`, `reg_band_valid` trong `dut.u_lab3_eq_split`, cùng `o_valid`, `o_sample` và ba band ở top.

Kiểm tra quy tắc RTL và cấu trúc tổng hợp ở cùng thư mục:

```sh
skill=../../VLSIT_ASIC_SOC_AI_SKILLS/.agents/skills/vlsit-rtl-generator
python3 "$skill/scripts/vlsit_rtl_check.py" check rtl
yosys -Q -p 'read_verilog -sv -I../handover/coeffs rtl/m_lab3_eq_split.sv rtl/m_lab3_eq_mix.sv rtl/m_lab3_eq.sv; hierarchy -check -top m_lab3_eq; proc; opt; wreduce; opt; check -assert; stat'
```

### Kết quả đã kiểm tra

- Xcelium 20.09 mô phỏng thành công 25 lượt luồng PCM, tổng 103.424 mẫu, và ca reset giữa chừng. Khi đổi phép trừ thành phép cộng ở nhánh treble trên một bản sao tạm, testbench báo lỗi tại mẫu impulse số 227.
- Checker của VLSIT báo 0 lỗi và 0 cảnh báo trên ba module. Yosys `check -assert` báo 0 vấn đề sau elaboration và tối ưu; đường trễ được triển khai bằng thanh ghi như dự kiến.
- Kiểm tra elaboration của skill dùng plugin `yosys-slang` chưa chạy được vì plugin chưa có. Chưa chạy lint đầy đủ hoặc kiểm tra timing và tài nguyên trên FPGA.
