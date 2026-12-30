`timescale 1ns/1ps
module tb;
reg  clk;
reg  rst_n;
reg [7:0] A;
reg [7:0] B;
reg  vld_in;
wire [15:0] lcm_out_ref, lcm_out_dut;
wire [7:0] mcd_out_ref, mcd_out_dut;
wire  vld_out_ref, vld_out_dut;
initial begin clk=0; forever #5 clk=~clk; end
RefModule ref_i(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_ref),.mcd_out(mcd_out_ref),.vld_out(vld_out_ref));
TopModule dut_i(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_dut),.mcd_out(mcd_out_dut),.vld_out(vld_out_dut));
integer errors=0,samples=0;
task check; begin samples=samples+1;
if (vld_out_ref && lcm_out_dut !== lcm_out_ref) begin errors=errors+1; if (errors<8) $display("Mismatch lcm_out at %0t: ref=%h dut=%h",$time,lcm_out_ref,lcm_out_dut); end
if (vld_out_ref && mcd_out_dut !== mcd_out_ref) begin errors=errors+1; if (errors<8) $display("Mismatch mcd_out at %0t: ref=%h dut=%h",$time,mcd_out_ref,mcd_out_dut); end
if (vld_out_dut !== vld_out_ref) begin errors=errors+1; if (errors<8) $display("Mismatch vld_out at %0t: ref=%h dut=%h",$time,vld_out_ref,vld_out_dut); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
A=0;
B=0;
vld_in=0;
rst_n=1;
#1;
rst_n=0;
#1; check();
repeat(3) @(posedge clk); #1; check();
@(negedge clk);
rst_n=1;
for(k=0;k<2200;k=k+1) begin
@(negedge clk);
A=(k==0)?0:((k==500)?8'd250:(((k/100)*7)%37)+1);
B=(k==100)?0:((k==500)?8'd250:(((k/100)*11)%31)+1);
vld_in=(k%100==0);
#1; check();
if (k==1100) begin rst_n=0; #1; check(); end
if (k==1101) begin rst_n=1; end
@(posedge clk); #1; check();
end $finish; end
endmodule
