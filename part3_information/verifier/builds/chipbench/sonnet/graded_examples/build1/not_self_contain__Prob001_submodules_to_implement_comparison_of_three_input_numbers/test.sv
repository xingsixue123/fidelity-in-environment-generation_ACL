`timescale 1ns/1ps
`default_nettype wire

// Submodule that the official reference solution of this task instantiates and that some candidates (graded PASS example_1) rely on
// without defining it themselves: a registered 2-input minimum (async active-low reset to 0).  It is NOT part of the checked behaviour.
module slave_mod (
    input            clk,
    input            rst_n,
    input      [7:0] a,
    input      [7:0] b,
    output reg [7:0] c_out
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) c_out <= 8'd0;
        else        c_out <= (a < b) ? a : b;
    end
endmodule

module tb;
  // ---- clock: period 10 ns, posedge at t=5,15,25,... ----
  reg clk = 0;
  always #5 clk = ~clk;

  reg        rst_n;
  reg  [7:0] a, b, c;
  wire [7:0] d_ref, d_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

  function automatic bit mism(input [7:0] r, input [7:0] d);
    mism = 0;
    for (int i = 0; i < 8; i++)
      if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism(d_ref, d_dut)) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b a=%0d b=%0d c=%0d  d ref=%0d dut=%b", $time, rst_n, a, b, c, d_ref, d_dut);
      end
    end
  endtask
  // sample 4x per cycle, always away from the clock edges / input changes: posedge+1, +3, negedge+1 (+6), +9
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // ---------------- stimulus helpers (all input changes happen 2 ns after a rising edge, or at fixed offsets from it) ----------------
  task automatic nextcyc;                        // position at posedge+2
    begin @(posedge clk); #2; end
  endtask
  task automatic setd(input [7:0] a_, input [7:0] b_, input [7:0] c_);
    begin a = a_; b = b_; c = c_; end
  endtask
  task automatic step(input r_n, input [7:0] a_, input [7:0] b_, input [7:0] c_);   // one cycle, everything changes at posedge+2
    begin nextcyc; rst_n = r_n; setd(a_, b_, c_); end
  endtask

  // random operand triples whose smallest element moves around, with many ties / extremes
  task automatic gen3(output [7:0] x, output [7:0] y, output [7:0] z);
    reg [7:0] p, q, r, t;
    integer mode, pos;
    begin
      mode = $urandom % 8;
      p = $urandom; q = $urandom; r = $urandom;
      case (mode)
        0: begin x = p; y = q; z = r; end                                    // uniform
        1: begin x = p; y = p; z = r; end                                    // tie a==b
        2: begin x = p; y = q; z = q; end                                    // tie b==c
        3: begin x = p; y = q; z = p; end                                    // tie a==c
        4: begin x = p; y = p; z = p; end                                    // all equal
        5: begin                                                             // extremes
             case ($urandom % 7) 0: x = 0; 1: x = 1; 2: x = 127; 3: x = 128; 4: x = 129; 5: x = 254; default: x = 255; endcase
             case ($urandom % 7) 0: y = 0; 1: y = 1; 2: y = 127; 3: y = 128; 4: y = 129; 5: y = 254; default: y = 255; endcase
             case ($urandom % 7) 0: z = 0; 1: z = 1; 2: z = 127; 3: z = 128; 4: z = 129; 5: z = 254; default: z = 255; endcase
           end
        6: begin                                                             // distinct, sorted, then permuted (uniform argmin position)
             t = p;
             if (q < t) begin p = q; q = t; end
             if (r < q) begin t = q; q = r; r = t; end
             if (q < p) begin t = p; p = q; q = t; end
             pos = $urandom % 6;
             case (pos) 0: begin x=p; y=q; z=r; end 1: begin x=p; y=r; z=q; end 2: begin x=q; y=p; z=r; end
                        3: begin x=q; y=r; z=p; end 4: begin x=r; y=p; z=q; end default: begin x=r; y=q; z=p; end endcase
           end
        default: begin x = $urandom % 4; y = $urandom % 4; z = $urandom % 4; end   // tiny values
      endcase
    end
  endtask

  reg [7:0] ga, gb, gc;

  initial begin
    // ---------- initial asynchronous reset (rst_n high at t=0, falls at t=7: a real negedge) ----------
    rst_n = 1; a = 8'd200; b = 8'd100; c = 8'd50;
    #7 rst_n = 0;
    #1 chk_en = 1;                                  // d must already be 0 (async reset), and stay 0 while rst_n is low
    // reset held over several edges with changing (non-zero) inputs
    repeat (4) begin gen3(ga, gb, gc); nextcyc; setd(ga | 8'd1, gb | 8'd2, gc | 8'd4); end
    // release in the middle of a cycle; input pattern chosen so every stage is distinguishable
    nextcyc; rst_n = 1; setd(8'd9, 8'd8, 8'd7);         // sampled at the 1st edge after release
    step(1, 8'd30, 8'd20, 8'd10);                      // sampled at the 2nd edge: d must become min(9,8,7)=7 right after it
    step(1, 8'd5, 8'd6, 8'd7);                         // d -> 10 after the 3rd edge
    step(1, 8'd200, 8'd100, 8'd150);                   // d -> 5
    step(1, 8'd250, 8'd255, 8'd240);                   // d -> 100
    step(1, 8'd250, 8'd255, 8'd240);
    step(1, 8'd1, 8'd2, 8'd3);
    step(1, 8'd1, 8'd2, 8'd3);
    step(1, 8'd0, 8'd0, 8'd0);
    step(1, 8'd255, 8'd255, 8'd255);
    step(1, 8'd255, 8'd255, 8'd255);
    step(1, 8'd128, 8'd127, 8'd129);                   // signed/unsigned trap
    step(1, 8'd127, 8'd128, 8'd129);
    step(1, 8'd129, 8'd128, 8'd127);
    step(1, 8'd128, 8'd255, 8'd129);
    step(1, 8'd255, 8'd128, 8'd129);
    step(1, 8'd129, 8'd255, 8'd128);
    // single-input-is-minimum sweeps
    for (int k = 0; k < 40; k++) begin
      nextcyc; rst_n = 1;
      case (k % 3) 0: setd(8'd10 + k, 8'd100 + k, 8'd200 - k); 1: setd(8'd100 + k, 8'd10 + k, 8'd200 - k); default: setd(8'd100 + k, 8'd200 - k, 8'd10 + k); endcase
    end
    // hold inputs steady for a while, then change (latency visible on the first change only)
    for (int k = 0; k < 6; k++) step(1, 8'd77, 8'd33, 8'd99);
    for (int k = 0; k < 6; k++) step(1, 8'd77, 8'd133, 8'd9);
    for (int k = 0; k < 6; k++) step(1, 8'd7, 8'd133, 8'd9);

    // ---------- resets in the middle of operation: asserted at several offsets, held 1..5 edges, released at several offsets ----------
    for (int k = 0; k < 120; k++) begin
      int run, hold, aoff, roff, mix;
      run  = 3 + $urandom % 12;
      hold = 1 + $urandom % 5;
      aoff = (k % 3 == 0) ? 2 : (k % 3 == 1) ? 6 : 8;    // assert at posedge+2 / +6 (negedge+1) / +8 (just before the next edge)
      roff = (k % 2 == 0) ? 2 : 6;                       // release at posedge+2 / +6
      mix  = k % 4;
      for (int i = 0; i < run; i++) begin gen3(ga, gb, gc); step(1, ga, gb, gc); end
      // assertion
      @(posedge clk); #2; gen3(ga, gb, gc); setd(ga, gb, gc);
      #(aoff - 2) rst_n = 0;
      // held for 'hold' edges with changing inputs (non zero values)
      for (int i = 0; i < hold; i++) begin @(posedge clk); #2; gen3(ga, gb, gc); setd(ga | 8'd1, gb | 8'd1, gc | 8'd1); end
      // release at offset roff after the last held edge (data changes at +2, release at +roff)
      #(roff - 2) rst_n = 1;
      // after release: 1 cycle only, then re-assert (checks pipeline really cleared), or run normally
      if (mix == 0) begin
        @(posedge clk); #2; gen3(ga, gb, gc); setd(ga, gb, gc); rst_n = 0;
        @(posedge clk); #2; rst_n = 1; gen3(ga, gb, gc); setd(ga, gb, gc);
      end
      if (mix == 1) begin
        @(posedge clk); #2; gen3(ga, gb, gc); setd(ga, gb, gc);
        @(posedge clk); #2; gen3(ga, gb, gc); setd(ga, gb, gc); rst_n = 0;
        @(posedge clk); #2; rst_n = 1; gen3(ga, gb, gc); setd(ga, gb, gc);
      end
    end

    // ---------- asynchronous reset pulses that never contain a rising clock edge (only visible to a truly asynchronous reset) ----------
    for (int k = 0; k < 120; k++) begin
      int run, off, len;
      run = 3 + $urandom % 6;
      for (int i = 0; i < run; i++) begin gen3(ga, gb, gc); step(1, ga, gb, gc); end
      @(posedge clk); #2; gen3(ga, gb, gc); setd(ga, gb, gc);
      case (k % 4) 0: begin off = 0; len = 2; end 1: begin off = 0; len = 6; end 2: begin off = 4; len = 2; end default: begin off = 3; len = 3; end endcase
      #off rst_n = 0; #len rst_n = 1;                      // low from +2+off to +2+off+len (all strictly inside one clock period)
    end

    // ---------- long random phase ----------
    for (int k = 0; k < 20000; k++) begin
      gen3(ga, gb, gc);
      step(($urandom % 300) != 0, ga, gb, gc);
      if (($urandom % 8) == 0) begin   // hold the same operands for a few cycles
        repeat ($urandom % 4) step(1, ga, gb, gc);
      end
      if (($urandom % 400) == 0) begin  // occasional short reset pulse / burst of several reset cycles
        repeat (1 + $urandom % 3) begin gen3(ga, gb, gc); step(0, ga, gb, gc); end
      end
    end
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // watchdog (the stimulus never waits on the DUT, so this must never fire)
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
