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
reg [2-1:0] d0=0;
reg [2-1:0] d1=0;
reg [2-1:0] d2=0;
reg [2-1:0] d3=0;
reg [2-1:0] sel=0;
wire [2-1:0] mux_out_ref, mux_out_dut;
RefModule  reference(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_ref));
TopModule  dut(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(mux_out_ref) === 1'bx) || (mux_out_dut !== mux_out_ref))) begin bad=1; if(errors<8) $display("t=%0t mux_out: got=%h expected=%h",$time,mux_out_dut,mux_out_ref); end
if(bad) errors=errors+1; end endtask
task sample; begin #2; check; end endtask
initial begin
#1; d0='1; d1='1; d2='1; d3='1; sel='1; #1; d0=0; d1=0; d2=0; d3=0; sel=0; #1; 
for(i=0;i<1024;i=i+1) begin {d0,d1,d2,d3,sel}=i; sample; end

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
