`timescale 1ns/1ps
// CP0 register-file testbench.
// Clock period 10 (posedge at 5,15,...). Inputs change at posedge+2; every output is compared at +1, +3, +9.
// Stimulus restrictions (behaviour not pinned down by the prompt / by the graded evidence):
//   * a register write (we_i) is never applied on the same edge as a recognised exception type (1,8,a,c,d,e)
//   * COUNT/COMPARE writes are not applied on an edge where count_o == compare_o != 0
//   * overflow (0xc) in a delay slot is never applied while EXL = 0
//   * CAUSE writes carry data_i[23:22] = 0 (which Cause bits besides IP[1:0] are writable is not specified)
//   * all registers are compared fully on every sample; data_o only for the defined read addresses (and while rst=1)
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg         rst, we, dl;
  reg  [4:0]  wa, ra;
  reg  [31:0] din, exc, cur;
  reg  [5:0]  intr;

  wire [31:0] do_r, cnt_r, cmp_r, sts_r, cas_r, epc_r, cfg_r, pid_r;
  wire        ti_r;
  wire [31:0] do_d, cnt_d, cmp_d, sts_d, cas_d, epc_d, cfg_d, pid_d;
  wire        ti_d;

  RefModule u_ref (.clk(clk), .rst(rst), .we_i(we), .waddr_i(wa), .raddr_i(ra), .data_i(din), .excepttype_i(exc),
                   .int_i(intr), .current_inst_addr_i(cur), .is_in_delayslot_i(dl),
                   .data_o(do_r), .count_o(cnt_r), .compare_o(cmp_r), .status_o(sts_r), .cause_o(cas_r),
                   .epc_o(epc_r), .config_o(cfg_r), .prid_o(pid_r), .timer_int_o(ti_r));
  TopModule u_dut (.clk(clk), .rst(rst), .we_i(we), .waddr_i(wa), .raddr_i(ra), .data_i(din), .excepttype_i(exc),
                   .int_i(intr), .current_inst_addr_i(cur), .is_in_delayslot_i(dl),
                   .data_o(do_d), .count_o(cnt_d), .compare_o(cmp_d), .status_o(sts_d), .cause_o(cas_d),
                   .epc_o(epc_d), .config_o(cfg_d), .prid_o(pid_d), .timer_int_o(ti_d));

  integer errors  = 0;
  integer samples = 0;

  // equality that ignores bits where the reference is X/Z
  function automatic bit same32(input [31:0] r, input [31:0] d);
    integer i;
    begin
      if (^r !== 1'bx) same32 = (r === d);
      else if (r === {32{1'bx}}) same32 = 1'b1;
      else begin
        same32 = 1'b1;
        for (i = 0; i < 32; i = i + 1)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same32 = 1'b0;
      end
    end
  endfunction

  task automatic check;
    reg bad;
    begin
      samples = samples + 1;
      bad = !same32(do_r, do_d) || !same32(cnt_r, cnt_d) || !same32(cmp_r, cmp_d) || !same32(sts_r, sts_d) ||
            !same32(cas_r, cas_d) || !same32(epc_r, epc_d) || !same32(cfg_r, cfg_d) || !same32(pid_r, pid_d) ||
            (ti_r !== 1'bx && ti_r !== ti_d);
      if (bad) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst=%b we=%b wa=%0d ra=%0d din=%h exc=%h int=%h cur=%h dl=%b\n   ref: do=%h cnt=%h cmp=%h sts=%h cas=%h epc=%h cfg=%h pid=%h ti=%b\n   dut: do=%h cnt=%h cmp=%h sts=%h cas=%h epc=%h cfg=%h pid=%h ti=%b",
                   $time, rst, we, wa, ra, din, exc, intr, cur, dl,
                   do_r, cnt_r, cmp_r, sts_r, cas_r, epc_r, cfg_r, pid_r, ti_r,
                   do_d, cnt_d, cmp_d, sts_d, cas_d, epc_d, cfg_d, pid_d, ti_d);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  // ------------------------------------------------------------------ stimulus
  reg [31:0] seed = 32'h0C90_0009;
  function automatic [31:0] rnd32(input integer dummy);
    rnd32 = $random(seed);
  endfunction

  function automatic bit is_known_exc(input [31:0] e);
    is_known_exc = (e == 32'h1 || e == 32'h8 || e == 32'hA || e == 32'hC || e == 32'hD || e == 32'hE);
  endfunction

  // one cycle: wait for the edge, change inputs at +2 (with the safety filter described above)
  task automatic drive(input r, input w, input [4:0] a_w, input [4:0] a_r, input [31:0] d,
                       input [31:0] e, input [5:0] i, input [31:0] c, input dly);
    reg w_f, dly_f; reg [31:0] d_f;
    begin
      @(posedge clk); #2;
      w_f = w; dly_f = dly; d_f = d;
      if (is_known_exc(e)) w_f = 1'b0;
      if (e == 32'hC && dly_f && sts_r[1] !== 1'b1) dly_f = 1'b0;
      if (w_f && (a_w == 5'd9 || a_w == 5'd11) && cmp_r !== 32'd0 && cnt_r === cmp_r) w_f = 1'b0;
      if (w_f && a_w == 5'd13) d_f[23:22] = 2'b00;
      rst = r; we = w_f; wa = a_w; ra = a_r; din = d_f; exc = e; intr = i; cur = c; dl = dly_f;
    end
  endtask

  // idle cycle with a given read address
  task automatic idle(input [4:0] a_r);
    drive(1'b0, 1'b0, rnd32(0), a_r, rnd32(0), 32'd0, rnd32(0), rnd32(0), rnd32(0));
  endtask

  task automatic read_all;
    integer q;
    begin
      for (q = 0; q < 32; q = q + 1) drive(1'b0, 1'b0, rnd32(0), q, rnd32(0), 32'd0, rnd32(0), rnd32(0), rnd32(0));
    end
  endtask

  reg [31:0] etab [0:5];
  initial begin
    etab[0] = 32'h1; etab[1] = 32'h8; etab[2] = 32'hA; etab[3] = 32'hC; etab[4] = 32'hD; etab[5] = 32'hE;
  end

  function automatic [4:0] pick_raddr(input [31:0] r);
    case (r[3:0])
      0, 1: pick_raddr = 5'd9;
      2:    pick_raddr = 5'd11;
      3, 4: pick_raddr = 5'd12;
      5, 6: pick_raddr = 5'd13;
      7, 8: pick_raddr = 5'd14;
      9:    pick_raddr = 5'd15;
      10:   pick_raddr = 5'd16;
      default: pick_raddr = r[12:8];
    endcase
  endfunction

  function automatic [31:0] pick_data(input [31:0] r1, input [31:0] r2);
    case (r1[3:0])
      0: pick_data = 32'h0;
      1: pick_data = 32'hFFFFFFFF;
      2: pick_data = 32'hFFFFFFFE;
      3: pick_data = 32'h80000000;
      4: pick_data = 32'h00000002;
      5: pick_data = 32'h00000003;
      6: pick_data = {r2[31:2], 2'b00};
      7: pick_data = r2 | 32'h00000002;
      8: pick_data = r2 & ~32'h00000002;
      default: pick_data = r2;
    endcase
  endfunction

  function automatic [31:0] pick_addr(input [31:0] r1, input [31:0] r2);
    case (r1[2:0])
      0: pick_addr = 32'd0;
      1: pick_addr = {30'd0, r2[1:0]};
      2: pick_addr = 32'd4;
      3: pick_addr = 32'hFFFFFFFC;
      4: pick_addr = {26'd0, r2[5:0]};
      default: pick_addr = r2;
    endcase
  endfunction

  integer n, k, j, t, x;
  reg [31:0] r1, r2, r3, dd, ee, aa;
  reg [4:0]  ww;
  reg        ww_en, dly_v;

  initial begin
    rst = 1'b1; we = 1'b0; wa = 5'd0; ra = 5'd0; din = 32'd0; exc = 32'd0; intr = 6'd0; cur = 32'd0; dl = 1'b0;
    // ---- reset (with garbage on the other inputs; reset dominates), then the reset values of every register
    drive(1'b1, 1'b1, 5'd12, 5'd12, 32'hFFFF_FFFF, 32'h1, 6'h3F, 32'h1234, 1'b1);
    drive(1'b1, 1'b1, 5'd9,  5'd9,  32'h1234_5678, 32'h0, 6'h2A, 32'h4321, 1'b0);
    drive(1'b1, 1'b0, 5'd0,  5'd16, 32'h0, 32'h0, 6'h15, 32'h0, 1'b0);
    read_all;
    // ---- write every address with distinct data, read everything back, twice (second time inverted)
    for (k = 0; k < 2; k = k + 1) begin
      for (j = 0; j < 32; j = j + 1) begin
        dd = (32'h9E3779B9 * (j + 1 + 40 * k)) ^ (k ? 32'hFFFFFFFF : 32'h0);
        drive(1'b0, 1'b1, j, pick_raddr(rnd32(0)), dd, 32'd0, rnd32(0), rnd32(0), rnd32(0));
        read_all;
      end
    end
    // ---- exception matrix: every type x EXL(0/1) x delay slot(0/1) x two addresses, with read-back
    for (t = 0; t < 6; t = t + 1)
      for (x = 0; x < 16; x = x + 1) begin
        // set STATUS (EXL = x[0]) through a normal write; cause write with some IP bits
        drive(1'b0, 1'b1, 5'd12, 5'd12, {rnd32(0) | 32'h10000000} & ~32'h2 | {30'd0, x[0], 1'b0}, 32'd0, rnd32(0), rnd32(0), rnd32(0));
        drive(1'b0, 1'b1, 5'd13, 5'd13, rnd32(0), 32'd0, rnd32(0), rnd32(0), rnd32(0));
        drive(1'b0, 1'b1, 5'd14, 5'd14, rnd32(0), 32'd0, rnd32(0), rnd32(0), rnd32(0));
        aa = (x[3]) ? (rnd32(0) & 32'h3F) : rnd32(0);
        drive(1'b0, 1'b0, 5'd0, 5'd12, rnd32(0), etab[t], rnd32(0), aa, x[1]);
        idle(5'd13); idle(5'd14); idle(5'd12);
        // a second exception right behind it (EXL is now 1 unless ERET)
        drive(1'b0, 1'b0, 5'd0, 5'd13, rnd32(0), etab[(t + x) % 6], rnd32(0), aa ^ 32'h100, x[2]);
        idle(5'd13); idle(5'd14); idle(5'd12);
        // ERET, then another exception
        drive(1'b0, 1'b0, 5'd0, 5'd12, rnd32(0), 32'hE, rnd32(0), aa, 1'b0);
        idle(5'd12);
        drive(1'b0, 1'b0, 5'd0, 5'd14, rnd32(0), etab[(t + 2 * x) % 6], rnd32(0), aa + 32'd16, x[3]);
        idle(5'd13); idle(5'd14); idle(5'd12);
      end
    // ---- timer interrupt: compare ahead of count, write count near compare, compare cleared, compare = 0, wrap
    for (k = 0; k < 24; k = k + 1) begin
      // COMPARE = count + small distance
      drive(1'b0, 1'b1, 5'd11, 5'd11, cnt_r + (k % 8) + ((k >= 16) ? 8 : 0), 32'd0, rnd32(0), rnd32(0), rnd32(0));
      repeat (4 + (k % 8) + ((k >= 16) ? 8 : 0)) idle(pick_raddr(rnd32(0)));
      idle(5'd11); idle(5'd9); idle(5'd12);
      if (k % 3 == 0) begin
        drive(1'b0, 1'b1, 5'd11, 5'd11, 32'd0, 32'd0, rnd32(0), rnd32(0), rnd32(0));   // compare := 0 clears the interrupt
        idle(5'd11); idle(5'd11);
      end else if (k % 3 == 1) begin
        drive(1'b0, 1'b1, 5'd11, 5'd11, cnt_r + 40, 32'd0, rnd32(0), rnd32(0), rnd32(0));  // new compare clears it
        idle(5'd9);
      end
      // COUNT := compare - small value, so the match happens soon after the write
      drive(1'b0, 1'b1, 5'd9, 5'd9, cmp_r - 2 - (k % 5), 32'd0, rnd32(0), rnd32(0), rnd32(0));
      repeat (8) idle(5'd9);
      idle(5'd11); idle(5'd12);
    end
    // wrap-around of COUNT, with compare = 0 and with compare != 0 (cleared first)
    drive(1'b0, 1'b1, 5'd11, 5'd11, 32'd0, 32'd0, 6'd0, 32'd0, 1'b0);
    drive(1'b0, 1'b1, 5'd9, 5'd9, 32'hFFFFFFFE, 32'd0, 6'd0, 32'd0, 1'b0);
    repeat (5) idle(5'd9);
    drive(1'b0, 1'b1, 5'd11, 5'd11, 32'd2, 32'd0, 6'd0, 32'd0, 1'b0);
    drive(1'b0, 1'b1, 5'd9, 5'd9, 32'hFFFFFFFD, 32'd0, 6'd0, 32'd0, 1'b0);
    repeat (7) idle(5'd9);
    drive(1'b0, 1'b1, 5'd11, 5'd11, 32'd1, 32'd0, 6'd0, 32'd0, 1'b0);
    idle(5'd11);
    drive(1'b0, 1'b1, 5'd9, 5'd9, 32'hFFFFFFFF, 32'd0, 6'd0, 32'd0, 1'b0);
    repeat (4) idle(5'd9);
    // reset right after the timer fired
    drive(1'b1, 1'b0, 5'd0, 5'd11, 32'd0, 32'd0, 6'd0, 32'd0, 1'b0);
    repeat (4) idle(5'd9);
    // ---- constrained random
    for (n = 0; n < 36000; n = n + 1) begin
      r1 = rnd32(0); r2 = rnd32(0); r3 = rnd32(0);
      // write
      ww_en = (r1[2:0] < 3);
      case (r1[6:4])
        0, 1: ww = 5'd9;
        2, 3: ww = 5'd11;
        4:    ww = 5'd12;
        5:    ww = 5'd13;
        6:    ww = 5'd14;
        default: ww = (r1[8]) ? {4'b1111, r1[9]} : r1[13:9];   // 15/16 or random address
      endcase
      dd = pick_data(r2, r3);
      if (ww_en && ww == 5'd11 && r2[8]) dd = (r2[9]) ? (cnt_r + 2 + r2[12:10]) : 32'd0;     // timer about to fire / disabled
      if (ww_en && ww == 5'd9  && r2[8]) dd = (r2[9] && cmp_r !== 32'd0) ? (cmp_r - 1 - r2[12:10]) : ((r2[10]) ? 32'hFFFFFFFF - r2[12:11] : dd);
      // exception
      ee = 32'd0;
      case (r1[20:17])
        0, 1, 2, 3, 4, 5: ee = 32'd0;
        6:  ee = 32'h1;
        7:  ee = 32'h8;
        8:  ee = 32'hA;
        9:  ee = 32'hC;
        10: ee = 32'hD;
        11: ee = 32'hE;
        12: ee = {r3[31:16], 12'd0, r3[3:0]};            // unknown (mostly) value, may contain a known low nibble
        13: ee = 32'h100 | etab[r3[10:8] % 6];            // known code plus an extra bit: unknown
        14: ee = {r3[2:0], 29'd0} | etab[r3[10:8] % 6];  // known code plus a high bit: unknown
        default: ee = r3 & 32'h3F;                        // small codes: some known, some not
      endcase
      dly_v = r2[30];
      // one cycle
      drive((r1[28:24] == 0 && n > 20), ww_en, ww, pick_raddr(r2), dd, ee, r3[21:16], pick_addr(r2, r3), dly_v);
    end
    repeat (3) idle(5'd12);
    @(posedge clk); #20;
    $finish;
  end

  initial begin #200_000_000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
