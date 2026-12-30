`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg [7:0] in_A=0;
reg [7:0] in_B=0;
reg [1:0] in_operation=0;
wire [7:0] out_c_ref, out_c_dut;
RefModule good(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
TopModule dut(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<8; bitidx=bitidx+1) if (out_c_ref[bitidx] !== 1'bx && out_c_dut[bitidx] !== out_c_ref[bitidx]) errors=errors+1;
end endtask
initial begin
#5;
for(step=0;step<1024;step=step+1) begin
#3;
in_A=step[7:0]; in_B=~step[7:0]; in_operation=step[9:8];
#1; check();
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
