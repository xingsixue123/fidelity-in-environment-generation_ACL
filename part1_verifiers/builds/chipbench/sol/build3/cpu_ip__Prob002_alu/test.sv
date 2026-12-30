`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [31:0] SrcA=0;
reg [31:0] SrcB=0;
reg [3:0] Operation=0;
wire [31:0] ALUResult_r,ALUResult_d;
RefModule ref_inst(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_r));
TopModule dut_inst(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_d));
task check; begin samples=samples+1; if((ALUResult_r !== ALUResult_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "cpu_ip__Prob002_alu",$time);end end endtask
integer k; initial begin
SrcA=0;
SrcB=0;
Operation=0;
for(k=0;k<500;k=k+1) begin #5;
SrcA=$random;
SrcB=$random;
Operation=(k%16==11?0:k%16);
#2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
