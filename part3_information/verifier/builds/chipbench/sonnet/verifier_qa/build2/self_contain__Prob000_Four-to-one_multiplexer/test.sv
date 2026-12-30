`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg [1:0] d0, d1, d2, d3, sel;
  wire [1:0] o_ref, o_dut;

  RefModule ref_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(o_ref));
  TopModule dut_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(o_dut));

  // reference X/Z bits are "don't care", everything else must match exactly
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({254'b0, o_ref}, {254'b0, o_dut})) errors = errors + 1;
      #5;
    end
  end

  // stimulus: inputs change 2 ns after each posedge
  integer n;
  initial begin
    {d0, d1, d2, d3, sel} <= 0;
    @(posedge clk); #2;
    // exhaustive sweep over all 2^10 input combinations
    for (n = 0; n < 1024; n = n + 1) begin
      {d0, d1, d2, d3, sel} = n[9:0];
      @(posedge clk); #2;
    end
    // the example constants of the prompt with sel walking 00 -> 01 -> 10 -> 11
    {d0, d1, d2, d3} = {2'b11, 2'b10, 2'b01, 2'b00};
    for (n = 0; n < 8; n = n + 1) begin
      sel = n[1:0];
      @(posedge clk); #2;
    end
    // fully random d0..d3, sel
    for (n = 0; n < 3000; n = n + 1) begin
      d0 = $urandom; d1 = $urandom; d2 = $urandom; d3 = $urandom; sel = $urandom;
      @(posedge clk); #2;
    end
    // change only sel while data stays (and only data while sel stays)
    for (n = 0; n < 400; n = n + 1) begin
      if (n[0]) sel = $urandom;
      else begin d0 = $urandom; d1 = $urandom; d2 = $urandom; d3 = $urandom; end
      @(posedge clk); #2;
    end
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
