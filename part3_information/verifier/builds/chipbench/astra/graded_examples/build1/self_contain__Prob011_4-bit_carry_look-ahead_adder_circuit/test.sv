`timescale 1ns/1ps
module tb;
reg [3:0] A_in=0;
reg [3:0] B_in=0;
reg C_1=0;
wire [3:0] S_ref, S_dut;
wire CO_ref, CO_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
TopModule  candidate (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((S_ref !== S_dut) || (CO_ref !== CO_dut)) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask

initial begin
checking=1;
for(i=0;i<512;i=i+1) begin {A_in,B_in,C_1}=i; #2; check; end
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

