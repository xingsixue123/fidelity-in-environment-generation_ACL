`timescale 1ns/1ps
module tb;
  reg  [1:0] ALUOp;
  reg  [6:0] Funct7;
  reg  [2:0] Funct3;
  wire [3:0] Op_ref, Op_dut;

  RefModule u_ref (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Op_ref));
  TopModule u_dut (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Op_dut));

  integer errors = 0;
  integer samples = 0;

  task automatic check;
    begin
      samples = samples + 1;
      if (Op_ref !== Op_dut) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t ALUOp=%b F7=%b F3=%b ref=%b dut=%b", $time, ALUOp, Funct7, Funct3, Op_ref, Op_dut);
      end
    end
  endtask

  task automatic apply(input [1:0] aop, input [6:0] f7, input [2:0] f3);
    begin
      ALUOp = aop; Funct7 = f7; Funct3 = f3;
      #1 check;
      #2 check;
      #1;
    end
  endtask

  reg [31:0] seed = 32'h5eed1234;
  integer v, n;
  reg [11:0] u;
  initial begin
    ALUOp = 0; Funct7 = 0; Funct3 = 0;
    #5;
    // exhaustive: ascending, descending, and a strided order (also exercises transitions between vectors)
    for (v = 0; v < 4096; v = v + 1) begin u = v; apply(u[11:10], u[9:3], u[2:0]); end
    for (v = 4095; v >= 0; v = v - 1) begin u = v; apply(u[11:10], u[9:3], u[2:0]); end
    for (v = 0; v < 4096; v = v + 1) begin u = (v * 1237) + 11; apply(u[11:10], u[9:3], u[2:0]); end
    // random order
    for (n = 0; n < 8000; n = n + 1) begin
      u = $random(seed);
      apply(u[11:10], u[9:3], u[2:0]);
    end
    #10 $finish;
  end

  initial begin #100_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
