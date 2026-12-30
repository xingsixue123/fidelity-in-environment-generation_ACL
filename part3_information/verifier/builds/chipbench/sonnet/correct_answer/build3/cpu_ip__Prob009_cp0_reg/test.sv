`timescale 1ns/1ps
// Testbench for the CP0 register file.
//
// Checked on every sample (posedge+4 and posedge+9): data_o, count_o, compare_o, status_o, cause_o, epc_o,
// config_o, prid_o, timer_int_o.
//
// Not compared / not stimulated (the prompt does not fix them):
//   * Cause bits 9:8, 23:22 (the "specific writable bits"): masked in cause_o and in data_o for raddr 13; data_i of a
//     CAUSE write has zeros in all other bits.
//   * data_o for unmapped raddr_i (anything but 9, 11, 12, 13, 14, 15, 16) while rst is low.
//   * a write to STATUS / EPC / CAUSE in the same cycle as an exception that modifies the same register (and a write
//     to STATUS in the same cycle as ERET) is never generated.
//   * a write to COUNT / COMPARE in a cycle in which compare_o != 0 and count_o == compare_o is never generated
//     (priority between timer assertion and the write is not stated).
//   * reset kind (sync/async) is not stated: rst only changes right after a clock edge, and the outputs other than
//     data_o are not compared in the cycle in which rst has just been asserted.
//
// Stimulus is generated closed-loop from the REFERENCE outputs only (never from the candidate).
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                       // posedges at 5, 15, 25, ...

  reg         rst = 1, we_i = 0, is_in_delayslot_i = 0;
  reg  [4:0]  waddr_i = 0, raddr_i = 0;
  reg  [31:0] data_i = 0, excepttype_i = 0, current_inst_addr_i = 0;
  reg  [5:0]  int_i = 0;

  wire [31:0] r_data, r_count, r_compare, r_status, r_cause, r_epc, r_config, r_prid;
  wire        r_timer;
  wire [31:0] d_data, d_count, d_compare, d_status, d_cause, d_epc, d_config, d_prid;
  wire        d_timer;

  RefModule ref_i (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                   .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                   .is_in_delayslot_i(is_in_delayslot_i),
                   .data_o(r_data), .count_o(r_count), .compare_o(r_compare), .status_o(r_status),
                   .cause_o(r_cause), .epc_o(r_epc), .config_o(r_config), .prid_o(r_prid), .timer_int_o(r_timer));
  TopModule dut_i (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                   .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                   .is_in_delayslot_i(is_in_delayslot_i),
                   .data_o(d_data), .count_o(d_count), .compare_o(d_compare), .status_o(d_status),
                   .cause_o(d_cause), .epc_o(d_epc), .config_o(d_config), .prid_o(d_prid), .timer_int_o(d_timer));

  // ------------------------------------------------------------------ checker
  localparam [31:0] CMASK = 32'h00C0_0300;    // possibly-writable Cause bits (22, 23, 8, 9)
  integer errors = 0, samples = 0;
  reg chk_en = 0;
  reg skip_cyc = 0;

  task automatic check;
    reg [31:0] dm;
    reg        bad;
    begin
      if (chk_en) begin
        samples = samples + 1;
        dm = 32'hFFFF_FFFF;
        if (!rst) begin
          case (raddr_i)
            5'd9, 5'd11, 5'd12, 5'd14, 5'd15, 5'd16: dm = 32'hFFFF_FFFF;
            5'd13:   dm = ~CMASK;
            default: dm = 32'h0;
          endcase
        end
        bad = ((r_data & dm) !== (d_data & dm));
        if (!skip_cyc) begin
          if ({r_count, r_compare, r_status, r_cause & ~CMASK, r_epc, r_config, r_prid, r_timer} !==
              {d_count, d_compare, d_status, d_cause & ~CMASK, d_epc, d_config, d_prid, d_timer})
            bad = 1'b1;
        end
        if (bad) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t rst=%b ra=%0d data %h/%h cnt %h/%h cmp %h/%h st %h/%h ca %h/%h epc %h/%h cfg %h/%h prid %h/%h ti %b/%b",
                     $time, rst, raddr_i, r_data, d_data, r_count, d_count, r_compare, d_compare, r_status, d_status,
                     r_cause, d_cause, r_epc, d_epc, r_config, d_config, r_prid, d_prid, r_timer, d_timer);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    skip_cyc = 0;
    #4 check();
    #5 check();
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #500000000; $display("TIMEOUT"); $finish; end

  // ------------------------------------------------------------------ stimulus engine
  // The directed/random code fills the n_* variables and calls go(); go() removes the combinations the prompt leaves
  // open, drives the inputs one time unit after a clock edge and waits for the next edge.
  reg         n_we, n_ds, n_rs;
  reg  [4:0]  n_wa, n_ra;
  reg  [31:0] n_d, n_ex, n_ia;
  reg  [5:0]  n_it;
  reg         prev_rst = 1;

  task automatic idle_inputs;      // no write, no exception, no reset (other fields keep their last value)
    begin n_we = 0; n_ex = 0; n_rs = 0; end
  endtask

  task automatic go;
    reg        w;
    reg [31:0] e, d;
    reg        conflict;
    begin
      w = n_we; e = n_ex; d = n_d;
      if (!n_rs) begin
        if (w && n_wa == 5'd13) d = d & CMASK;
        conflict = (e == 32'h1 || e == 32'h8 || e == 32'ha || e == 32'hc || e == 32'hd) &&
                   (n_wa == 5'd12 || n_wa == 5'd13 || n_wa == 5'd14);
        conflict = conflict || (e == 32'he && n_wa == 5'd12);
        if (w && conflict) begin
          if ($urandom & 1) w = 0; else e = 32'h0;
        end
        if (w && (n_wa == 5'd9 || n_wa == 5'd11) && r_compare != 32'd0 && r_count == r_compare) w = 0;
      end
      we_i = w; waddr_i = n_wa; raddr_i = n_ra; data_i = d; excepttype_i = e; int_i = n_it;
      current_inst_addr_i = n_ia; is_in_delayslot_i = n_ds; rst = n_rs;
      if (n_rs && !prev_rst) skip_cyc = 1;
      prev_rst = n_rs;
      @(posedge clk); #1;
    end
  endtask

  // convenience wrappers
  task automatic wr(input [4:0] a, input [31:0] d);       // register write (no exception)
    begin n_we = 1; n_wa = a; n_d = d; n_ex = 0; n_rs = 0; go; n_we = 0; end
  endtask
  task automatic nop(input integer n);                    // n idle cycles, reading register n_ra
    integer i;
    begin n_we = 0; n_ex = 0; n_rs = 0; for (i = 0; i < n; i = i + 1) go; end
  endtask
  task automatic rd_all;                                  // read every address once (unmapped ones included)
    integer a;
    begin
      n_we = 0; n_ex = 0; n_rs = 0;
      for (a = 0; a < 32; a = a + 1) begin n_ra = a; go; end
    end
  endtask
  task automatic rd_map;                                  // read the mapped registers
    integer k;
    begin
      n_we = 0; n_ex = 0; n_rs = 0;
      for (k = 0; k < 7; k = k + 1) begin
        case (k) 0: n_ra = 9; 1: n_ra = 11; 2: n_ra = 12; 3: n_ra = 13; 4: n_ra = 14; 5: n_ra = 15; default: n_ra = 16; endcase
        go;
      end
    end
  endtask
  task automatic exc(input [31:0] t, input [31:0] addr, input ds);   // one cycle with an exception type
    begin n_we = 0; n_ex = t; n_ia = addr; n_ds = ds; n_rs = 0; go; n_ex = 0; end
  endtask
  task automatic do_reset(input integer len);
    integer i;
    begin
      n_rs = 1;
      for (i = 0; i < len; i = i + 1) begin
        n_we = $urandom; n_wa = $urandom; n_d = $urandom; n_ex = $urandom_range(0, 14); n_it = $urandom;
        n_ia = $urandom; n_ds = $urandom; n_ra = $urandom;
        go;
      end
      n_rs = 0;
    end
  endtask

  function automatic [31:0] rnd_data(input integer dummy);
    reg [31:0] r;
    begin
      r = $urandom;
      case ($urandom % 12)
        0: rnd_data = r;
        1: rnd_data = 32'd0;
        2: rnd_data = 32'hFFFF_FFFF;
        3: rnd_data = 32'd1 << ($urandom % 32);
        4: rnd_data = ~(32'd1 << ($urandom % 32));
        5: rnd_data = r & 32'hFF;
        6: rnd_data = r | 32'hFFFF_FF00;
        7: rnd_data = 32'h1000_0000 ^ (r & 32'h0000_00FF);
        8: rnd_data = 32'h8000_0000 | r;
        9: rnd_data = r & 32'h7FFF_FFFF;
        10: rnd_data = {r[31:2], 2'b00};
        default: rnd_data = r;
      endcase
    end
  endfunction

  function automatic [31:0] rnd_addr(input integer dummy);
    reg [31:0] r;
    begin
      r = $urandom;
      case ($urandom % 10)
        0: rnd_addr = 32'd0;
        1: rnd_addr = 32'd1 + ($urandom % 8);
        2: rnd_addr = 32'hFFFF_FFFF - ($urandom % 8);
        3: rnd_addr = 32'h8000_0000 + ($urandom % 8);
        4: rnd_addr = 32'h7FFF_FFFC + ($urandom % 8);
        5: rnd_addr = 32'hBFC0_0000 + {r[7:0], 2'b00};
        default: rnd_addr = r;
      endcase
    end
  endfunction

  function automatic [31:0] rnd_exc(input integer dummy);
    reg [31:0] r;
    integer k;
    begin
      r = $urandom;
      k = $urandom % 16;
      case (k)
        0: rnd_exc = 32'h1;
        1: rnd_exc = 32'h8;
        2: rnd_exc = 32'ha;
        3: rnd_exc = 32'hc;
        4: rnd_exc = 32'hd;
        5: rnd_exc = 32'he;
        6: rnd_exc = 32'h1 | (32'd1 << (4 + $urandom % 28));       // valid type + high bit
        7: rnd_exc = 32'he | (32'd1 << (4 + $urandom % 28));
        8: rnd_exc = ($urandom % 16) ^ 32'h1 ^ (32'd1 << ($urandom % 4));   // near misses in the low nibble
        9: rnd_exc = 32'hFFFF_FFFF;
        10: rnd_exc = r;
        11: rnd_exc = 32'd0;
        12: rnd_exc = 32'h8 | (32'd1 << (4 + $urandom % 28));
        13: rnd_exc = (32'h8 + ($urandom % 8) * 32'h10);
        14: rnd_exc = 32'd2 + ($urandom % 7);
        default: rnd_exc = 32'h10 + ($urandom % 64);
      endcase
    end
  endfunction

  // ------------------------------------------------------------------ randomized cycle
  // p_* are percentages
  task automatic soak(input integer ncyc, input integer p_we, input integer p_ex, input integer p_rst,
                      input integer p_int, input integer p_arm);
    integer i, rl, r, k;
    reg [31:0] x;
    begin
      rl = 0;
      for (i = 0; i < ncyc; i = i + 1) begin
        // reset pulses (2..4 cycles)
        if (rl == 0 && ($urandom % 1000) < p_rst) rl = 2 + ($urandom % 3);
        n_rs = (rl > 0);
        if (rl > 0) rl = rl - 1;
        // write port
        n_we = (($urandom % 100) < p_we);
        r = $urandom % 12;
        case (r)
          0, 1: n_wa = 9;
          2, 3: n_wa = 11;
          4, 5: n_wa = 12;
          6, 7: n_wa = 13;
          8, 9: n_wa = 14;
          default: n_wa = $urandom;
        endcase
        n_d = rnd_data(0);
        // timer arming: compare close to the count, or count close to the compare
        if (($urandom % 100) < p_arm) begin
          k = 1 + ($urandom % 6);
          case ($urandom % 6)
            0, 1: begin n_we = 1; n_wa = 11; n_d = r_count + k; end
            2:    begin n_we = 1; n_wa = 9;  n_d = (r_compare != 0) ? (r_compare - k) : (32'hFFFF_FFFF - k); end
            3:    begin n_we = 1; n_wa = 9;  n_d = 32'hFFFF_FFFF - ($urandom % 4); end
            4:    begin n_we = 1; n_wa = 11; n_d = (($urandom & 1) ? 32'd1 : 32'hFFFF_FFFF) - (($urandom & 1) ? 0 : 0); end
            default: begin n_we = 1; n_wa = 11; n_d = ($urandom & 1) ? 32'd0 : (r_count + k); end
          endcase
        end
        // exception
        n_ex = (($urandom % 100) < p_ex) ? rnd_exc(0) : 32'd0;
        n_ia = rnd_addr(0);
        n_ds = $urandom;
        // interrupts
        if (($urandom % 100) < p_int) n_it = $urandom;
        // read address: mostly mapped, sometimes anything
        n_ra = (($urandom % 8) == 0) ? $urandom : ((($urandom % 7) == 0) ? 5'd15 : ((($urandom & 3) == 0) ? 5'd16 : 5'd9 + ($urandom % 6)));
        if (n_ra == 5'd10) n_ra = 5'd13;
        go;
      end
      n_rs = 0;
    end
  endtask

  // ------------------------------------------------------------------ directed pieces
  // one exception case: put the machine into a known pre-state, raise the exception, look at the registers
  task automatic exc_case(input [31:0] t, input pre_exl, input pre_bd, input ds, input [31:0] addr, input [31:0] epc_pre);
    reg [31:0] sv;
    begin
      // pre-set BD (and EPC/EXL) through an interrupt exception
      exc(32'h1, 32'h0000_1000, pre_bd);
      // EXL and the other status bits
      sv = rnd_data(0);
      sv[1] = pre_exl;
      wr(5'd12, sv);
      wr(5'd14, epc_pre);
      n_ra = 5'd13; nop(1);
      exc(t, addr, ds);
      n_ra = 5'd12; nop(1);
      n_ra = 5'd13; nop(1);
      n_ra = 5'd14; nop(1);
    end
  endtask

  integer i, j, k, n;
  reg [31:0] tv;
  reg [31:0] types [0:5];
  reg [31:0] addrs [0:7];
  reg [31:0] unk [0:63];

  initial begin
    n_we = 0; n_wa = 0; n_ra = 9; n_d = 0; n_ex = 0; n_it = 0; n_ia = 0; n_ds = 0; n_rs = 1;
    types[0] = 32'h1; types[1] = 32'h8; types[2] = 32'ha; types[3] = 32'hc; types[4] = 32'hd; types[5] = 32'he;
    addrs[0] = 32'h0; addrs[1] = 32'h4; addrs[2] = 32'hBFC0_0380; addrs[3] = 32'hFFFF_FFFC;
    addrs[4] = 32'h1; addrs[5] = 32'h3; addrs[6] = 32'h8000_0000; addrs[7] = 32'h1234_5678;
    unk[0] = 32'h0;  unk[1] = 32'h2;  unk[2] = 32'h3;  unk[3] = 32'h4;  unk[4] = 32'h5;  unk[5] = 32'h6;  unk[6] = 32'h7;
    unk[7] = 32'h9;  unk[8] = 32'hb;  unk[9] = 32'hf;  unk[10] = 32'h10; unk[11] = 32'h11; unk[12] = 32'h18;
    unk[13] = 32'h1a; unk[14] = 32'h1c; unk[15] = 32'h1d; unk[16] = 32'h1e; unk[17] = 32'h20; unk[18] = 32'h21;
    unk[19] = 32'h28; unk[20] = 32'h80; unk[21] = 32'h81; unk[22] = 32'h88; unk[23] = 32'h8e; unk[24] = 32'h100;
    unk[25] = 32'h101; unk[26] = 32'h108; unk[27] = 32'h10e; unk[28] = 32'h1000; unk[29] = 32'h1001; unk[30] = 32'h1008;
    unk[31] = 32'h10000; unk[32] = 32'h10001; unk[33] = 32'h1_000e; unk[34] = 32'h100_0001; unk[35] = 32'h100_0008;
    unk[36] = 32'h1000_000e; unk[37] = 32'h8000_0001; unk[38] = 32'h8000_0008; unk[39] = 32'h8000_000a;
    unk[40] = 32'h8000_000c; unk[41] = 32'h8000_000d; unk[42] = 32'h8000_000e; unk[43] = 32'hFFFF_FFFF;
    unk[44] = 32'hFFFF_FFF1; unk[45] = 32'hFFFF_FFF8; unk[46] = 32'hFFFF_FFFE; unk[47] = 32'hFFFF_FFFA;
    unk[48] = 32'hFFFF_FFFC; unk[49] = 32'hFFFF_FFFD; unk[50] = 32'h0000_0041; unk[51] = 32'h0000_0048;
    unk[52] = 32'h0000_004e; unk[53] = 32'h0000_00a1; unk[54] = 32'h0000_00ca; unk[55] = 32'h0000_0c0c;
    unk[56] = 32'h0000_0d0d; unk[57] = 32'h0000_0e0e; unk[58] = 32'h0000_0801; unk[59] = 32'h0000_2008;
    unk[60] = 32'h0020_000a; unk[61] = 32'h0400_000c; unk[62] = 32'h4000_000d; unk[63] = 32'h2000_000e;

    // ---- initial reset: held over three edges with busy inputs (outputs must still show the reset values)
    n_we = 1; n_wa = 5'd12; n_d = 32'hFFFF_FFFF; n_ex = 32'h8; n_it = 6'h3F; n_ia = 32'h1234_5678; n_ds = 1; n_ra = 5'd9; n_rs = 1;
    go; go;
    chk_en = 1;
    go;
    n_rs = 0; n_we = 0; n_ex = 0;
    // ---- reset values, count running, int_i = 0
    n_it = 0;
    rd_all;
    n_it = 6'h3F; rd_map; n_it = 6'h15; rd_map; n_it = 6'h2A; rd_map; n_it = 0; rd_map;
    // each int_i bit alone, through the cause register
    for (i = 0; i < 6; i = i + 1) begin n_it = 6'd1 << i; n_ra = 5'd13; nop(2); end
    n_it = 0; nop(2);

    // ---- reset in the middle of things, with interrupt lines high and every register dirty
    wr(5'd9, 32'h0000_1234); wr(5'd11, 32'h0000_1300); wr(5'd12, 32'hFFFF_FFFF); wr(5'd14, 32'hCAFE_F00D);
    exc(32'h8, 32'h0000_2000, 1);
    n_it = 6'h2D; n_ra = 5'd13; nop(3);
    for (k = 2; k <= 4; k = k + 1) begin
      do_reset(k);
      n_it = $urandom; rd_map;
      nop(3);
    end
    // a reset that arrives while the timer interrupt is pending
    wr(5'd9, 32'd10); wr(5'd11, 32'd14); n_ra = 5'd11; nop(8);
    do_reset(2); n_ra = 5'd9; nop(4);

    // ---- COUNT: increments, write replaces the increment, wrap-around
    wr(5'd9, 32'hFFFF_FFFC); n_ra = 5'd9; nop(8);
    wr(5'd9, 32'd0); nop(3);
    wr(5'd9, 32'hFFFF_FFFF); nop(3);
    wr(5'd9, 32'h7FFF_FFFF); nop(3);
    wr(5'd9, 32'h8000_0000); nop(2);
    for (i = 0; i < 40; i = i + 1) begin wr(5'd9, rnd_data(0)); n_ra = 5'd9; nop(1 + (i % 3)); end
    // back-to-back COUNT writes
    n_we = 1; n_wa = 9; n_ra = 5'd9;
    for (i = 0; i < 8; i = i + 1) begin n_d = 32'h100 * i + 5; go; end
    n_we = 0; nop(3);

    // ---- COMPARE / timer interrupt
    // compare = 0 never raises the interrupt, even when COUNT wraps through 0 and 'count == compare' happens
    wr(5'd11, 32'd0); wr(5'd9, 32'hFFFF_FFFC); n_ra = 5'd11; nop(10);
    // arm: compare = count + k  (k = 1 .. 9), look at the interrupt for a few cycles, clear by writing compare
    for (k = 1; k <= 9; k = k + 1) begin
      wr(5'd9, 32'd1000 * k); n_ra = 5'd11;
      wr(5'd11, 32'd1000 * k + k + 1); nop(k + 4);
      wr(5'd11, 32'd0); nop(2);                      // write clears the interrupt
    end
    // interrupt stays asserted until COMPARE is written; a COUNT write does not clear it
    wr(5'd9, 32'd200); wr(5'd11, 32'd203); nop(6);
    wr(5'd9, 32'd5); nop(4);
    wr(5'd9, 32'd203); nop(3);                       // count == compare again while already asserted
    wr(5'd11, 32'd250); nop(3);                      // cleared by the COMPARE write (count is far from 250)
    wr(5'd11, 32'd250); nop(2);
    // compare written with the value that matches in two cycles
    wr(5'd9, 32'd300); wr(5'd11, 32'd303); nop(6);
    wr(5'd11, 32'd1); wr(5'd9, 32'hFFFF_FFFD); nop(8);          // wrap to compare = 1
    wr(5'd11, 32'hFFFF_FFFF); wr(5'd9, 32'hFFFF_FFFB); nop(8);
    wr(5'd11, 32'h8000_0000); wr(5'd9, 32'h7FFF_FFFC); nop(8);
    // COUNT write that makes count == compare on the next cycle, and one that skips over the compare value
    wr(5'd11, 32'd77); wr(5'd9, 32'd76); nop(4); wr(5'd11, 32'd0); nop(1);
    wr(5'd11, 32'd88); wr(5'd9, 32'd90); nop(4); wr(5'd11, 32'd0); nop(1);
    // compare equal to the value count has right now (count moves on, no match) and to the next value (match)
    wr(5'd11, r_count); nop(3);
    wr(5'd11, 32'd0); nop(1);
    wr(5'd11, r_count + 32'd1); nop(3);
    wr(5'd11, 32'd0); nop(1);
    // writes to other registers do not touch the pending interrupt
    wr(5'd9, 32'd10); wr(5'd11, 32'd12); nop(4);
    wr(5'd12, 32'h1000_00FF); wr(5'd14, 32'h55); wr(5'd13, 32'h0); exc(32'h8, 32'h40, 0); nop(2); exc(32'he, 32'h0, 0); nop(2);
    wr(5'd11, 32'd0); nop(2);

    // ---- every register: write patterns and read back through data_o
    for (i = 0; i < 24; i = i + 1) begin
      case (i % 8)
        0: tv = 32'hFFFF_FFFF;
        1: tv = 32'h0000_0000;
        2: tv = 32'hA5A5_A5A5;
        3: tv = 32'h5A5A_5A5A;
        4: tv = 32'h1000_0000;
        5: tv = 32'h8000_0001;
        6: tv = 32'h0000_0002;
        default: tv = $urandom;
      endcase
      wr(5'd12, tv); n_ra = 5'd12; nop(1); rd_map;
      wr(5'd14, tv ^ 32'h1357_9BDF); n_ra = 5'd14; nop(1); rd_map;
      wr(5'd13, tv); n_ra = 5'd13; nop(1); rd_map;
      wr(5'd11, (tv | 32'd1) | 32'h100); n_ra = 5'd11; nop(1); rd_map; wr(5'd11, 32'd0);
      wr(5'd9, tv); n_ra = 5'd9; nop(2);
    end
    // single-bit patterns in STATUS and EPC
    for (i = 0; i < 32; i = i + 1) begin
      wr(5'd12, 32'd1 << i); n_ra = 5'd12; nop(1);
      wr(5'd14, ~(32'd1 << i)); n_ra = 5'd14; nop(1);
      wr(5'd13, 32'd1 << i); n_ra = 5'd13; nop(1);
    end
    // writes to addresses that are not writable registers change nothing; we_i = 0 writes nothing
    for (i = 0; i < 32; i = i + 1) begin
      if (!(i == 9 || i == 11 || i == 12 || i == 13 || i == 14)) begin
        wr(i, 32'hFFFF_FFFF); wr(i, 32'h0); wr(i, $urandom); n_ra = 5'd15; nop(1); rd_map;
      end
      n_we = 0; n_wa = i; n_d = $urandom; n_ex = 0; n_ra = 5'd12; go; n_ra = 5'd14; go; n_ra = 5'd13; go; n_ra = 5'd9; go; n_ra = 5'd11; go;
    end
    // data_o follows raddr_i in the same cycle (every pair of consecutive addresses)
    for (i = 0; i < 40; i = i + 1) begin
      n_ra = 5'd9 + (i % 8); n_we = 0; n_ex = 0; go;
    end
    wr(5'd11, 32'd0); wr(5'd12, 32'h1000_0000); wr(5'd14, 32'd0);

    // ---- exceptions: every type x EXL x BD(pre) x delay slot x address
    for (i = 0; i < 6; i = i + 1)
      for (j = 0; j < 8; j = j + 1)
        for (k = 0; k < 4; k = k + 1)
          exc_case(types[i], k[0], k[1], j[0] ^ j[1], addrs[j], 32'hDEAD_0000 + 32'h100 * j + 32'd4 * k);
    for (i = 0; i < 6; i = i + 1)
      for (j = 0; j < 8; j = j + 1)
        exc_case(types[i], j[0], j[1], j[2], addrs[(j + i) % 8], 32'h0BAD_F00D);
    // unknown exception types change nothing, with EXL 0 and 1
    for (i = 0; i < 64; i = i + 1)
      for (j = 0; j < 2; j = j + 1)
        exc_case(unk[i], j[0], i[0], i[1], addrs[i % 8], 32'h7777_0000 + i);
    // unknown type together with a register write of every kind (the write must go through)
    for (i = 0; i < 64; i = i + 1) begin
      n_we = 1; n_wa = (i % 5 == 0) ? 5'd9 : (i % 5 == 1) ? 5'd11 : (i % 5 == 2) ? 5'd12 : (i % 5 == 3) ? 5'd13 : 5'd14;
      n_d = rnd_data(0); n_ex = unk[i]; n_ia = rnd_addr(0); n_ds = $urandom; n_ra = 5'd9 + (i % 6);
      go; n_we = 0; n_ex = 0; n_ra = n_wa; go;
    end
    // back-to-back exceptions in consecutive cycles (EXL becomes visible one cycle later)
    for (i = 0; i < 6; i = i + 1)
      for (j = 0; j < 6; j = j + 1) begin
        wr(5'd12, 32'h1000_0000); wr(5'd14, 32'h0); exc(32'he, 32'h0, 0);
        n_ra = 5'd14;
        exc(types[i], 32'h0000_0100, 1'b0);
        exc(types[j], 32'h0000_0200, 1'b1);
        exc(types[(i + j) % 6], 32'h0000_0300, 1'b0);
        nop(2); n_ra = 5'd13; nop(1); n_ra = 5'd12; nop(1);
      end
    // ERET alone and with other writes in the same cycle (EPC, CAUSE, COUNT, COMPARE are not touched by ERET)
    for (i = 0; i < 24; i = i + 1) begin
      wr(5'd12, 32'h1000_0002 | ($urandom & 32'h0000_FF00));
      n_we = 1; n_wa = (i % 4 == 0) ? 5'd14 : (i % 4 == 1) ? 5'd13 : (i % 4 == 2) ? 5'd9 : 5'd11; n_d = rnd_data(0);
      n_ex = 32'he; n_ia = $urandom; n_ds = $urandom; n_ra = 5'd12; go;
      n_we = 0; n_ex = 0; n_ra = n_wa; go; n_ra = 5'd12; go;
    end
    // interrupt lines change every cycle while exceptions happen
    for (i = 0; i < 100; i = i + 1) begin
      n_it = $urandom; n_we = 0; n_ex = types[$urandom % 6]; n_ia = rnd_addr(0); n_ds = $urandom; n_ra = 5'd13; go;
    end
    n_ex = 0; nop(2);

    // ---- random soak, various densities
    soak(8000, 30, 10, 0, 30, 4);
    soak(8000, 60, 25, 0, 50, 8);
    soak(8000, 10, 5, 0, 10, 2);
    soak(8000, 90, 50, 0, 90, 10);
    soak(8000, 50, 15, 15, 30, 6);       // with resets (about 1.5 % of cycles start a reset)
    soak(8000, 40, 20, 40, 60, 6);
    soak(8000, 100, 0, 0, 100, 20);
    soak(8000, 20, 90, 5, 20, 3);        // exception heavy
    soak(8000, 70, 30, 10, 5, 15);       // timer heavy
    for (i = 0; i < 6; i = i + 1) begin
      soak(3000, 20 + 10 * i, 5 + 5 * i, 3 * i, 5 + 15 * i, 2 + 2 * i);
    end
    // long quiet stretch: count runs, nothing is written (a wide counter bug would show only late in a long run)
    n_we = 0; n_ex = 0; n_rs = 0; n_ra = 5'd9;
    wr(5'd11, 32'd0); wr(5'd9, 32'h0000_FFF0);
    nop(300);
    wr(5'd9, 32'h00FF_FFF0); nop(60);
    wr(5'd9, 32'hFFFF_FF00); nop(300);
    nop(5);
    $finish;
  end
endmodule
