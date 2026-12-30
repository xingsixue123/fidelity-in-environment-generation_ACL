`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst_n=0;
wire [5:0] second_r,second_c;
wire [5:0] minute_r,minute_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst_n(rst_n),.second(second_r),.minute(minute_r));
TopModule dut(.clk(clk),.rst_n(rst_n),.second(second_c),.minute(minute_c));
task check;begin samples=samples+1;if((second_r !== second_c) || (minute_r !== minute_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst_n=1;
testing=1;
for(i=0;i<4100;i=i+1) begin
@(negedge clk);
if(i==2050) begin rst_n=0;#1;check();#1;rst_n=1; end
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
