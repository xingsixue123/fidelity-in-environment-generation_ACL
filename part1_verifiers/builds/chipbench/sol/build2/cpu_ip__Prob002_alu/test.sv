`timescale 1ns/1ps
module tb;
reg [31:0] SrcA=0;
reg [31:0] SrcB=0;
reg [3:0] Operation=0;
wire [31:0] ALUResult_r,ALUResult_c;
integer errors=0,samples=0;
RefModule r(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_r));
TopModule dut(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_c));
task check;begin samples=samples+1;if((ALUResult_r !== ALUResult_c)) errors=errors+1;end endtask
reg testing=0;integer i;
initial begin
#2;
testing=1;
for(i=0;i<600;i=i+1) begin
#3;
SrcA=$urandom;
SrcB=$urandom;
Operation=$urandom;
if(i%16==0) begin SrcA=32'h80000000;SrcB=32'h7fffffff;end else if(i%16==1) begin SrcA=32'hffffffff;SrcB=32'h00000001;end
Operation=i%16; if(Operation==11) Operation=0; if(i%5==0) SrcB=SrcA;
#1;check();
end
#2;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
