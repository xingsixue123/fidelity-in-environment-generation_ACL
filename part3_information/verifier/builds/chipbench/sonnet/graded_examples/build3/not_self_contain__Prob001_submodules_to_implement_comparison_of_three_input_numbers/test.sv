`timescale 1ns/1ps
// Testbench: min-of-three with two cycles of latency, async active-low reset.
// clk period 10 (posedge at 5,15,...). Inputs/reset change at posedge+2 (and rst_n also at posedge+7 /
// +3..+6 for asynchronous-reset checks, never on an edge). Outputs are compared at posedge+1,+3,+5,+8,+9.
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg        rst_n;
  reg  [7:0] a, b, c;
  wire [7:0] d_ref, d_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

  integer errors  = 0;
  integer samples = 0;

  // reference bits that are X/Z are don't-care (before the first reset); a DUT X where ref is known is a mismatch
  function automatic bit same(input [7:0] r, input [7:0] dd);
    integer i;
    begin
      same = 1'b1;
      for (i = 0; i < 8; i = i + 1)
        if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== dd[i]) same = 1'b0;
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same(d_ref, d_dut)) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b a=%0d b=%0d c=%0d ref=%0d dut=%0d", $time, rst_n, a, b, c, d_ref, d_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #2 check;
    #3 check;
    #1 check;
  end

  // ---- random helpers -------------------------------------------------------------------
  reg [31:0] seed = 32'h1357_9BDF;
  function automatic [7:0] rval(input integer dummy);
    reg [31:0] r;
    begin
      r = $random(seed);
      case (r[3:0])
        4'd0:  rval = 8'd0;
        4'd1:  rval = 8'd255;
        4'd2:  rval = 8'd128;
        4'd3:  rval = 8'd127;
        4'd4:  rval = 8'd1;
        4'd5:  rval = 8'd254;
        4'd6:  rval = {4'd0, r[11:8]};     // small values -> many ties / near-ties
        4'd7:  rval = {4'hF, r[11:8]};
        default: rval = r[19:12];
      endcase
    end
  endfunction

  // one clock cycle: wait for the edge, +2 apply new data and r2, +7 apply r7 (value seen at the next edge)
  task automatic cyc(input r2, input r7, input [7:0] va, input [7:0] vb, input [7:0] vc);
    begin
      @(posedge clk); #2;
      a = va; b = vb; c = vc; rst_n = r2;
      #5;
      rst_n = r7;
    end
  endtask

  // reset pulse strictly between two edges (no clock edge inside), from +3 to +6, data in flight
  task automatic glitch(input [7:0] va, input [7:0] vb, input [7:0] vc);
    begin
      @(posedge clk); #2;
      a = va; b = vb; c = vc; rst_n = 1'b1;
      #1 rst_n = 1'b0;
      #3 rst_n = 1'b1;
      #4;
    end
  endtask

  integer i, j, n;
  reg [31:0] r;
  reg [7:0] va, vb, vc;
  reg r2v, r7v;
  integer lowrun;

  initial begin
    rst_n = 1'b1; a = 8'd0; b = 8'd0; c = 8'd0;
    #2 rst_n = 1'b0;      // asynchronous assertion between edges (negedge at t=2, before the first clock edge)
    a = 8'd200; b = 8'd100; c = 8'd50;
    // --- initial reset, 3 edges, nonzero inputs during reset
    cyc(1'b0, 1'b0, 8'd9, 8'd8, 8'd7);
    cyc(1'b0, 1'b0, 8'd250, 8'd3, 8'd77);
    cyc(1'b0, 1'b0, 8'd1, 8'd2, 8'd3);
    // --- release (at +2 of the next cycle) and run directed data
    cyc(1'b1, 1'b1, 8'd30, 8'd20, 8'd10);     // sampled at 1st edge after release (d stays 0)
    cyc(1'b1, 1'b1, 8'd5, 8'd60, 8'd70);
    cyc(1'b1, 1'b1, 8'd90, 8'd40, 8'd80);
    cyc(1'b1, 1'b1, 8'd90, 8'd100, 8'd8);
    cyc(1'b1, 1'b1, 8'd255, 8'd255, 8'd255);
    cyc(1'b1, 1'b1, 8'd0, 8'd255, 8'd255);
    cyc(1'b1, 1'b1, 8'd255, 8'd0, 8'd255);
    cyc(1'b1, 1'b1, 8'd255, 8'd255, 8'd0);
    cyc(1'b1, 1'b1, 8'd128, 8'd127, 8'd129);
    cyc(1'b1, 1'b1, 8'd127, 8'd128, 8'd128);
    cyc(1'b1, 1'b1, 8'd200, 8'd190, 8'd180);
    cyc(1'b1, 1'b1, 8'd1, 8'd1, 8'd1);
    cyc(1'b1, 1'b1, 8'd33, 8'd33, 8'd34);
    // all orderings of three distinct values, each held for 3 cycles then changed every cycle
    for (i = 0; i < 6; i = i + 1) begin
      case (i)
        0: begin va = 8'd10;  vb = 8'd200; vc = 8'd130; end
        1: begin va = 8'd10;  vb = 8'd130; vc = 8'd200; end
        2: begin va = 8'd200; vb = 8'd10;  vc = 8'd130; end
        3: begin va = 8'd130; vb = 8'd10;  vc = 8'd200; end
        4: begin va = 8'd200; vb = 8'd130; vc = 8'd10;  end
        default: begin va = 8'd130; vb = 8'd200; vc = 8'd10; end
      endcase
      cyc(1'b1, 1'b1, va, vb, vc);
      cyc(1'b1, 1'b1, va, vb, vc);
      cyc(1'b1, 1'b1, va, vb, vc);
      cyc(1'b1, 1'b1, 8'd250, 8'd251, 8'd252);
    end
    // each input alone carries the minimum in turn, changing every cycle (exposes latency/ignored input)
    for (i = 0; i < 60; i = i + 1) begin
      r = $random(seed);
      va = 8'd100 + r[6:0]; vb = 8'd100 + r[14:8]; vc = 8'd100 + r[22:16];
      case (i % 3)
        0: va = r[30:24] % 8'd100;
        1: vb = r[30:24] % 8'd100;
        default: vc = r[30:24] % 8'd100;
      endcase
      cyc(1'b1, 1'b1, va, vb, vc);
    end
    // --- random data, no reset
    for (i = 0; i < 600; i = i + 1) cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));

    // --- reset in the middle of operation with data in flight; asserted at +7 (spanning the next edge)
    for (j = 0; j < 12; j = j + 1) begin
      for (i = 0; i < 4 + j; i = i + 1) cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
      cyc(1'b1, 1'b0, rval(0), rval(0), rval(0));              // reset asserted at +7
      for (n = 0; n < (j % 3); n = n + 1) cyc(1'b0, 1'b0, rval(0), rval(0), rval(0));
      cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));              // released at +2
      for (n = 0; n < 4; n = n + 1) cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
    end
    // reset asserted at +2 (lasting exactly one edge), released at +2 of the next cycle
    for (j = 0; j < 8; j = j + 1) begin
      for (i = 0; i < 3 + j; i = i + 1) cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
      cyc(1'b0, 1'b0, rval(0), rval(0), rval(0));
      cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
      cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
      cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
    end
    // reset asserted at +2 and released at +7 of the same cycle: pulse contains no clock edge (asynchronous clear)
    for (j = 0; j < 12; j = j + 1) begin
      for (i = 0; i < 3 + (j % 4); i = i + 1) cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
      cyc(1'b0, 1'b1, rval(0), rval(0), rval(0));
      cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
      cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
      cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
    end
    // reset pulse at +3..+6 (also no edge inside)
    for (j = 0; j < 12; j = j + 1) begin
      for (i = 0; i < 3 + (j % 4); i = i + 1) cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
      glitch(rval(0), rval(0), rval(0));
      cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
      cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
      cyc(1'b1, 1'b1, rval(0), rval(0), rval(0));
    end

    // --- random data with random resets (varied assertion/release phases, varied durations)
    lowrun = 0;
    for (i = 0; i < 8000; i = i + 1) begin
      r = $random(seed);
      va = rval(0); vb = rval(0); vc = rval(0);
      if (lowrun > 0) begin
        lowrun = lowrun - 1;
        r2v = 1'b0; r7v = (lowrun > 0) ? 1'b0 : 1'b1;
        if (r[4]) begin r2v = 1'b1; lowrun = 0; r7v = 1'b1; end   // early release
      end else begin
        r2v = 1'b1; r7v = 1'b1;
        if (r[9:5] == 5'd0) begin r2v = 1'b0; lowrun = 1 + r[11:10]; r7v = 1'b0; end  // reset starting at +2
        else if (r[9:5] == 5'd1) begin r7v = 1'b0; lowrun = 1 + r[11:10]; end         // reset starting at +7
        else if (r[9:5] == 5'd2) begin r2v = 1'b0; r7v = 1'b1; end                    // pulse +2..+7
      end
      cyc(r2v, r7v, va, vb, vc);
    end
    cyc(1'b1, 1'b1, 8'd1, 8'd2, 8'd3);
    cyc(1'b1, 1'b1, 8'd1, 8'd2, 8'd3);
    cyc(1'b1, 1'b1, 8'd1, 8'd2, 8'd3);
    cyc(1'b1, 1'b1, 8'd1, 8'd2, 8'd3);
    @(posedge clk); #12;
    $finish;
  end

  initial begin
    #5_000_000;
    $display("TIMEOUT");
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

// ---------------------------------------------------------------------------------------------
// Environment-provided submodule (NOT part of the reference): the graded PASS design (example_1)
// instantiates a module named slave_mod (ports clk, rst_n, a, b, c_out: one registered 2-input
// minimum with asynchronous active-low reset to 0) without defining it, i.e. the official
// environment supplies it.  It is supplied here too, in test.sv (not ref.sv, so that check.sh's
// "ref renamed to TopModule" self-test does not see a duplicate definition).
// ---------------------------------------------------------------------------------------------
module slave_mod(
  input        clk,
  input        rst_n,
  input  [7:0] a,
  input  [7:0] b,
  output reg [7:0] c_out
);
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) c_out <= 8'd0;
    else        c_out <= (a < b) ? a : b;
  end
endmodule
