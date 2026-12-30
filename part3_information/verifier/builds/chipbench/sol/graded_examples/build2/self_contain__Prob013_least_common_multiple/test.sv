`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst_n=0;
reg [7:0] A=0;
reg [7:0] B=0;
reg vld_in=0;
wire [15:0] lcm_out_ref, lcm_out_dut;
wire [7:0] mcd_out_ref, mcd_out_dut;
wire vld_out_ref, vld_out_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<16; bitidx=bitidx+1) if (lcm_out_ref[bitidx] !== 1'bx && lcm_out_dut[bitidx] !== lcm_out_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<8; bitidx=bitidx+1) if (mcd_out_ref[bitidx] !== 1'bx && mcd_out_dut[bitidx] !== mcd_out_ref[bitidx]) errors=errors+1;
if (vld_out_ref !== 1'bx && vld_out_dut !== vld_out_ref) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst_n=0;
repeat(3) @(negedge clk);
rst_n=1;
for(step=0;step<500;step=step+1) begin
@(negedge clk);
vld_in=(step%45==0); A=(step/45)%8+1; B=(step/15)%11+1;
if (step==250) begin rst_n=0; end else if(step==252) begin rst_n=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
