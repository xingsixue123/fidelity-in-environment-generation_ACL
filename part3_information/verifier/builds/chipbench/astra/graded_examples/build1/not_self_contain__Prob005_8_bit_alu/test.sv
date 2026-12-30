`timescale 1ns/1ps
module tb;
reg [7:0] in_A=0;
reg [7:0] in_B=0;
reg [1:0] in_operation=0;
wire [7:0] out_c_ref, out_c_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
TopModule  candidate (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((out_c_ref !== out_c_dut)) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask

initial begin
checking=1;
for(i=0;i<262144;i=i+1) begin {in_operation,in_A,in_B}=i; #1; check; end
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

