`timescale 1ns/1ps
module tb;
reg [31:0] SrcA=0;
reg [31:0] SrcB=0;
reg [3:0] Operation=0;
wire [31:0] ALUResult_ref, ALUResult_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
TopModule  candidate (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));
function [31:0] edge_value(input integer x);
case(x) 0:edge_value=0;1:edge_value=1;2:edge_value=-1;3:edge_value=32'h80000000;4:edge_value=32'h7fffffff;5:edge_value=32'h80000001;6:edge_value=31;7:edge_value=32;8:edge_value=63;9:edge_value=32'haaaaaaaa;10:edge_value=32'h55555555;default:edge_value=32'hffff0000;endcase endfunction
task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((ALUResult_ref !== ALUResult_dut)) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask

initial begin
checking=1;
for(i=0;i<16;i=i+1) if(i!=11) begin Operation=i;
for(j=0;j<12;j=j+1) for(k=0;k<12;k=k+1) begin SrcA=edge_value(j);SrcB=edge_value(k);#2;check;end
for(j=0;j<64;j=j+1) begin SrcA=32'h80000001;SrcB=j;#2;check;end
repeat(500) begin SrcA=random_word();SrcB=random_word();#2;check;SrcB=SrcA;#2;check;end
end
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

