`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg        rst_n;
  reg  [3:0] mul_a, mul_b;
  wire [7:0] mul_out_ref, mul_out_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_dut));

  function automatic bit mism(input [63:0] r, input [63:0] d);
    mism = 0;
    if (r !== d) begin
      if ((^r) !== 1'bx) mism = 1;
      else
        for (int i = 0; i < 64; i++)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
    end
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism(mul_out_ref, mul_out_dut)) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b a=%0d b=%0d mul_out ref=%0d dut=%0d", $time, rst_n, mul_a, mul_b, mul_out_ref, mul_out_dut);
      end
    end
  endtask
  // 4 sample points per cycle: posedge+1, +3, negedge+1 (+6), +9. Inputs change only at +2 / +4 / +7.
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // One clock cycle: sets the inputs seen by the NEXT posedge.
  //   rt: when rst_n changes: 0 -> posedge+2, 1 -> +4, 2 -> +7
  //   late: operands show random garbage from +2 until +7 and take their real value only at +7
  task automatic cyc(input rn, input [3:0] a, input [3:0] b, input integer rt, input late);
    begin
      @(posedge clk); #2;
      if (late) begin mul_a = $urandom; mul_b = $urandom; end
      else begin mul_a = a; mul_b = b; end
      if (rt == 0) rst_n = rn;
      #2;
      if (rt == 1) rst_n = rn;
      #3;
      mul_a = a; mul_b = b;
      if (rt == 2) rst_n = rn;
    end
  endtask

  // operation cycle (reset inactive), early/late operand timing chosen at random
  task automatic op(input [3:0] a, input [3:0] b);
    cyc(1, a, b, $urandom % 3, $urandom);
  endtask

  // reset: len>=1 clock edges with rst_n low. The operands are random during the early reset edges and 0 at the last
  // reset edge (so a pipeline whose first stage has no reset still holds all-zero terms when reset is released).
  task automatic do_reset(input integer len, input integer rt);
    begin
      for (int j = 0; j < len; j++)
        cyc(0, (j == len - 1) ? 4'd0 : $urandom, (j == len - 1) ? 4'd0 : $urandom, (j == 0) ? rt : 0, $urandom);
    end
  endtask

  integer idx, a, b, k;
  initial begin
    rst_n = 1; mul_a = 0; mul_b = 0;
    do_reset(3, 0);
    chk_en = 1;
    // pipeline fill after reset: first results are 0, then the products of the first inputs
    op(4'd3, 4'd5); op(4'd15, 4'd15); op(4'd7, 4'd9); op(4'd0, 4'd0); op(4'd0, 4'd0); op(4'd0, 4'd0); op(4'd0, 4'd0);
    // isolated single operations followed by idle cycles
    for (idx = 0; idx < 40; idx++) begin
      op($urandom, $urandom);
      op(0, 0); op(0, 0); op(0, 0);
    end
    // all 256 operand pairs back-to-back (new inputs every cycle), natural order
    for (idx = 0; idx < 256; idx++) op(idx[3:0], idx[7:4]);
    // and in a scrambled order (different neighbour pairs)
    for (idx = 0; idx < 256; idx++) begin a = (idx * 167 + 13) % 256; op(a[3:0], a[7:4]); end
    for (idx = 0; idx < 256; idx++) begin a = (idx * 91 + 200) % 256; op(a[7:4], a[3:0]); end
    // every pair held for 3 cycles for a subset (shows the steady state and the pipeline refill)
    for (idx = 0; idx < 256; idx += 5) begin op(idx[3:0], idx[7:4]); op(idx[3:0], idx[7:4]); op(idx[3:0], idx[7:4]); end
    // one operand constant
    for (a = 0; a < 16; a++) begin
      for (b = 0; b < 16; b++) op(a[3:0], 4'd15);
      for (b = 0; b < 16; b++) op(4'd15, a[3:0]);
      for (b = 0; b < 16; b++) op(a[3:0], 4'd1);
    end
    // bubbles: alternate valid / zero
    for (idx = 0; idx < 100; idx++) begin op($urandom, $urandom); op(0, 0); end
    // reset events in the middle of a stream (different lengths / assertion times), results in flight must be dropped
    for (idx = 0; idx < 60; idx++) begin
      for (k = 0; k < 3 + (idx % 4); k++) op(4'd1 + $urandom % 15, 4'd1 + $urandom % 15);
      do_reset(1 + (idx % 3), idx % 3);
      for (k = 0; k < 5; k++) op(4'd1 + $urandom % 15, 4'd1 + $urandom % 15);
    end
    // reset applied while the first stage is non-zero and after every pipeline offset
    for (idx = 0; idx < 8; idx++) begin
      op(4'd15, 4'd15); op(4'd13, 4'd11);
      for (k = 0; k < idx % 2; k++) op(4'd9, 4'd9);
      do_reset(1, idx % 3);
      op(4'd5, 4'd6); op(4'd5, 4'd6); op(4'd5, 4'd6); op(0, 0); op(0, 0);
    end
    // random streams with occasional resets
    for (idx = 0; idx < 4000; idx++) begin
      if (($urandom % 100) < 2) do_reset(1 + $urandom % 3, $urandom % 3);
      if (($urandom % 8) == 0) op(4'd15, 4'd15);
      else if (($urandom % 8) == 0) op(4'd0, $urandom);
      else op($urandom, $urandom);
    end
    for (idx = 0; idx < 3000; idx++) op($urandom, $urandom);
    op(0, 0); op(0, 0); op(0, 0);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
