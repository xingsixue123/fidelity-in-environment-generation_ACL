`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg  [7:0]  A;
  wire [15:0] B_ref, B_dut;

  RefModule ref_i (.A(A), .B(B_ref));
  TopModule dut_i (.A(A), .B(B_dut));

  // reference X (and only reference X) is "don't care" per bit
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({240'b0, B_ref}, {240'b0, B_dut})) errors = errors + 1;
      #5;
    end
  end

  // stimulus: the input changes 2 ns after each posedge
  integer n;
  initial begin
    A <= 8'd0;
    @(posedge clk); #2;
    for (n = 0; n < 256; n = n + 1) begin          // exhaustive, ascending
      A = n[7:0];
      @(posedge clk); #2;
    end
    for (n = 255; n >= 0; n = n - 1) begin         // exhaustive, descending
      A = n[7:0];
      @(posedge clk); #2;
    end
    for (n = 0; n < 256; n = n + 1) begin          // each value after the complement of the previous one
      A = (n & 1) ? ~n[7:0] : n[7:0];
      @(posedge clk); #2;
      A = ~A;
      @(posedge clk); #2;
    end
    for (n = 0; n < 2000; n = n + 1) begin         // random
      A = $urandom;
      @(posedge clk); #2;
    end
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
