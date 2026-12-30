`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;              // posedges at 5, 15, 25, ...

  reg        rst_n = 1'b0;           // asserted from time 0
  reg [7:0]  a = 8'd0, b = 8'd0, c = 8'd0;
  wire [7:0] r_d, d_d;

  RefModule rm (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(r_d));
  TopModule dut (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_d));

  integer errors = 0, samples = 0;
  reg chk_en = 0;

  task check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if (r_d !== d_d) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t rst_n=%b a=%0d b=%0d c=%0d ref d=%0d dut d=%0d", $time, rst_n, a, b, c, r_d, d_d);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check();
    #5 check();
  end

  // One clock cycle of stimulus.  a/b/c change at posedge+1.  rmode describes what rst_n does inside the cycle
  // (all changes happen well before the next rising edge, asynchronously to the clock):
  //   0 hold           1 assert @+2      2 release @+2     3 assert @+1     4 release @+1
  //   5 assert @+7     6 release @+7     7 glitch low @+2..+3 (no edge inside)
  //   8 glitch low @+6..+8             9 glitch low @+2..+7 (spans the falling clock edge)
  task cyc(input [7:0] a_, input [7:0] b_, input [7:0] c_, input integer rmode);
    begin
      @(posedge clk); #1;
      a = a_; b = b_; c = c_;
      case (rmode)
        1: begin #1 rst_n = 1'b0; end
        2: begin #1 rst_n = 1'b1; end
        3: begin rst_n = 1'b0; end
        4: begin rst_n = 1'b1; end
        5: begin #6 rst_n = 1'b0; end
        6: begin #6 rst_n = 1'b1; end
        7: begin #1 rst_n = 1'b0; #1 rst_n = 1'b1; end
        8: begin #5 rst_n = 1'b0; #2 rst_n = 1'b1; end
        9: begin #1 rst_n = 1'b0; #5 rst_n = 1'b1; end
        default: ;
      endcase
    end
  endtask

  function [7:0] rv(input integer kind);
    reg [7:0] r;
    begin
      r = $urandom;
      case (kind)
        0: rv = r;
        1: rv = (r % 8) + 8'd1;                      // small, nonzero
        2: rv = 8'd255 - (r % 8);                    // large
        3: rv = (r & 8'h80) ? 8'h80 | (r % 4) : 8'h7C | (r % 4);   // around the sign boundary
        4: rv = r | 8'h01;                           // nonzero odd
        5: rv = 8'd1 << (r % 8);
        default: rv = r;
      endcase
    end
  endfunction

  integer i, j, k, n, kind, m;
  reg [7:0] av, bv, cv;
  reg [3:0] mode;
  // choose a legal reset event for the present state of rst_n
  function integer pick_event(input integer dummy);
    integer s;
    begin
      s = $urandom % 3;
      if (rst_n) pick_event = (s == 0) ? 1 : (s == 1) ? 3 : 5;
      else       pick_event = (s == 0) ? 2 : (s == 1) ? 4 : 6;
    end
  endfunction

  initial begin
    // --- power-up: reset asserted from time 0, held over several edges with non-zero inputs
    cyc(8'd200, 8'd100, 8'd150, 0); chk_en = 1;
    cyc(8'd17,  8'd33,  8'd9,   0);
    cyc(8'd250, 8'd251, 8'd252, 0);
    cyc(8'd77,  8'd88,  8'd99,  0);
    // release between edges; first edge samples (44,55,66), second edge samples (10,20,30)
    cyc(8'd44,  8'd55,  8'd66,  2);
    cyc(8'd10,  8'd20,  8'd30,  0);
    cyc(8'd7,   8'd6,   8'd5,   0);
    cyc(8'd150, 8'd140, 8'd160, 0);
    cyc(8'd1,   8'd2,   8'd3,   0);
    cyc(8'd255, 8'd255, 8'd255, 0);
    cyc(8'd0,   8'd0,   8'd0,   0);
    cyc(8'd128, 8'd127, 8'd129, 0);
    cyc(8'd127, 8'd128, 8'd126, 0);

    // --- explicit reset scenarios, each followed by distinct non-zero data to expose latency / stale registers
    for (k = 1; k <= 9; k = k + 1) begin
      for (j = 0; j < 3; j = j + 1) begin
        // run normally for a few cycles with non-zero data
        for (i = 0; i < 4; i = i + 1) cyc(rv(1) + 8'd20, rv(4) + 8'd30, rv(2), 0);
        if (rst_n) begin
          cyc(8'd90 + j, 8'd91, 8'd92, k);                     // event: assert (or glitch)
        end else begin
          cyc(8'd90 + j, 8'd91, 8'd92, 2);
        end
        // hold reset for j extra edges (if reset is still low) with non-zero data
        for (i = 0; i < j; i = i + 1) cyc(8'd60 + i, 8'd61, 8'd62, 0);
        if (!rst_n) cyc(8'd70 + k, 8'd71 + j, 8'd72, 2 + 2 * (k % 3));   // release at +2, +6.. (modes 2,4,6 only)
        for (i = 0; i < 6; i = i + 1) cyc(8'd100 + 10 * i + k, 8'd130 - 7 * i, 8'd50 + 20 * i + j, 0);
      end
    end

    // --- reset asserted at each phase of the cycle while d is non-zero, observed over the following edges
    for (n = 0; n < 600; n = n + 1) begin
      for (i = 0; i < 3; i = i + 1) cyc(rv(1) + 8'd10, rv(4) | 8'h40, rv(2), 0);
      kind = $urandom % 9 + 1;
      if (rst_n) cyc(rv(4), rv(4), rv(4), kind);
      m = $urandom % 4;
      for (i = 0; i < m; i = i + 1) cyc(rv(4), rv(4), rv(4), 0);
      if (!rst_n) cyc(rv(4), rv(4), rv(4), 2 * (1 + $urandom % 3));
      for (i = 0; i < 3; i = i + 1) cyc(rv(4), rv(4), rv(4), 0);
    end
    if (!rst_n) cyc(8'd1, 8'd2, 8'd3, 4);

    // --- no reset: full 256x256 sweep of (a,b) with random c, so every min / tie / sign case is hit at every latency
    for (i = 0; i < 256; i = i + 1)
      for (j = 0; j < 256; j = j + 1)
        cyc(i[7:0], j[7:0], rv($urandom % 6), 0);
    // sweeps of the other pairs with random third operand
    for (i = 0; i < 256; i = i + 1)
      for (j = 0; j < 64; j = j + 1)
        cyc(rv($urandom % 6), i[7:0], (j * 4 + ($urandom % 4)), 0);
    for (i = 0; i < 256; i = i + 1)
      for (j = 0; j < 64; j = j + 1)
        cyc((j * 4 + ($urandom % 4)), rv($urandom % 6), i[7:0], 0);
    // all 8x8x8 corner combinations (ties, extremes, sign boundary), each held for two cycles and then rotated
    for (i = 0; i < 512; i = i + 1) begin
      case (i[8:6]) 0: av = 0; 1: av = 1; 2: av = 127; 3: av = 128; 4: av = 129; 5: av = 254; 6: av = 255; default: av = 64; endcase
      case (i[5:3]) 0: bv = 0; 1: bv = 1; 2: bv = 127; 3: bv = 128; 4: bv = 129; 5: bv = 254; 6: bv = 255; default: bv = 64; endcase
      case (i[2:0]) 0: cv = 0; 1: cv = 1; 2: cv = 127; 3: cv = 128; 4: cv = 129; 5: cv = 254; 6: cv = 255; default: cv = 64; endcase
      cyc(av, bv, cv, 0);
      cyc(bv, cv, av, 0);
      cyc(cv, av, bv, 0);
    end

    // --- random with reset events at different densities
    for (n = 0; n < 6; n = n + 1) begin
      for (i = 0; i < 12000; i = i + 1) begin
        case (n)
          0: mode = 0;
          1: mode = ($urandom % 50 == 0) ? 1 : 0;
          2: mode = ($urandom % 12 == 0) ? 1 : 0;
          3: mode = ($urandom % 5 == 0) ? 1 : 0;
          4: mode = ($urandom % 3 == 0) ? 1 : 0;
          default: mode = ($urandom % 2 == 0) ? 1 : 0;
        endcase
        kind = $urandom % 6;
        if (mode == 1) begin
          if (rst_n && ($urandom % 4 == 0)) cyc(rv(kind), rv(kind), rv(kind), 7 + ($urandom % 3));
          else cyc(rv(kind), rv(kind), rv(kind), pick_event(0));
        end else
          cyc(rv(kind), rv(kind), rv(kind), 0);
      end
      if (!rst_n) cyc(rv(4), rv(4), rv(4), 4);
    end
    if (!rst_n) cyc(8'd5, 8'd5, 8'd5, 4);
    for (i = 0; i < 6; i = i + 1) cyc(rv(4), rv(4), rv(4), 0);
    @(posedge clk); #20;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin
    #200000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
