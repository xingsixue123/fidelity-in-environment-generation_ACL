`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg [7:0] A;
reg [7:0] B;
reg vld_in;
wire [15:0] lcm_out_ref, lcm_out_dut;
wire [7:0] mcd_out_ref, mcd_out_dut;
wire vld_out_ref, vld_out_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_ref),.mcd_out(mcd_out_ref),.vld_out(vld_out_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_dut),.mcd_out(mcd_out_dut),.vld_out(vld_out_dut));
task check; begin samples=samples+1;
if(vld_out_ref) begin
for(j=0;j<16;j=j+1) if(lcm_out_ref[j]!==1'bx && lcm_out_ref[j]!==lcm_out_dut[j]) errors=errors+1;
end
if(vld_out_ref) begin
for(j=0;j<8;j=j+1) if(mcd_out_ref[j]!==1'bx && mcd_out_ref[j]!==mcd_out_dut[j]) errors=errors+1;
end
if (vld_out_ref!==1'bx && vld_out_ref !== vld_out_dut) errors=errors+1;
end endtask
initial begin
rst_n=0;
A=0;
B=0;
vld_in=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<750;i=i+1) begin
@(negedge clk);
A=i==60?255:(1+$urandom%15);
B=i==60?1:(1+$urandom%15);
vld_in=(i%30==0);
#1; check; @(posedge clk); #1; check;
if(i==375) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
