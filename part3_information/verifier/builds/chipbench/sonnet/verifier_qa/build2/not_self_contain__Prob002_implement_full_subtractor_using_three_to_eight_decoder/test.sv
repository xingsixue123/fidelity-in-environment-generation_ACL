`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;   // posedges at 5,15,..; negedges at 10,20,..

  reg A;
  reg B;
  reg Ci;
  wire D_r;
  wire D_d;
  wire Co_r;
  wire Co_d;

  RefModule ref_i (.A(A), .B(B), .Ci(Ci), .D(D_r), .Co(Co_r));
  TopModule dut_i (.A(A), .B(B), .Ci(Ci), .D(D_d), .Co(Co_d));

  // reference X is don't-care per bit (wildcard equality); DUT X/Z against a known reference bit is a mismatch
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  wire [1:0] vr_raw = {D_r, Co_r};
  wire [1:0] vd = {D_d, Co_d};
  wire [1:0] vr = vr_raw;

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({254'b0, vr}, {254'b0, vd})) errors = errors + 1;
      #5;
    end
  end

  // inputs are driven 2 ns after a posedge
  integer n, k, j;
  initial begin
    A <= 0; B <= 0; Ci <= 0;
    @(posedge clk); #2;

    for (n = 0; n < 64; n = n + 1) begin {A, B, Ci} = n[2:0]; @(posedge clk); #2; end                 // all 8 combinations, repeatedly
    for (n = 0; n < 16; n = n + 1) begin {A, B, Ci} = 3'b000 ^ (n[0] ? 3'b111 : 3'b000); @(posedge clk); #2; end   // 0 <-> 7 flips
    for (n = 0; n < 2000; n = n + 1) begin {A, B, Ci} = $urandom; @(posedge clk); #2; end
    for (n = 0; n < 8; n = n + 1) begin {A, B, Ci} = n[2:0]; #1 {A, B, Ci} = ~n[2:0]; @(posedge clk); #2; end

    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
