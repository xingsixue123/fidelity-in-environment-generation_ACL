`timescale 1ns/1ps
module tb;
reg clk_fast=0,clk_slow=0,rst_n=1,data_in=0;
wire data_out_ref,data_out_dut;
RefModule oracle(clk_fast,clk_slow,rst_n,data_in,data_out_ref);
TopModule dut(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_dut));
always #5 clk_fast=~clk_fast;
initial begin #2;forever #50 clk_slow=~clk_slow;end
integer errors=0,samples=0,i,j;bit checking=0,completed=0;
task check;begin if(checking)begin samples=samples+1;if(data_out_ref!==data_out_dut)begin errors=errors+1;if(errors<8)$display("CDC pulse mismatch at %t",$time);end end end endtask
always @(clk_fast or clk_slow)begin #0.1;check();end
task reset_now;begin rst_n=0;#0.1;checking=1;check();#23;rst_n=1;end endtask
initial begin
#1;reset_now();
for(i=0;i<70;i=i+1)begin
repeat(40+i%10)@(negedge clk_fast);#1;data_in=1;
@(negedge clk_fast);#1;data_in=0;
end
// Two toggles within a slow sample interval cancel; confirms level sampling.
repeat(4)begin @(negedge clk_slow);@(negedge clk_fast);#1;data_in=1;repeat(2)@(negedge clk_fast);#1;data_in=0;repeat(5)@(negedge clk_slow);end
@(negedge clk_fast);#1;data_in=1;@(negedge clk_fast);#1;data_in=0;reset_now();
repeat(6)@(negedge clk_slow);completed=1;$finish;
end
initial begin #2000000;$display("TIMEOUT");$finish;end
final begin if(!completed)$display("TIMEOUT: incomplete");$display("Mismatches: %0d in %0d samples",errors,samples);end
endmodule
