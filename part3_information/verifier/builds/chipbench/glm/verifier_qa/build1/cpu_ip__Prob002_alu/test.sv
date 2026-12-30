`timescale 1ps/1ps
module tb;
  reg clk=0;
  reg [31:0] SrcA,SrcB;
  reg [3:0] Operation;
  logic [31:0] ALUResult_ref,ALUResult_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_ref));
  TopModule dut(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_dut));
  always @(posedge clk) begin #1; samples++; if(ALUResult_dut !== ALUResult_ref) errors++; end
  initial begin
    for(i=0;i<1000;i++) begin
      @(negedge clk); SrcA=$urandom; SrcB=$urandom;
      Operation=$urandom_range(0,14); if(Operation>=4'b1011) Operation=Operation+1;
    end
    #2 $finish;
  end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
