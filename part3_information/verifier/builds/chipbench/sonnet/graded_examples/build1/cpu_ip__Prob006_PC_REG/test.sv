`timescale 1ns/1ps
`default_nettype wire
module tb;
  // clock: period 10 ns, posedges at t = 5, 15, 25, ...
  reg clk = 0;
  always #5 clk = ~clk;

  reg         rst;
  reg  [5:0]  stall;
  reg         flush;
  reg  [31:0] new_pc;
  reg         branch_flag_i;
  reg  [31:0] branch_target_address_i;
  wire [31:0] pc_r, pc_d;
  wire        ce_r, ce_d;

  RefModule u_ref (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
                   .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
                   .pc(pc_r), .ce(ce_r));
  TopModule u_dut (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
                   .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
                   .pc(pc_d), .ce(ce_d));

  wire [32:0] vr = {pc_r, ce_r};
  wire [32:0] vd = {pc_d, ce_d};

  integer errors = 0, samples = 0;
  reg chk_en = 0;                       // raised once the initial reset has taken full effect (ce = 0, pc = 0)
  task automatic compare;
    integer i;
    reg bad;
    if (chk_en) begin
      samples++;
      bad = 0;
      if ($isunknown(vr)) begin
        for (i = 0; i < 33; i++)
          if (vr[i] !== 1'bx && vr[i] !== 1'bz && vr[i] !== vd[i]) bad = 1;
      end else
        bad = (vr !== vd);
      if (bad) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst=%b stall=%b flush=%b new_pc=%h bf=%b bt=%h | pc ref=%h dut=%h  ce ref=%b dut=%b",
                   $time, rst, stall, flush, new_pc, branch_flag_i, branch_target_address_i, pc_r, pc_d, ce_r, ce_d);
      end
    end
  endtask
  // sample 4x per cycle, always away from the clock edges / input changes:
  //   posedge+1 (registers updated, inputs still old), +3 (new inputs settled), negedge+1 (+6), +9 (just before next edge)
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // one clock cycle: inputs change 2 ns after a rising edge (blocking), and are held up to the next edge
  task automatic step(input r, input [5:0] st, input fl, input [31:0] npc, input bf, input [31:0] bt);
    begin
      @(posedge clk); #2;
      rst = r; stall = st; flush = fl; new_pc = npc; branch_flag_i = bf; branch_target_address_i = bt;
    end
  endtask
  task automatic idle(input integer n);       // n quiet cycles: no reset, no stall, no flush, no branch
    integer j;
    for (j = 0; j < n; j++) step(0, 6'b0, 0, 32'h0, 0, 32'h0);
  endtask

  function automatic [31:0] rnd32(input integer dummy);
    reg [31:0] r;
    begin
      r = $urandom;
      case ($urandom % 10)
        0: rnd32 = 32'hFFFF_FFFC - ((r & 32'h3) << 2);        // just below the 32-bit wrap
        1: rnd32 = 32'hFFFF_FFFF - (r & 32'h7);               // unaligned / near wrap
        2: rnd32 = r & 32'h0000_00FF;
        3: rnd32 = {r[31:16], 16'hFFFC};
        4: rnd32 = 32'h7FFF_FFFC + (r & 32'h7);
        5: rnd32 = {r[31:2], 2'b00};
        6: rnd32 = 32'h0;
        default: rnd32 = r;
      endcase
    end
  endfunction

  integer i, k, n, len;
  reg [31:0] a, b;
  initial begin
    rst = 1; stall = 0; flush = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;
    // initial reset: edge 1 -> ce = 0, edge 2 -> pc = 0, edge 3 for margin
    step(1, 0, 0, 0, 0, 0); step(1, 0, 0, 0, 0, 0); step(1, 0, 0, 0, 0, 0);
    chk_en = 1;
    step(1, 0, 0, 0, 0, 0);                      // reset still held
    // ---- 1) reset release, plain counting ----
    idle(12);
    // ---- 2) stall[0] holds the pc; other stall bits are irrelevant ----
    step(0, 6'b000001, 0, 0, 0, 0); step(0, 6'b000001, 0, 0, 0, 0); step(0, 6'b000001, 0, 0, 0, 0);
    idle(2);
    step(0, 6'b111110, 0, 0, 0, 0); step(0, 6'b101010, 0, 0, 0, 0); step(0, 6'b010100, 0, 0, 0, 0);   // stall[0]=0: counts
    step(0, 6'b111111, 0, 0, 0, 0); idle(2);
    // ---- 3) branch ----
    step(0, 0, 0, 0, 1, 32'h0000_0100); idle(4);
    step(0, 0, 0, 0, 1, 32'h0000_0100); step(0, 0, 0, 0, 1, 32'h0000_0200); step(0, 0, 0, 0, 1, 32'h0000_0204); idle(3);   // back-to-back branches
    step(0, 0, 0, 0, 1, 32'hFFFF_FFFC); idle(4);                              // branch target next to the wrap point
    step(0, 0, 0, 0, 1, 32'h0000_0000); idle(3);
    step(0, 0, 0, 0, 1, 32'h0000_0003); idle(3);                              // unaligned target: +4 keeps the offset
    // ---- 4) branch during stall is not taken ----
    step(0, 6'b000001, 0, 0, 1, 32'h0000_0880); step(0, 6'b000001, 0, 0, 1, 32'h0000_0880); step(0, 6'b111111, 0, 0, 1, 32'h0000_0880);
    idle(2);
    step(0, 6'b000001, 0, 0, 1, 32'h0000_0880); step(0, 6'b000000, 0, 0, 1, 32'h0000_0900); idle(2);
    // ---- 5) flush ----
    step(0, 0, 1, 32'h0000_1000, 0, 0); idle(3);
    step(0, 6'b000001, 1, 32'h0000_2000, 0, 0); idle(3);                       // flush wins over stall[0]
    step(0, 6'b000001, 1, 32'h0000_3000, 0, 0); step(0, 6'b000001, 1, 32'h0000_3004, 0, 0); step(0, 6'b000001, 0, 0, 0, 0); idle(2);
    step(0, 6'b111111, 1, 32'h0000_4000, 1, 32'h0000_5000); idle(3);          // flush + stall + branch together -> new_pc
    step(0, 0, 1, 32'h0000_6000, 1, 32'h0000_7000); idle(3);                  // flush + branch (no stall) -> new_pc (flush first)
    step(0, 0, 1, 32'hFFFF_FFF8, 0, 0); idle(5);                              // wrap-around of pc+4
    step(0, 0, 1, 32'hFFFF_FFFC, 0, 0); idle(3);
    step(0, 0, 1, 32'hFFFF_FFFF, 0, 0); idle(3);
    step(0, 0, 1, 32'h7FFF_FFFC, 0, 0); idle(3);
    step(0, 0, 1, 32'h0000_0000, 0, 0); idle(2);
    // ---- 6) one-cycle reset pulses (ce low for exactly one cycle), pc cleared at the NEXT edge ----
    step(0, 0, 1, 32'h0000_0A00, 0, 0); idle(3);
    step(1, 0, 0, 0, 0, 0); idle(5);
    step(0, 0, 1, 32'h0000_0B00, 0, 0); idle(2);
    step(1, 0, 0, 0, 0, 0); step(0, 0, 0, 0, 0, 0); step(1, 0, 0, 0, 0, 0); idle(4);          // reset every other cycle
    step(0, 0, 1, 32'h0000_0C00, 0, 0); idle(2);
    step(1, 0, 0, 0, 0, 0); step(1, 0, 0, 0, 0, 0); step(0, 0, 0, 0, 0, 0); step(1, 0, 0, 0, 0, 0);
    step(0, 0, 0, 0, 0, 0); step(1, 0, 0, 0, 0, 0); step(1, 0, 0, 0, 0, 0); step(1, 0, 0, 0, 0, 0); idle(4);
    // ---- 7) reset together with other controls: pc is still cleared (ce = 0 has priority), flush/branch/stall during ce = 0 ignored ----
    step(0, 0, 1, 32'h0000_0D00, 0, 0); idle(3);
    step(1, 6'b000000, 1, 32'h0000_E000, 0, 0); idle(3);                       // flush in the reset cycle and the cycle after (ce still 0)
    step(0, 0, 1, 32'h0000_0D00, 0, 0); idle(3);
    step(1, 6'b000000, 0, 0, 1, 32'h0000_E100); idle(3);                       // branch with reset
    step(0, 0, 1, 32'h0000_0D00, 0, 0); idle(3);
    step(1, 6'b000001, 0, 0, 0, 0); step(1, 6'b000001, 0, 0, 0, 0); idle(3);   // reset while stalled, stall released in the same step as reset
    step(0, 0, 1, 32'h0000_0D00, 0, 0); idle(3);
    step(1, 6'b111111, 1, 32'h0000_E200, 1, 32'h0000_E300);                    // reset + stall + flush + branch
    step(0, 6'b111111, 1, 32'h0000_E200, 1, 32'h0000_E300);                    // reset released but ce is still 0 for this edge
    step(0, 6'b000001, 1, 32'h0000_E400, 1, 32'h0000_E300);                    // ce = 1 now: flush wins
    idle(3);
    step(0, 0, 1, 32'h0000_0D00, 0, 0); idle(3);
    step(1, 0, 0, 0, 0, 0); step(0, 0, 1, 32'h0000_E500, 0, 0); step(0, 0, 1, 32'h0000_E600, 0, 0); idle(3);   // flush exactly at the first ce=1 edge
    step(1, 0, 0, 0, 0, 0); step(0, 0, 0, 0, 1, 32'h0000_E700); step(0, 0, 0, 0, 1, 32'h0000_E800); idle(3);   // branch at the first ce=0 / ce=1 edges
    step(1, 0, 0, 0, 0, 0); step(0, 6'b000001, 0, 0, 0, 0); step(0, 6'b000001, 0, 0, 0, 0); idle(3);            // stall right after reset
    // reset long
    step(0, 0, 1, 32'h0000_0F00, 0, 0); idle(2);
    for (i = 0; i < 6; i++) step(1, 0, 0, 0, 0, 0);
    idle(4);
    // ---- 8) reset asserted/deasserted around mid-cycle input changes: nothing may change between clock edges ----
    step(0, 0, 1, 32'h0000_1111, 0, 0); idle(2);
    step(1, 0, 0, 0, 0, 0); idle(1); step(1, 0, 0, 0, 0, 0); step(1, 0, 0, 0, 0, 0); idle(5);
    // ---- 9) random constrained phase ----
    n = 0;
    while (n < 30000) begin
      case ($urandom % 24)
        0, 1: begin   // reset burst
          len = (($urandom % 10) < 6) ? 1 : (($urandom % 4) + 2);
          for (k = 0; k < len; k++) begin
            step(1, $urandom, ($urandom % 3) == 0, rnd32(0), ($urandom % 3) == 0, rnd32(0));
            n++;
          end
        end
        2: begin      // quiet stretch so that the pc runs for a while (also across the 32-bit wrap)
          step(0, 0, 1, rnd32(0), 0, 0);
          len = 3 + ($urandom % 10);
          idle(len);
          n += len + 1;
        end
        3: begin      // stall stretch
          len = 1 + ($urandom % 5);
          for (k = 0; k < len; k++) begin
            step(0, {$urandom, 1'b1}, ($urandom % 6) == 0, rnd32(0), ($urandom % 2), rnd32(0));
            n++;
          end
        end
        default: begin
          step(($urandom % 40) == 0,                       // sporadic single reset cycles
               ($urandom % 3 == 0) ? {$urandom, 1'b1} : {$urandom, 1'b0},   // stall[0] 1/3, other bits random
               ($urandom % 6) == 0,                        // flush
               rnd32(0),
               ($urandom % 3) == 0,                        // branch flag
               rnd32(0));
          n++;
        end
      endcase
    end
    idle(3);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // watchdog (the stimulus never waits on the DUT, so this must never fire)
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
