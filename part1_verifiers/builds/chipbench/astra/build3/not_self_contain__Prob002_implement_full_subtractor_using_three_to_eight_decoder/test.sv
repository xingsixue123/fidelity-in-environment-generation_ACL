`timescale 1ns/1ps
module tb;
reg A = '0;
reg B = '0;
reg Ci = '0;
wire D_ref, D_dut;
wire Co_ref, Co_dut;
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
RefModule  ref_model (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
TopModule  dut (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (D_dut !== D_ref) bad=1;
if (Co_dut !== Co_ref) bad=1;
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
 for(i=0;i<8;i=i+1) begin {A,B,Ci}=i; #2; check; end
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
