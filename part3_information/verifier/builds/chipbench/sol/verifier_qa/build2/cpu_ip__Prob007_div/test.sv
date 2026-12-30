`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst;
reg signed_div_i;
reg [31:0] opdata1_i;
reg [31:0] opdata2_i;
reg start_i;
reg annul_i;
wire [63:0] result_o_ref, result_o_dut;
wire ready_o_ref, ready_o_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_ref),.ready_o(ready_o_ref));
TopModule dut(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_dut),.ready_o(ready_o_dut));
task check; begin samples=samples+1;
for(j=0;j<64;j=j+1) if(result_o_ref[j]!==1'bx && result_o_ref[j]!==result_o_dut[j]) errors=errors+1;
if (ready_o_ref!==1'bx && ready_o_ref !== ready_o_dut) errors=errors+1;
end endtask
initial begin
rst=1;
signed_div_i=0;
opdata1_i=0;
opdata2_i=0;
start_i=0;
annul_i=0;
#1; check; repeat(3) @(negedge clk);
rst=0;
for(i=0;i<900;i=i+1) begin
@(negedge clk);
signed_div_i=($urandom % 2);
opdata1_i=$urandom;
opdata2_i=(i%100==0?0:($urandom%1024+1));
start_i=(i%50<43);
annul_i=(i%100==15);
#1; check; @(posedge clk); #1; check;
if(i==450) begin
rst=1;
#1;check;
rst=0;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
