`timescale 1ns/1ps
module tb;
  reg [1:0] ALUOp;
  reg [6:0] Funct7;
  reg [2:0] Funct3;
  wire [3:0] Operation_ref;
  wire [3:0] Operation_dut;
    integer op,f3,f7;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (Operation_ref !== Operation_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
  TopModule dut (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));
  initial begin
    ALUOp = 2'd0;
    Funct7 = 7'd0;
    Funct3 = 3'd0;
    for (op=0;op<4;op=op+1)
      for (f3=0;f3<8;f3=f3+1)
        for (f7=0;f7<128;f7=f7+1) begin
          ALUOp=op[1:0]; Funct3=f3[2:0]; Funct7=f7[6:0];
          #1 check;
        end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
