`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg [1:0] ALUOp;
  reg [6:0] Funct7;
  reg [2:0] Funct3;
  wire [3:0] ref_Operation, dut_Operation;
  RefModule ref_inst (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(ref_Operation));
  TopModule dut_inst (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(dut_Operation));
  task check;
    begin
      samples=samples+1;
      if ({ref_Operation} !== {dut_Operation}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial ALUOp=0;
  initial Funct7=0;
  initial Funct3=0;
  initial begin
    #2;
    repeat (800) begin
      #5;
      ALUOp=$urandom;
      Funct7=$urandom;
      Funct3=$urandom;
      #1; check;
    end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
