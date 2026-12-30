`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;   // posedges at 5,15,..; negedges at 10,20,..

  reg [1:0] ALUOp;
  reg [6:0] Funct7;
  reg [2:0] Funct3;
  wire [3:0] Operation_r;
  wire [3:0] Operation_d;

  RefModule ref_i (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_r));
  TopModule dut_i (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_d));

  // reference X is don't-care per bit (wildcard equality); DUT X/Z against a known reference bit is a mismatch
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  wire [3:0] vr_raw = {Operation_r};
  wire [3:0] vd = {Operation_d};
  wire [3:0] vr = vr_raw;

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({252'b0, vr}, {252'b0, vd})) errors = errors + 1;
      #5;
    end
  end

  // inputs are driven 2 ns after a posedge
  integer n, k, j;
  initial begin
    ALUOp <= 0; Funct7 <= 0; Funct3 <= 0;
    @(posedge clk); #2;

    // exhaustive over all 4096 input combinations
    for (n = 0; n < 4096; n = n + 1) begin
      {ALUOp, Funct3, Funct7} = n[11:0]; @(posedge clk); #2;
    end
    // exhaustive again in a different order (Funct7 slowest), then random
    for (n = 0; n < 4096; n = n + 1) begin
      {Funct7, ALUOp, Funct3} = n[11:0]; @(posedge clk); #2;
    end
    for (n = 0; n < 4000; n = n + 1) begin
      ALUOp = $urandom; Funct3 = $urandom;
      case ($urandom % 4) 0: Funct7 = 7'b0100000; 1: Funct7 = 7'b0000000; default: Funct7 = $urandom; endcase
      @(posedge clk); #2;
    end

    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
