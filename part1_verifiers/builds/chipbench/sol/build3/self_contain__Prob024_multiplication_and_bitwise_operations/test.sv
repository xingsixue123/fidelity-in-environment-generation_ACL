`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [7:0] A=0;
wire [15:0] B_r,B_d;
RefModule ref_inst(.A(A),.B(B_r));
TopModule dut_inst(.A(A),.B(B_d));
task check; begin samples=samples+1; if((B_r !== B_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob024_multiplication_and_bitwise_operations",$time);end end endtask
integer k; initial begin
A=0;
for(k=0;k<300;k=k+1) begin #5;
A=(k&255);
#2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
