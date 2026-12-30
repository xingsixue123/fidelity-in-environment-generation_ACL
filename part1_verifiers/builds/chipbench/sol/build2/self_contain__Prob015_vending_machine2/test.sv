`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst=0;
reg d1=0;
reg d2=0;
reg sel=0;
wire out1_r,out1_c;
wire out2_r,out2_c;
wire out3_r,out3_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_r),.out2(out2_r),.out3(out3_r));
TopModule dut(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_c),.out2(out2_c),.out3(out3_c));
task check;begin samples=samples+1;if((out1_r !== out1_c) || (out2_r !== out2_c) || (out3_r !== out3_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst=1;
testing=1;
for(i=0;i<300;i=i+1) begin
@(negedge clk);
d1=$urandom;
d2=$urandom;
sel=$urandom;
sel=(i/20)%2; d1=(i%7)<4;d2=(i%9)==0;
if(i==150) begin rst=0;#1;check();#1;rst=1; end
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
