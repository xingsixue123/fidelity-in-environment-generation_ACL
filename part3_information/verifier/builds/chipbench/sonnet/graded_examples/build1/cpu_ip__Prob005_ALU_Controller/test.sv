`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg [1:0] ALUOp;
  reg [6:0] Funct7;
  reg [2:0] Funct3;
  wire [3:0] op_r, op_d;

  RefModule u_ref (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(op_r));
  TopModule u_dut (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(op_d));

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    integer i;
    reg bad;
    if (chk_en) begin
      samples++;
      bad = 0;
      if ($isunknown(op_r)) begin
        for (i = 0; i < 4; i++)
          if (op_r[i] !== 1'bx && op_r[i] !== 1'bz && op_r[i] !== op_d[i]) bad = 1;
      end else
        bad = (op_r !== op_d);
      if (bad) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t ALUOp=%b Funct3=%b Funct7=%b ref=%b dut=%b", $time, ALUOp, Funct3, Funct7, op_r, op_d);
      end
    end
  endtask

  task automatic apply(input [1:0] a, input [2:0] f3, input [6:0] f7);
    begin
      ALUOp = a; Funct3 = f3; Funct7 = f7;
      #3 compare;
      #6 compare;
      #1;
    end
  endtask

  integer i, k;
  reg [11:0] v, w;
  initial begin
    ALUOp = 0; Funct3 = 0; Funct7 = 0;
    #1 chk_en = 1;
    // 1) exhaustive: all 2^12 combinations of {ALUOp, Funct3, Funct7}, in order
    for (i = 0; i < 4096; i++) begin
      v = i;
      apply(v[11:10], v[9:7], v[6:0]);
    end
    // 2) exhaustive again in a different (bit-reversed Funct7 / interleaved) order
    for (i = 0; i < 4096; i++) begin
      v = (i * 2749) & 12'hFFF;      // odd multiplier: a permutation of 0..4095
      apply(v[11:10], v[9:7], v[6:0]);
    end
    // 3) the table's named Funct7 values with every ALUOp/Funct3, repeated with single-bit-different Funct7
    for (i = 0; i < 4; i++)
      for (k = 0; k < 8; k++) begin
        apply(i[1:0], k[2:0], 7'b0000000);
        apply(i[1:0], k[2:0], 7'b0100000);
        apply(i[1:0], k[2:0], 7'b0000001);
        apply(i[1:0], k[2:0], 7'b1000000);
        apply(i[1:0], k[2:0], 7'b0100001);
        apply(i[1:0], k[2:0], 7'b0010000);
        apply(i[1:0], k[2:0], 7'b1100000);
        apply(i[1:0], k[2:0], 7'b1111111);
        apply(i[1:0], k[2:0], 7'b0000000);
      end
    // 4) random transitions (state-holding / latch detection)
    for (i = 0; i < 20000; i++) begin
      v = $urandom;
      if ($urandom % 3 == 0) v[6:0] = ($urandom % 2) ? 7'b0100000 : 7'b0000000;
      apply(v[11:10], v[9:7], v[6:0]);
    end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
