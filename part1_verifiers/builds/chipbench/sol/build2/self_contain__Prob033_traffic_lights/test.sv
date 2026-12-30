`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst_n=0;
reg pass_request=0;
wire [7:0] clock_r,clock_c;
wire red_r,red_c;
wire yellow_r,yellow_c;
wire green_r,green_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_r),.red(red_r),.yellow(yellow_r),.green(green_r));
TopModule dut(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_c),.red(red_c),.yellow(yellow_c),.green(green_c));
task check;begin samples=samples+1;if((clock_r !== clock_c) || (red_r !== red_c) || (yellow_r !== yellow_c) || (green_r !== green_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst_n=1;
testing=1;
for(i=0;i<600;i=i+1) begin
@(negedge clk);
pass_request=$urandom;
if(i==300) begin rst_n=0;#1;check();#1;rst_n=1; end
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
