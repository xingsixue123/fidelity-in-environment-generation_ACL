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
reg A=0;
reg B=0;
reg Ci=0;
wire D_ref, D_dut;
wire Co_ref, Co_dut;
RefModule  reference(.A(A),.B(B),.Ci(Ci),.D(D_ref),.Co(Co_ref));
TopModule  dut(.A(A),.B(B),.Ci(Ci),.D(D_dut),.Co(Co_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(D_ref) === 1'bx) || (D_dut !== D_ref))) begin bad=1; if(errors<8) $display("t=%0t D: got=%h expected=%h",$time,D_dut,D_ref); end
if((1) && ((^(Co_ref) === 1'bx) || (Co_dut !== Co_ref))) begin bad=1; if(errors<8) $display("t=%0t Co: got=%h expected=%h",$time,Co_dut,Co_ref); end
if(bad) errors=errors+1; end endtask
task sample; begin #2; check; end endtask
initial begin
#1; A='1; B='1; Ci='1; #1; A=0; B=0; Ci=0; #1; 
for(i=0;i<8;i=i+1) begin {A,B,Ci}=i; sample; end

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
