`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst=0;
reg signed_div_i=0;
reg [31:0] opdata1_i=0;
reg [31:0] opdata2_i=0;
reg start_i=0;
reg annul_i=0;
wire [63:0] result_o_ref, result_o_dut;
wire ready_o_ref, ready_o_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
TopModule dut(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<64; bitidx=bitidx+1) if (result_o_ref[bitidx] !== 1'bx && result_o_dut[bitidx] !== result_o_ref[bitidx]) errors=errors+1;
if (ready_o_ref !== 1'bx && ready_o_dut !== ready_o_ref) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst=1;
repeat(3) @(negedge clk);
rst=0;
for(step=0;step<400;step=step+1) begin
@(negedge clk);
start_i=(step%48<43); annul_i=(step==100 || step==200); signed_div_i=(step/48)%2; opdata1_i=(step/48==1 ? -32'd12345 : step/48==2 ? 32'd98765432 : 32'd123456789); opdata2_i=(step/48==0 ? 32'd37 : step/48==2 ? 32'd17 : step/48==3 ? 0 : -32'd17);
if (step==200) begin rst=1; end else if(step==202) begin rst=0; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
