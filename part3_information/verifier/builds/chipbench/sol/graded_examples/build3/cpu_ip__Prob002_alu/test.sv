`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg [31:0] SrcA;
  reg [31:0] SrcB;
  reg [3:0] Operation;
  wire [31:0] ref_ALUResult, dut_ALUResult;
  RefModule ref_inst (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ref_ALUResult));
  TopModule dut_inst (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(dut_ALUResult));
  task check;
    begin
      samples=samples+1;
      if ({ref_ALUResult} !== {dut_ALUResult}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial SrcA=0;
  initial SrcB=0;
  initial Operation=0;
  initial begin
    #2;
    repeat (800) begin
      #5;
      SrcA=$urandom;
      SrcB=$urandom;
      Operation=$urandom;
      #1; check;
    end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
