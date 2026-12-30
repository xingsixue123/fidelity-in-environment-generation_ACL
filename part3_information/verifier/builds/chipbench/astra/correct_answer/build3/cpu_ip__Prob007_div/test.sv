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
reg clk=0;
reg rst=0;
reg signed_div_i=0;
reg [32-1:0] opdata1_i=0;
reg [32-1:0] opdata2_i=0;
reg start_i=0;
reg annul_i=0;
wire [64-1:0] result_o_ref, result_o_dut;
wire ready_o_ref, ready_o_dut;
RefModule  reference(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_ref),.ready_o(ready_o_ref));
TopModule  dut(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(result_o_dut),.ready_o(ready_o_dut));

task run_div(input [31:0] aa,bb,input ss,input integer cancel_edge,input drop_final);
 integer t,lat;
 begin
 start_i=1; annul_i=0; signed_div_i=ss; opdata1_i=aa; opdata2_i=bb; tick;
 lat=(bb==0)?2:34;
 for(t=1;t<=lat;t=t+1) begin
  annul_i=(t==cancel_edge);
  if(cancel_edge>0 && t>=cancel_edge) start_i=0;
  if(drop_final && t==lat) start_i=0;
  tick;
 end
 annul_i=0;
 repeat(3) tick;
 start_i=0; tick; tick;
 end
endtask

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(result_o_ref) === 1'bx) || (result_o_dut !== result_o_ref))) begin bad=1; if(errors<8) $display("t=%0t result_o: got=%h expected=%h",$time,result_o_dut,result_o_ref); end
if((1) && ((^(ready_o_ref) === 1'bx) || (ready_o_dut !== ready_o_ref))) begin bad=1; if(errors<8) $display("t=%0t ready_o: got=%h expected=%h",$time,ready_o_dut,ready_o_ref); end
if(bad) errors=errors+1; end endtask
task tick; begin #2; check; clk=1; #1; check; #2; clk=0; #1; check; end endtask
task reset_dut; begin rst=1; #2; clk=1; #1; check; #2; clk=0; #1; tick; rst=0; #1; check; end endtask
initial begin
rst=0; #1;  reset_dut;
for(i=0;i<2;i=i+1) for(j=0;j<12;j=j+1) for(k=0;k<12;k=k+1) begin
 run_div(edge32(j),edge32(k),i,0,0);
end
repeat(180) begin run_div(rnd(),rnd(),rnd(),0,0); end
for(i=1;i<=34;i=i+1) run_div(32'h87654321,17,1,i,0);
run_div(99,0,0,1,0); run_div(99,0,0,2,0);
run_div(100,7,0,0,1); run_div(100,0,0,0,1);
// Change live sign-control inputs on the specified correction edge.
start_i=1; signed_div_i=1; opdata1_i=100; opdata2_i=7; tick;
repeat(32) tick; opdata1_i=32'h80000000; tick;
opdata1_i=100; tick; repeat(3) tick; start_i=0; tick;
// A low start during calculation is ignored if it is high at completion.
start_i=1; signed_div_i=0; opdata1_i=32'hfedcba98; opdata2_i=31; tick;
repeat(6) tick; start_i=0; repeat(4) tick; start_i=1; repeat(24) tick;
repeat(2) tick; start_i=0; tick;
start_i=1; opdata1_i=32'hffffffff; opdata2_i=3; tick; repeat(9) tick;
reset_dut; start_i=0; repeat(40) tick;


#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
