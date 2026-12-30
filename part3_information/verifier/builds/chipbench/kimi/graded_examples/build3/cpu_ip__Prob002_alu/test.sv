`timescale 1ns/1ps
module tb;
reg [31:0] SrcA,SrcB; reg [3:0] Operation;
wire [31:0] ALUResult_ref,ALUResult_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_ref));
TopModule dut(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_dut));
task sample;begin #1;samples=samples+1;if({ALUResult_ref} !== {ALUResult_dut}) errors=errors+1;end endtask
initial begin
  for(i=0;i<1000;i=i+1) begin SrcA=$urandom; SrcB=$urandom; Operation=$urandom; sample; end
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
