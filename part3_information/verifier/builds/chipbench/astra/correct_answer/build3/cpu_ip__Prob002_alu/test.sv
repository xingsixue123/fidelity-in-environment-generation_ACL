`timescale 1ns/1ps
module tb;

integer errors=0, samples=0;
integer i,j,k;
reg [31:0] random_state=32'h91e10da5;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
function [31:0] edge32(input integer n);
 begin case(n)
 0:edge32=0; 1:edge32=1; 2:edge32=32'hffffffff; 3:edge32=32'h80000000;
 4:edge32=32'h7fffffff; 5:edge32=32'h80000001; 6:edge32=32'hfffffffe;
 7:edge32=31; 8:edge32=32; 9:edge32=33; 10:edge32=32'haaaaaaaa; default:edge32=32'h55555555;
 endcase end
endfunction
reg [32-1:0] SrcA=0;
reg [32-1:0] SrcB=0;
reg [4-1:0] Operation=0;
wire [32-1:0] ALUResult_ref, ALUResult_dut;
RefModule  reference(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_ref));
TopModule  dut(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((Operation!=11) && ((^(ALUResult_ref) === 1'bx) || (ALUResult_dut !== ALUResult_ref))) begin bad=1; if(errors<8) $display("t=%0t ALUResult: got=%h expected=%h",$time,ALUResult_dut,ALUResult_ref); end
if(bad) errors=errors+1; end endtask
task sample; begin #2; check; end endtask
initial begin
#1; SrcA='1; SrcB='1; Operation='1; #1; SrcA=0; SrcB=0; Operation=0; #1; 
for(i=0;i<16;i=i+1) begin
 Operation=i;
 for(j=0;j<12;j=j+1) for(k=0;k<12;k=k+1) begin SrcA=edge32(j); SrcB=edge32(k); sample; end
 for(j=0;j<64;j=j+1) begin SrcA=32'h80000001; SrcB=j; sample; end
 repeat(400) begin SrcA=rnd(); SrcB=rnd(); sample; SrcB=SrcA; sample; end
end

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
