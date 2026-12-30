`timescale 1ns/1ps
module tb;

integer errors=0, samples=0;
integer i,j,k;
reg [31:0] random_state=32'h91e10da5;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
function [31:0] edge32(input integer n);
 begin case(n)
 0:edge32=0; 1:edge32=1; 2:edge32=32'hffffffff; 3:edge32=32'h80000000;
 4:edge32=32'h7fffffff; 5:edge32=32'h80000001; 6:edge32=32'hfffffffe;
 7:edge32=31; 8:edge32=32; 9:edge32=33; 10:edge32=32'haaaaaaaa; default:edge32=32'h55555555;
 endcase end
endfunction
reg [4-1:0] A_in=0;
reg [4-1:0] B_in=0;
reg C_1=0;
wire [4-1:0] S_ref, S_dut;
wire CO_ref, CO_dut;
RefModule  reference(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_ref),.CO(CO_ref));
TopModule  dut(.A_in(A_in),.B_in(B_in),.C_1(C_1),.S(S_dut),.CO(CO_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(S_ref) === 1'bx) || (S_dut !== S_ref))) begin bad=1; if(errors<8) $display("t=%0t S: got=%h expected=%h",$time,S_dut,S_ref); end
if((1) && ((^(CO_ref) === 1'bx) || (CO_dut !== CO_ref))) begin bad=1; if(errors<8) $display("t=%0t CO: got=%h expected=%h",$time,CO_dut,CO_ref); end
if(bad) errors=errors+1; end endtask
task sample; begin #2; check; end endtask
initial begin
#1; A_in='1; B_in='1; C_1='1; #1; A_in=0; B_in=0; C_1=0; #1; 
for(i=0;i<512;i=i+1) begin {A_in,B_in,C_1}=i; sample; end

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
