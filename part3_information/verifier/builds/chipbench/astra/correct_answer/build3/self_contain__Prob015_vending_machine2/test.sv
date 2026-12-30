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
reg d1=0;
reg d2=0;
reg sel=0;
wire out1_ref, out1_dut;
wire out2_ref, out2_dut;
wire out3_ref, out3_dut;
RefModule  reference(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_ref),.out2(out2_ref),.out3(out3_ref));
TopModule  dut(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_dut),.out2(out2_dut),.out3(out3_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(out1_ref) === 1'bx) || (out1_dut !== out1_ref))) begin bad=1; if(errors<8) $display("t=%0t out1: got=%h expected=%h",$time,out1_dut,out1_ref); end
if((1) && ((^(out2_ref) === 1'bx) || (out2_dut !== out2_ref))) begin bad=1; if(errors<8) $display("t=%0t out2: got=%h expected=%h",$time,out2_dut,out2_ref); end
if((1) && ((^(out3_ref) === 1'bx) || (out3_dut !== out3_ref))) begin bad=1; if(errors<8) $display("t=%0t out3: got=%h expected=%h",$time,out3_dut,out3_ref); end
if(bad) errors=errors+1; end endtask
task tick; begin #2; check; clk=1; #1; check; #2; clk=0; #1; check; end endtask
task reset_dut; begin rst=0; #1; check; tick; rst=1; #1; check; end endtask
task pulse_reset; begin rst=0; #1; check; rst=1; #1; check; end endtask
initial begin
rst=1; #1;  reset_dut;
for(i=0;i<2;i=i+1) begin
 sel=i; d1=1; d2=0; repeat(30) tick; d1=0; d2=1; repeat(30) tick;
 d1=1; repeat(25) tick; d1=0; d2=0; repeat(10) tick;
end
repeat(3000) begin {d1,d2,sel}=rnd(); tick; end
reset_dut; repeat(10) tick;
reset_dut; sel=0; d1=1; d2=0; tick; pulse_reset;
d1=0; d2=1; tick; repeat(5) tick;

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
