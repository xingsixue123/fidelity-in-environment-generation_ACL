`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;   // posedges at 5,15,..; negedges at 10,20,..

  reg rst_n;
  reg [7:0] a;
  reg [7:0] b;
  reg [7:0] c;
  wire [7:0] d_r;
  wire [7:0] d_d;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_r));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_d));

  // reference X is don't-care per bit (wildcard equality); DUT X/Z against a known reference bit is a mismatch
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  wire [7:0] vr_raw = {d_r};
  wire [7:0] vd = {d_d};
  wire [7:0] vr = vr_raw;

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({248'b0, vr}, {248'b0, vd})) errors = errors + 1;
      #5;
    end
  end

  // inputs are driven 2 ns after a posedge
  integer n, k, j;
  initial begin
    rst_n <= 0; a <= 8'd200; b <= 8'd100; c <= 8'd50;
    @(posedge clk); #2;

    // start-up reset (inputs random during reset)
    for (n = 0; n < 3; n = n + 1) begin a = $urandom; b = $urandom; c = $urandom; @(posedge clk); #2; end
    rst_n = 1;
    // value patterns: each input is the unique minimum, ties, 0 and 255
    for (n = 0; n < 4000; n = n + 1) begin
      a = $urandom; b = $urandom; c = $urandom;
      case ($urandom % 10)
        0: begin b = a; end
        1: begin c = b; end
        2: begin c = a; end
        3: begin a = 0; end
        4: begin b = 8'hff; c = 8'hff; end
        5: begin a = b; b = c; end
        6: begin a = 8'd10 + ($urandom % 3); b = 8'd10 + ($urandom % 3); c = 8'd10 + ($urandom % 3); end
        default: ;
      endcase
      @(posedge clk); #2;
    end
    // asynchronous reset pulses at off-edge times (inputs random, outputs nonzero before)
    for (k = 0; k < 40; k = k + 1) begin
      for (j = 0; j < 4; j = j + 1) begin a = 8'd50 + k; b = 8'd60 + j; c = 8'd70; @(posedge clk); #2; end
      case (k % 5)
        0: begin rst_n = 0; #1 rst_n = 1; @(posedge clk); #2; end                           // pulse that spans no clock edge
        1: begin rst_n = 0; @(posedge clk); #2; rst_n = 1; end                              // spans one edge
        2: begin rst_n = 0; @(posedge clk); #2; @(posedge clk); #2; @(posedge clk); #2; rst_n = 1; end                    // spans three edges
        3: begin #4 rst_n = 0; #1 rst_n = 1; @(posedge clk); #2; end                        // pulse a few ns before the edge
        default: begin #4 rst_n = 0; @(posedge clk); #2; #4 rst_n = 1; @(posedge clk); #2; end             // asserted before an edge, released 4 ns after the next
      endcase
      a = $urandom; b = $urandom; c = $urandom;
      for (j = 0; j < 5; j = j + 1) begin a = $urandom; b = $urandom; c = $urandom; @(posedge clk); #2; end
    end

    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
