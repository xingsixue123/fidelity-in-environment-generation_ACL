`timescale 1ns/1ps
module tb;
reg [3:0] A_in = '0;
reg [3:0] B_in = '0;
reg C_1 = '0;
wire [3:0] S_ref, S_dut;
wire CO_ref, CO_dut;
integer errors=0, samples=0;
integer i,j,k,t;
reg checking=0;
reg [31:0] random_state=32'h7139ac4d;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
RefModule  ref_model (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
TopModule  dut (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (S_dut !== S_ref) bad=1;
if (CO_dut !== CO_ref) bad=1;
 samples=samples+1;
 if(bad) begin
 errors=errors+1;
 if(errors<=8) $display("Mismatch at %0t", $time);
 end
 end
 end
endtask



initial begin
 
 checking=1;
 for(i=0;i<512;i=i+1) begin {A_in,B_in,C_1}=i; #2; check; end
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
