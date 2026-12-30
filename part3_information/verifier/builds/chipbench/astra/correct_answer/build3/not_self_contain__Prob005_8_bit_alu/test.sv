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
reg [8-1:0] in_A=0;
reg [8-1:0] in_B=0;
reg [2-1:0] in_operation=0;
wire [8-1:0] out_c_ref, out_c_dut;
RefModule  reference(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_ref));
TopModule  dut(.in_A(in_A),.in_B(in_B),.in_operation(in_operation),.out_c(out_c_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(out_c_ref) === 1'bx) || (out_c_dut !== out_c_ref))) begin bad=1; if(errors<8) $display("t=%0t out_c: got=%h expected=%h",$time,out_c_dut,out_c_ref); end
if(bad) errors=errors+1; end endtask
task sample; begin #2; check; end endtask
initial begin
#1; in_A='1; in_B='1; in_operation='1; #1; in_A=0; in_B=0; in_operation=0; #1; 
for(i=0;i<262144;i=i+1) begin {in_operation,in_A,in_B}=i; sample; end

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
