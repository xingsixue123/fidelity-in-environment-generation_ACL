`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg [31:0] SrcA=0;
reg [31:0] SrcB=0;
reg [3:0] Operation=0;
wire [31:0] ALUResult_ref,ALUResult_dut;
RefModule oracle(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_ref));
TopModule dut(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_dut));
function [31:0] edgeval(input integer n); case(n) 0:edgeval=0;1:edgeval=1;2:edgeval=32'hffffffff;3:edgeval=32'h80000000;4:edgeval=32'h7fffffff;5:edgeval=31;6:edgeval=32;7:edgeval=33;8:edgeval=32'haaaaaaaa;9:edgeval=32'h55555555;10:edgeval=32'h80000001;default:edgeval=32'hffff0000;endcase endfunction
task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({ALUResult_dut} !== {ALUResult_ref}) bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{ALUResult_ref},{ALUResult_dut});end
 end end endtask
initial begin
#1;SrcA='1;SrcB='1;Operation='1;#1;SrcA=0;SrcB=0;Operation=0;#1;checking=1;
for(i=0;i<16;i=i+1) if(i!=11) begin Operation=i;
 for(j=0;j<12;j=j+1) for(k=0;k<12;k=k+1) begin SrcA=edgeval(j);SrcB=edgeval(k);#2;check;end
 for(j=0;j<32;j=j+1) begin SrcA=32'h80000001;SrcB=32'hffffffe0|j;#2;check;end
 for(j=0;j<400;j=j+1) begin SrcA=rng();SrcB=(j%7==0)?SrcA:rng();#2;check;end end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
