`timescale 1ns/1ps
module tb;
reg [1:0] ALUOp=0;
reg [6:0] Funct7=0;
reg [2:0] Funct3=0;
wire [3:0] Operation_ref, Operation_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
TopModule  candidate (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((Operation_ref !== Operation_dut)) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask

initial begin
checking=1;
for(i=0;i<4096;i=i+1) begin {ALUOp,Funct7,Funct3}=i;#2;check;end
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

