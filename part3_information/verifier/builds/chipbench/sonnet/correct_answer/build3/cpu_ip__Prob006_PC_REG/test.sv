`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg        rst = 1'b1;
  reg [5:0]  stall = 6'd0;
  reg        flush = 1'b0;
  reg [31:0] new_pc = 32'd0;
  reg        branch_flag_i = 1'b0;
  reg [31:0] branch_target_address_i = 32'd0;

  wire [31:0] r_pc, d_pc;
  wire        r_ce, d_ce;

  RefModule rm (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
                .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
                .pc(r_pc), .ce(r_ce));
  TopModule dut (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
                 .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
                 .pc(d_pc), .ce(d_ce));

  // The prompt does not say what pc does at the very edge on which rst is first seen while ce is
  // still 1 (it may keep running normally until ce has fallen, or it may clear at once).  In the
  // cycle after such an edge pc is therefore not compared; on the next edge both readings give 0.
  reg amb = 1'bx;
  always @(posedge clk) amb <= (rst & r_ce);

  // Likewise the prompt does not say whether pc is cleared synchronously or asynchronously by rst
  // (only that ce changes at clock edges).  pc is therefore not compared between the moment rst is
  // newly asserted (posedge+1) and the following clock edge; ce is always compared.
  reg pcm = 1'b0;
  always @(posedge clk) pcm <= 1'b0;

  integer errors = 0, samples = 0;
  reg chk_en = 0;

  task check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if (r_ce !== d_ce || (amb === 1'b0 && !pcm && r_pc !== d_pc)) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t rst=%b stall=%b flush=%b bf=%b | ref pc=%h ce=%b | dut pc=%h ce=%b (amb=%b)",
                     $time, rst, stall, flush, branch_flag_i, r_pc, r_ce, d_pc, d_ce, amb);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check();
    #5 check();
  end

  // one cycle of stimulus: values are applied at posedge+1 and are sampled by the next edge
  task step(input r, input [5:0] st, input fl, input [31:0] npc, input bf, input [31:0] bt);
    begin
      @(posedge clk); #1;
      if (r && !rst) pcm = 1'b1;
      rst = r; stall = st; flush = fl; new_pc = npc; branch_flag_i = bf; branch_target_address_i = bt;
      chk_en = 1;
    end
  endtask

  function [31:0] rpc(input integer dummy);
    reg [31:0] r;
    begin
      r = $urandom;
      case ($urandom % 8)
        0, 1: rpc = r;
        2: rpc = (32'd1 << (($urandom % 31) + 2)) - 32'd4;       // carry-chain edge values
        3: rpc = 32'hFFFFFFFC - 4 * ($urandom % 4);
        4: rpc = r & 32'hFFFFFFFC;
        5: rpc = {26'd0, r[5:0]} & 32'h3C;
        6: rpc = 32'h7FFFFFFC + 4 * ($urandom % 3);
        default: rpc = {r[31:16], 16'hFFFC};
      endcase
    end
  endfunction

  function [5:0] rstall(input bit s0);
    reg [5:0] r;
    begin
      r = $urandom;
      rstall = {r[5:1], s0};
    end
  endfunction

  // random phase: probabilities in percent (rst in per-mille)
  integer rst_left;
  task phase(input integer n, input integer p_rst_pm, input integer p_flush, input integer p_br, input integer p_stall,
             input integer max_rst_len);
    integer c;
    reg r, f, b, s;
    begin
      rst_left = 0;
      for (c = 0; c < n; c = c + 1) begin
        if (rst_left > 0) begin r = 1'b1; rst_left = rst_left - 1; end
        else if (($urandom % 1000) < p_rst_pm) begin r = 1'b1; rst_left = $urandom % max_rst_len; end
        else r = 1'b0;
        f = (($urandom % 100) < p_flush);
        b = (($urandom % 100) < p_br);
        s = (($urandom % 100) < p_stall);
        step(r, rstall(s), f, rpc(0), b, rpc(0));
      end
    end
  endtask

  integer i;
  initial begin
    // power-up reset held for several edges, garbage on the other inputs
    step(1'b1, 6'b111111, 1'b1, 32'h12345678, 1'b1, 32'h9ABCDEF0);
    step(1'b1, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b1, 6'b101010, 1'b1, 32'hFFFFFFF0, 1'b0, 32'h0);
    // released: first cycle ce must rise at the edge, pc is 0 even with flush / branch asserted in that cycle
    step(1'b0, 6'b000000, 1'b1, 32'h00000100, 1'b1, 32'h00000200);
    step(1'b0, 6'b000000, 1'b1, 32'h00000100, 1'b1, 32'h00000200);   // ce already 1: flush wins over branch
    // plain counting
    for (i = 0; i < 12; i = i + 1) step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    // stall[0] holds, other stall bits do not
    step(1'b0, 6'b000001, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000001, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b111110, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b100000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000010, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    // branch during stall is not taken; branch without stall is
    step(1'b0, 6'b000001, 1'b0, 32'h0, 1'b1, 32'h00000444);
    step(1'b0, 6'b111111, 1'b0, 32'h0, 1'b1, 32'h00000888);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b1, 32'h00000444);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h00000444);
    // flush during stall is taken, flush beats branch
    step(1'b0, 6'b000001, 1'b1, 32'h00000100, 1'b0, 32'h0);
    step(1'b0, 6'b000001, 1'b1, 32'h00000200, 1'b1, 32'h00000999);
    step(1'b0, 6'b000001, 1'b0, 32'h00000300, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b1, 32'h00000300, 1'b1, 32'h00000999);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    // wrap-around of the 32 bit pc
    step(1'b0, 6'b000000, 1'b1, 32'hFFFFFFF8, 1'b0, 32'h0);
    for (i = 0; i < 5; i = i + 1) step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b1, 32'h0000FFFC);
    for (i = 0; i < 3; i = i + 1) step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b1, 32'h00FFFFFC);
    for (i = 0; i < 3; i = i + 1) step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b1, 32'h7FFFFFFC);
    for (i = 0; i < 3; i = i + 1) step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    // single-cycle reset in the middle of counting, then two- and three-cycle resets
    step(1'b1, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    for (i = 0; i < 4; i = i + 1) step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b1, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b1, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b1, 32'h00000400, 1'b0, 32'h0);      // flush in the ce=0 cycle: still 0
    for (i = 0; i < 4; i = i + 1) step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b1, 6'b000001, 1'b1, 32'h00000500, 1'b1, 32'h00000600);
    step(1'b1, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b1, 6'b000000, 1'b1, 32'h00000700, 1'b0, 32'h0);
    step(1'b0, 6'b000001, 1'b0, 32'h0, 1'b1, 32'h00000600);      // stall in the ce=0 cycle: still cleared
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b1, 32'h00000600);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    // single-cycle reset right after a flush / branch, reset one cycle apart (two single pulses)
    step(1'b0, 6'b000000, 1'b1, 32'h00000800, 1'b0, 32'h0);
    step(1'b1, 6'b000000, 1'b1, 32'h00000900, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b1, 6'b000000, 1'b0, 32'h0, 1'b1, 32'h00000A00);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b1, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b1, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    step(1'b0, 6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
    // random phases with different densities
    //     n    rst/1000 flush% br% stall% maxrst
    phase(3000,   0,       0,    0,    0,     1);   // pure counting (wraps never, but exercises +4)
    phase(8000,   6,       4,   25,   30,     4);
    phase(8000,  10,      30,   30,   50,     3);
    phase(8000,   3,       2,    2,   10,     6);
    phase(8000,   8,       0,   50,    0,     3);
    phase(8000,  20,      50,   50,   50,     2);
    phase(8000,  15,       1,   10,   90,     5);
    phase(6000, 250,      40,   40,   40,     3);   // reset chatter
    phase(8000,   5,      10,   60,   20,     4);
    phase(4000,   0,       0,    5,   95,     1);   // mostly stalled
    phase(4000,   0,       0,   30,    0,     1);   // branches, no stalls: carry chain targets
    @(posedge clk); #20;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin
    #100000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
