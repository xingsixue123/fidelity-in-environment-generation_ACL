`timescale 1ns/1ps
module tb;
logic clk;
logic rst;
logic signed_div_i;
logic [31:0] opdata1_i;
logic [31:0] opdata2_i;
logic start_i;
logic annul_i;
logic [63:0] result_o_ref;
logic ready_o_ref;
logic [63:0] result_o_dut;
logic ready_o_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_ref),.ready_o(ready_o_ref));
TopModule dut(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_dut),.ready_o(ready_o_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<64;k=k+1) if(result_o_ref[k] !== 1'bx && result_o_ref[k] !== result_o_dut[k]) bad=1;
if(ready_o_ref !== 1'bx && ready_o_ref !== ready_o_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst=1;
signed_div_i=0; opdata1_i=0; opdata2_i=0; start_i=0; annul_i=0;
for(integer i=0;i<1800;i=i+1) begin
  @(negedge clk);
  signed_div_i=$urandom;
opdata1_i=$urandom;
opdata2_i=$urandom;
start_i=$urandom;
annul_i=$urandom;
  rst=(i<2) ? 1 : 0;
  
start_i=(i>=3 && i<40)||(i>=50 && i<70)||(i>=86 && i<90)||(i>=100 && i<134)||(i>=150 && i<160)||(i>=170 && (i%50)<40);annul_i=(i==52 || i==225);if(i==3 || i==50 || i==53 || i==100 || i==150 || (i>=170 && i%50==0)) begin opdata1_i=i*12345;opdata2_i=i==150?0:(i%29)+1;end
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
