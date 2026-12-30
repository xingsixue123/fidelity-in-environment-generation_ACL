`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg clk_in;
reg rst;
wire clk_out7_ref, clk_out7_dut;
initial clk_in=0;
always #5 clk_in=~clk_in;
RefModule u_ref (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_ref));
TopModule u_dut (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_dut));
task check; begin
samples=samples+1;
if ((clk_out7_dut !== clk_out7_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
rst = 1'b1;
#2;
rst = 1'b0;
repeat (4) @(negedge clk_in);
#1; check();
rst = 1'b1;
for(i=0;i<260;i=i+1) begin
@(negedge clk_in);
#1; check();
@(posedge clk_in);
#2; check();
if (i==130) begin
rst = 1'b0;
#1; check();
@(posedge clk_in); #2; check();
rst = 1'b1;
end
end
#10; $finish;
end
endmodule
