`timescale 1ns/1ps
module tb;
reg clk=0,rst,signed_div_i,start_i,annul_i;reg[31:0]opdata1_i,opdata2_i;
wire[63:0]result_o,rresult;wire ready_o,rready;integer errors=0,samples=0,i,cycles;
always #5 clk=~clk;
TopModule dut(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o),.ready_o(ready_o));
RefModule refm(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(rresult),.ready_o(rready));
task check;begin #1;samples=samples+1;if({result_o,ready_o}!=={rresult,rready})errors=errors+1;end endtask
task operate(input[31:0]aa,input[31:0]bb,input sg);begin
 @(negedge clk);opdata1_i=aa;opdata2_i=bb;signed_div_i=sg;start_i=1;
 cycles=0;while(!rready&&cycles<40)begin @(posedge clk);check;cycles=cycles+1;end
 repeat(2)begin @(posedge clk);check;end
 @(negedge clk);start_i=0;@(posedge clk);check;
end endtask
initial begin rst=1;signed_div_i=0;start_i=0;annul_i=0;opdata1_i=0;opdata2_i=0;
 repeat(2)begin @(posedge clk);check;end @(negedge clk);rst=0;
 operate(100,7,0);operate(32'hfffffff9,3,1);operate(32'h8ffffff9,32'hffffffff,1);
 operate(32'hffffffff,0,0);operate(32'h80000000,0,1);
 for(i=0;i<24;i=i+1)begin operate($urandom&32'h7fffffff,$urandom&32'h7fffffff,i[0]);end
 @(negedge clk);opdata1_i=12345;opdata2_i=17;start_i=1;
 repeat(7)begin @(posedge clk);check;end
 @(negedge clk);annul_i=1;@(posedge clk);check;@(negedge clk);annul_i=0;start_i=0;
 @(posedge clk);check;
 @(negedge clk);opdata1_i=999;opdata2_i=11;start_i=1;
 repeat(20)begin @(posedge clk);check;end
 @(negedge clk);start_i=0;repeat(16)begin @(posedge clk);check;end
 $finish;end
initial begin #100000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
