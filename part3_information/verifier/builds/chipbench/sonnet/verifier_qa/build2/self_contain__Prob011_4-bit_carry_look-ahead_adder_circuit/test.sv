`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg [3:0] A_in, B_in;
  reg       C_1;
  wire [3:0] S_r, S_d;
  wire       CO_r, CO_d;

  RefModule ref_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_r), .CO(CO_r));
  TopModule dut_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_d), .CO(CO_d));

  // reference X/Z bits are wildcards; X/Z in the DUT where the reference has 0/1 mismatches
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({251'b0, CO_r, S_r}, {251'b0, CO_d, S_d})) errors = errors + 1;
      #5;
    end
  end

  integer n;
  reg [8:0] v;
  initial begin
    {A_in, B_in, C_1} <= 9'd0;
    @(posedge clk); #2;
    // all 512 input combinations, ascending
    for (n = 0; n < 512; n = n + 1) begin
      v = n; {A_in, B_in, C_1} = v;
      @(posedge clk); #2;
    end
    // all 512 combinations again, in a scrambled order (37 is odd, so n*37 mod 512 is a permutation)
    for (n = 0; n < 512; n = n + 1) begin
      v = n * 37 + 11; {A_in, B_in, C_1} = v;
      @(posedge clk); #2;
    end
    // all 512 combinations once more, descending
    for (n = 511; n >= 0; n = n - 1) begin
      v = n; {A_in, B_in, C_1} = v;
      @(posedge clk); #2;
    end
    // random
    for (n = 0; n < 500; n = n + 1) begin
      A_in = $urandom; B_in = $urandom; C_1 = $urandom;
      @(posedge clk); #2;
    end
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
