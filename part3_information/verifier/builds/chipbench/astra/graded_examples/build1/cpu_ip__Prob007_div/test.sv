`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst=0;
reg signed_div_i=0;
reg [31:0] opdata1_i=0;
reg [31:0] opdata2_i=0;
reg start_i=0;
reg annul_i=0;
wire [63:0] result_o_ref, result_o_dut;
wire ready_o_ref, ready_o_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
TopModule  candidate (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));
reg [31:0] x,y;
task run_div(input [31:0] a,b,input signed_mode,input cancel);
integer t;
begin
start_i=0;annul_i=0;tick;opdata1_i=a;opdata2_i=b;signed_div_i=signed_mode;start_i=1;tick;
for(t=1;t<=40;t=t+1) begin if(cancel && t==9) begin annul_i=1;start_i=0;end if(t==10) annul_i=0;tick;end
start_i=0;tick;tick;
// Exercise result discard if start drops before the finish edge.
if(cancel) begin start_i=1;tick;start_i=0;repeat(40) tick;end
end endtask
task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((result_o_ref !== result_o_dut) || (ready_o_ref !== ready_o_dut)) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask
task tick;
 begin
   #2; check;
   clk=1; #2; check;
   clk=0; #2; check;
 end
endtask
task reset_again;
 begin
   rst=1; #1; 
   repeat(3) tick;
   rst=0; #1; check;
 end
endtask

initial begin
rst=0; #1; rst=1;
clk=1; #2; clk=0; #2; checking=1; check;
repeat(2) tick;
rst=0; #2; check;
run_div(100,7,0,0);run_div(0,5,0,0);run_div(13,0,0,0);
run_div(-100,7,1,0);run_div(100,-7,1,0);run_div(-100,-7,1,0);
run_div(32'h7fffffff,1,0,0);run_div(1,32'hffffffff,0,0);
for(i=0;i<140;i=i+1) begin
 x=random_word()&32'h7fffffff;y=random_word()&32'h7fffffff;
 if(i%7==0) y=1+(i%31);if(i%19==0) y=0;
 if(i%2) x=-x;if(i%3==0 && i%2) y=-y;
 run_div(x,y,i%2,i%11==0);
end
opdata1_i=12345;opdata2_i=23;start_i=1;repeat(12) tick;reset_again;start_i=0;repeat(3) tick;
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

