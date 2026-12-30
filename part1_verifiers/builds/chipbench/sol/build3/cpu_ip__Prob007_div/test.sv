`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst=0;
reg signed_div_i=0;
reg [31:0] opdata1_i=0;
reg [31:0] opdata2_i=0;
reg start_i=0;
reg annul_i=0;
wire [63:0] result_o_r,result_o_d;
wire ready_o_r,ready_o_d;
RefModule ref_inst(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_r),.ready_o(ready_o_r));
TopModule dut_inst(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_d),.ready_o(ready_o_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((result_o_r !== result_o_d) || (ready_o_r !== ready_o_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "cpu_ip__Prob007_div",$time);end end endtask
initial rst=1;
integer k; initial begin
#2; check; #18;
rst=0;
signed_div_i=0;
opdata1_i=0;
opdata2_i=0;
start_i=0;
annul_i=0;
for(k=0;k<500;k=k+1) begin @(negedge clk); #1;
signed_div_i=$random;
opdata1_i=$random;
opdata2_i=(k<50?0:$random);
start_i=(k%100<45);
annul_i=(k%100==70);
if(k%137==136) rst=1; else rst=0;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
