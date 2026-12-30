`timescale 1ns/1ps
module tb;
reg [7:0] A = '0;
wire [15:0] B_ref, B_dut;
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
RefModule  ref_model (.A(A), .B(B_ref));
TopModule  dut (.A(A), .B(B_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (B_dut !== B_ref) bad=1;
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
 for(i=0;i<256;i=i+1) begin A=i; #2; check; end
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
