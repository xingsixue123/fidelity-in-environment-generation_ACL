`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [3:0] A_in=0;
reg [3:0] B_in=0;
reg C_1=0;
wire [3:0] S_r,S_d;
wire CO_r,CO_d;
RefModule ref_inst(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_r),.CO(CO_r));
TopModule dut_inst(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_d),.CO(CO_d));
task check; begin samples=samples+1; if((S_r !== S_d) || (CO_r !== CO_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob011_4-bit_carry_look-ahead_adder_circuit",$time);end end endtask
integer k; initial begin
A_in=0;
B_in=0;
C_1=0;
for(k=0;k<512;k=k+1) begin #5;
A_in=(k&15);
B_in=((k>>4)&15);
C_1=((k>>8)&1);
#2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
