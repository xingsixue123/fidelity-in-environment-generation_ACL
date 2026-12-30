`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [7:0] in_A=0;
reg [7:0] in_B=0;
reg [1:0] in_operation=0;
wire [7:0] out_c_r,out_c_d;
RefModule ref_inst(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_r));
TopModule dut_inst(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_d));
task check; begin samples=samples+1; if((out_c_r !== out_c_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "not_self_contain__Prob005_8_bit_alu",$time);end end endtask
integer k; initial begin
in_A=0;
in_B=0;
in_operation=0;
for(k=0;k<500;k=k+1) begin #5;
in_A=$random;
in_B=$random;
in_operation=$random;
#2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
