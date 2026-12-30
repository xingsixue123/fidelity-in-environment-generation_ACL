`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg         rst, we_i, is_in_delayslot_i;
  reg  [4:0]  waddr_i, raddr_i;
  reg  [31:0] data_i, excepttype_i, current_inst_addr_i;
  reg  [5:0]  int_i;

  wire [31:0] data_r, count_r, compare_r, status_r, cause_r, epc_r, config_r, prid_r;
  wire        timer_r;
  wire [31:0] data_d, count_d, compare_d, status_d, cause_d, epc_d, config_d, prid_d;
  wire        timer_d;

  RefModule ref_i (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                   .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                   .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_r), .count_o(count_r),
                   .compare_o(compare_r), .status_o(status_r), .cause_o(cause_r), .epc_o(epc_r),
                   .config_o(config_r), .prid_o(prid_r), .timer_int_o(timer_r));
  TopModule dut_i (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                   .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                   .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_d), .count_o(count_d),
                   .compare_o(compare_d), .status_o(status_d), .cause_o(cause_d), .epc_o(epc_d),
                   .config_o(config_d), .prid_o(prid_d), .timer_int_o(timer_d));

  // reference X (and only reference X) is "don't care" per bit (wildcard match, fast)
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({data_r, count_r, compare_r, status_r, cause_r, epc_r, config_r, prid_r},
               {data_d, count_d, compare_d, status_d, cause_d, epc_d, config_d, prid_d}) ||
          !eqx({255'b0, timer_r}, {255'b0, timer_d}))
        errors = errors + 1;
      #5;
    end
  end

  // ---------------------------------------------------------------- stimulus helpers
  // int_i stays 0, CAUSE is never written, a register write is never combined with an exception /
  // ERET, and a COUNT / COMPARE write never lands on an edge where count_o == compare_o != 0
  // (and never writes a value equal to the current count_o / compare_o).
  localparam [4:0] R_COUNT = 5'd9, R_COMPARE = 5'd11, R_STATUS = 5'd12, R_CAUSE = 5'd13, R_EPC = 5'd14,
                   R_PRID = 5'd15, R_CONFIG = 5'd16;

  // one clock cycle: drive inputs now (2 ns after a posedge), they are sampled by the next posedge
  task automatic raw(input we, input [4:0] wa, input [31:0] wd, input [31:0] ex, input ds,
                     input [31:0] cia, input [4:0] ra);
    begin
      we_i = we; waddr_i = wa; data_i = wd; excepttype_i = ex; is_in_delayslot_i = ds;
      current_inst_addr_i = cia; raddr_i = ra; int_i = 6'd0;
      @(posedge clk); #2;
    end
  endtask

  task automatic cyc(input we, input [4:0] wa, input [31:0] wd, input [31:0] ex, input ds,
                     input [31:0] cia, input [4:0] ra);
    reg        we_e;
    reg [4:0]  wa_e;
    reg [31:0] wd_e, ex_e;
    begin
      we_e = we; wa_e = wa; wd_e = wd; ex_e = ex;
      if (we_e && !(wa_e == R_COUNT || wa_e == R_COMPARE || wa_e == R_STATUS || wa_e == R_EPC)) we_e = 1'b0;
      if (we_e) ex_e = 32'd0;                    // never a write together with an exception / ERET
      if (!we_e) begin wa_e = $urandom; wd_e = $urandom; end   // no write: address / data are noise
      if (we_e && (wa_e == R_COUNT || wa_e == R_COMPARE) && compare_r != 32'd0 && count_r === compare_r) begin
        // count_o == compare_o at the coming edge: insert an idle cycle first
        raw(1'b0, $urandom, $urandom, 32'd0, 1'b0, 32'd0, ra);
      end
      if (we_e && wa_e == R_COMPARE && wd_e == count_r) wd_e = wd_e + 32'd3;
      if (we_e && wa_e == R_COUNT && compare_r != 32'd0 && wd_e == compare_r) wd_e = wd_e - 32'd2;
      raw(we_e, wa_e, wd_e, ex_e, ds, cia, ra);
    end
  endtask

  function automatic [4:0] rnd_ra(input integer dummy);
    reg [3:0] r;
    begin
      r = $urandom % 7;
      case (r)
        0: rnd_ra = R_COUNT;   1: rnd_ra = R_COMPARE; 2: rnd_ra = R_STATUS; 3: rnd_ra = R_CAUSE;
        4: rnd_ra = R_EPC;     5: rnd_ra = R_PRID;    default: rnd_ra = R_CONFIG;
      endcase
    end
  endfunction

  task automatic idle(input integer n, input [4:0] ra);
    integer i;
    begin for (i = 0; i < n; i = i + 1) cyc(1'b0, 5'd0, 32'd0, 32'd0, 1'b0, $urandom, ra); end
  endtask
  task automatic idle_r(input integer n);       // idle with random read addresses
    integer i;
    begin for (i = 0; i < n; i = i + 1) cyc(1'b0, 5'd0, 32'd0, 32'd0, 1'b0, $urandom, rnd_ra(0)); end
  endtask
  task automatic wr(input [4:0] wa, input [31:0] wd);   // write, read the same register in the write
    begin                                              // cycle (old value) and in the one after
      cyc(1'b1, wa, wd, 32'd0, 1'b0, $urandom, wa);
      cyc(1'b0, 5'd0, 32'd0, 32'd0, 1'b0, $urandom, wa);
    end
  endtask
  task automatic exc(input [31:0] ex, input ds, input [31:0] cia);   // exception cycle + readbacks
    begin
      cyc(1'b0, 5'd0, 32'd0, ex, ds, cia, R_STATUS);
      cyc(1'b0, 5'd0, 32'd0, 32'd0, 1'b0, $urandom, R_CAUSE);
      cyc(1'b0, 5'd0, 32'd0, 32'd0, 1'b0, $urandom, R_EPC);
    end
  endtask
  task automatic cmp_rel(input integer k);       // COMPARE := count_o (at the write edge) + k
    begin cyc(1'b1, R_COMPARE, count_r + k, 32'd0, 1'b0, $urandom, R_COMPARE); end
  endtask

  function automatic [31:0] rnd_ex(input integer dummy);
    integer r;
    begin
      r = $urandom % 14;
      case (r)
        0, 1, 2: rnd_ex = 32'h0;
        3, 4:    rnd_ex = 32'h1;
        5:       rnd_ex = 32'h8;
        6:       rnd_ex = 32'ha;
        7, 8:    rnd_ex = 32'hc;
        9:       rnd_ex = 32'hd;
        default: rnd_ex = 32'he;
      endcase
    end
  endfunction

  function automatic [31:0] rnd_addr(input integer dummy);
    integer r;
    begin
      r = $urandom % 8;
      case (r)
        0: rnd_addr = 32'd0;
        1: rnd_addr = 32'd2 + ($urandom % 6);
        2: rnd_addr = 32'hFFFF_FFFC;
        3: rnd_addr = $urandom % 256;
        default: rnd_addr = $urandom;
      endcase
    end
  endfunction

  integer n, i, j, k, ei, dsi, exli, wt;
  reg [31:0] exlist [0:4];
  reg [31:0] v;

  initial begin
    // time 0: all inputs initialised, reset asserted (reset is only applied at start-up)
    rst <= 1'b1; we_i <= 1'b0; waddr_i <= 5'd0; raddr_i <= 5'd15; data_i <= 32'd0; excepttype_i <= 32'd0;
    int_i <= 6'd0; current_inst_addr_i <= 32'd0; is_in_delayslot_i <= 1'b0;
    exlist[0] = 32'h1; exlist[1] = 32'h8; exlist[2] = 32'ha; exlist[3] = 32'hc; exlist[4] = 32'hd;

    // ---- reset: data_o is 0 while rst is high whatever the read address (15 = PrId at first)
    @(posedge clk); #2;
    raddr_i = R_CONFIG;
    @(posedge clk); #2;
    raddr_i = R_STATUS;
    @(posedge clk); #2;
    rst = 1'b0;
    // right after reset: the unimplemented address 0, then every implemented register
    raw(1'b0, 5'd3, 32'd0, 32'd0, 1'b0, 32'd0, 5'd0);
    raw(1'b0, 5'd3, 32'd0, 32'd0, 1'b0, 32'd0, 5'd0);
    raw(1'b0, 5'd3, 32'd0, 32'd0, 1'b0, 32'd0, 5'd0);
    idle(2, R_COUNT);
    idle(2, R_COMPARE);
    idle(2, R_STATUS);
    idle(2, R_CAUSE);
    idle(2, R_EPC);
    idle(2, R_PRID);
    idle(2, R_CONFIG);

    // ---- register writes with read-back
    wr(R_STATUS, 32'h1000_0001);
    wr(R_STATUS, 32'hFFFF_FFFF);
    wr(R_STATUS, 32'h0000_0000);
    wr(R_STATUS, 32'h1000_0000);
    wr(R_EPC, 32'hDEAD_BEEC);
    wr(R_EPC, 32'h0000_0000);
    wr(R_EPC, 32'h8000_0004);
    wr(R_COUNT, 32'h0000_0100);
    wr(R_COUNT, 32'h8000_0000);
    wr(R_COUNT, 32'h0000_0000);
    wr(R_COMPARE, 32'h0000_0000);
    wr(R_COMPARE, 32'h1234_5678);
    wr(R_COMPARE, 32'hFFFF_FFFF);
    idle_r(6);

    // ---- timer interrupt: compare relative to the running count
    wr(R_COMPARE, 32'd0);
    for (k = 1; k <= 12; k = k + 1) begin
      cmp_rel(k);                                    // fires k cycles after the write edge
      idle(k + 4, (k % 2) ? R_COUNT : R_COMPARE);
      idle(3, R_STATUS);                             // sticky while the count runs on
      cmp_rel(2000);                                 // write clears the interrupt
      idle(3, R_COMPARE);
    end
    // COMPARE written while the interrupt is pending, new compare hit soon afterwards
    cmp_rel(2);  idle(6, R_COUNT);
    cmp_rel(3);  idle(8, R_COMPARE);                 // clears, then fires again 3 later
    cmp_rel(0 + 40); idle(4, R_COUNT);
    // compare == 0 never fires, even when count_o is 0 / passes 0
    wr(R_COMPARE, 32'd0);
    wr(R_COUNT, 32'd0);
    idle(4, R_COUNT);
    wr(R_COUNT, 32'hFFFF_FFFC);
    idle(8, R_COUNT);                                // wraps through 0
    // COUNT written close to compare
    wr(R_COMPARE, 32'd500);
    wr(R_COUNT, 32'd490);
    idle(4, R_COUNT);                                // count_o 490.. reaches 500 -> fires
    idle(12, R_COMPARE);
    wr(R_COUNT, 32'd100);                            // sticky: count restarts, interrupt stays
    idle(4, R_COUNT);
    wr(R_COMPARE, 32'd600);                          // clear
    wr(R_COUNT, 32'd597);                            // fires at 600, then count keeps going
    idle(10, R_COUNT);
    wr(R_COUNT, 32'd601);                            // already past compare: nothing new
    wr(R_COMPARE, 32'd0);
    // wrap-around of count_o hitting a small compare
    wr(R_COMPARE, 32'd3);
    wr(R_COUNT, 32'hFFFF_FFF8);
    idle(16, R_COUNT);
    wr(R_COMPARE, 32'd0);
    // compare = 1 and count written to 0
    wr(R_COMPARE, 32'd1);
    wr(R_COUNT, 32'd0);
    idle(5, R_COUNT);
    wr(R_COMPARE, 32'd0);

    // ---- exceptions: every type, with / without delay slot, with EXL clear / set
    for (exli = 0; exli < 2; exli = exli + 1)
      for (ei = 0; ei < 5; ei = ei + 1)
        for (dsi = 0; dsi < 2; dsi = dsi + 1) begin
          wr(R_EPC, 32'h5555_0000 + (ei * 16 + dsi));
          wr(R_STATUS, {$urandom} & 32'hFFFF_FFFD | (exli ? 32'h2 : 32'h0));
          exc(exlist[ei], dsi, 32'h8000_1000 + 8 * ei + 4 * dsi);
          idle(1, R_STATUS);
        end
    // excepttype 0 and ERET
    exc(32'h0, 1'b1, 32'h1234_5678);
    exc(32'h0, 1'b0, 32'h8765_4320);
    wr(R_STATUS, 32'h1000_0003);
    exc(32'he, 1'b0, 32'h1111_1111);                  // ERET clears EXL only
    exc(32'he, 1'b1, 32'h2222_2222);                  // ERET with EXL already clear
    exc(32'h8, 1'b0, 32'h0000_0100);                  // EXL 0 -> epc / BD / ExcCode / EXL
    exc(32'h8, 1'b1, 32'h0000_0200);                  // EXL 1 -> only ExcCode
    exc(32'hc, 1'b1, 32'h0000_0300);
    exc(32'h1, 1'b1, 32'h0000_0400);                  // interrupt: epc / BD updated even with EXL 1
    exc(32'h1, 1'b0, 32'h0000_0504);
    exc(32'he, 1'b0, 32'h0);
    exc(32'hd, 1'b0, 32'h0000_0600);
    exc(32'ha, 1'b1, 32'h0000_0700);
    exc(32'he, 1'b0, 32'h0);
    exc(32'ha, 1'b1, 32'h0000_0002);                  // epc = cia - 4 wraps below zero
    exc(32'he, 1'b0, 32'h0);
    exc(32'h1, 1'b1, 32'h0000_0000);
    // back-to-back exceptions without idle cycles
    for (k = 0; k < 40; k = k + 1)
      cyc(1'b0, 5'd0, 32'd0, rnd_ex(0), $urandom, rnd_addr(0), rnd_ra(0));
    idle_r(4);

    // ---- random section
    for (n = 0; n < 9000; n = n + 1) begin
      wt = $urandom % 100;
      if (wt < 38) begin                              // plain cycle
        cyc(1'b0, 5'd0, 32'd0, 32'd0, 1'b0, $urandom, rnd_ra(0));
      end else if (wt < 58) begin                     // exception / ERET
        cyc(1'b0, 5'd0, 32'd0, rnd_ex(0), $urandom, rnd_addr(0), rnd_ra(0));
      end else if (wt < 72) begin                     // STATUS write (EXL random)
        v = $urandom;
        if (($urandom % 4) == 0) v[1] = 1'b0;
        cyc(1'b1, R_STATUS, v, 32'd0, $urandom, $urandom, rnd_ra(0));
      end else if (wt < 80) begin                     // EPC write
        cyc(1'b1, R_EPC, ($urandom % 3 == 0) ? 32'd0 : $urandom, 32'd0, $urandom, $urandom, rnd_ra(0));
      end else if (wt < 91) begin                     // COMPARE write
        case ($urandom % 6)
          0, 1, 2: cmp_rel(1 + ($urandom % 24));
          3:       cyc(1'b1, R_COMPARE, 32'd0, 32'd0, 1'b0, $urandom, rnd_ra(0));
          4:       cyc(1'b1, R_COMPARE, $urandom, 32'd0, 1'b0, $urandom, rnd_ra(0));
          default: cyc(1'b1, R_COMPARE, count_r + 32'd2000 + ($urandom % 100), 32'd0, 1'b0, $urandom, rnd_ra(0));
        endcase
      end else begin                                  // COUNT write
        case ($urandom % 5)
          0, 1:    cyc(1'b1, R_COUNT, compare_r - 32'd1 - ($urandom % 24), 32'd0, 1'b0, $urandom, rnd_ra(0));
          2:       cyc(1'b1, R_COUNT, 32'hFFFF_FFFF - ($urandom % 8), 32'd0, 1'b0, $urandom, rnd_ra(0));
          3:       cyc(1'b1, R_COUNT, $urandom % 4, 32'd0, 1'b0, $urandom, rnd_ra(0));
          default: cyc(1'b1, R_COUNT, $urandom, 32'd0, 1'b0, $urandom, rnd_ra(0));
        endcase
      end
    end
    idle_r(4);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
