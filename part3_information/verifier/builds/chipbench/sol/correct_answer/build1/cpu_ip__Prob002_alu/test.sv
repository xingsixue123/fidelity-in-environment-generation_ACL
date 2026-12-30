`timescale 1ns/1ps
module tb;
  reg [31:0] SrcA;
  reg [31:0] SrcB;
  reg [3:0] Operation;
  wire [31:0] ref_ALUResult, dut_ALUResult;
  RefModule ref_u (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ref_ALUResult));
  TopModule dut_u (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(dut_ALUResult));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_ALUResult !== dut_ALUResult)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial SrcA=0;
  initial SrcB=0;
  initial Operation=0;
  always @(*) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    #2;
    testing=1;
    for (i=0;i<16;i=i+1) begin Operation=i; #2; check; end
    for (i=0;i<500;i=i+1) begin
      SrcA=$urandom;
      SrcB=$urandom;
      Operation=i%16;
      #2; check;
    end
    completed=1;
    $finish;
  end
endmodule
