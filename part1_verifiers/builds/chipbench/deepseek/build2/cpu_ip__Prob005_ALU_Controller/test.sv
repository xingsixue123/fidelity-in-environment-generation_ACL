`timescale 1ns/1ps
module tb;
  reg [1:0] ALUOp;
  reg [6:0] Funct7;
  reg [2:0] Funct3;
  wire [3:0] Operation_r, Operation_d;
  integer errors = 0, samples = 0, k;
  integer o, f3;
  reg [6:0] f7;

  RefModule r(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_r));
  TopModule d(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_d));

  task automatic apply;
    input [1:0] ao;
    input [2:0] fn3;
    input [6:0] fn7;
    begin
      ALUOp=ao; Funct3=fn3; Funct7=fn7;
      #1;
      samples = samples + 1;
      if (Operation_r !== Operation_d) begin
        errors = errors + 1;
        if (errors < 8) $display("Mismatch op=%b f3=%b f7=%b ref=%b dut=%b", ao,fn3,fn7,Operation_r,Operation_d);
      end
    end
  endtask

  initial begin
    ALUOp=0; Funct7=0; Funct3=0;
    for (o = 0; o < 4; o = o + 1)
      for (f3 = 0; f3 < 8; f3 = f3 + 1) begin
        apply(o, f3, 7'h00);
        apply(o, f3, 7'h20);
        apply(o, f3, 7'h40);
      end
    for (k = 0; k < 4000; k = k + 1)
      apply($urandom, $urandom, $urandom);
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
