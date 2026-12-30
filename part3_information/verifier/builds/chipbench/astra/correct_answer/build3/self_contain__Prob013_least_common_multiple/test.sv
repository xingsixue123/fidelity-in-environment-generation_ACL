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
reg rst_n=0;
reg [8-1:0] A=0;
reg [8-1:0] B=0;
reg vld_in=0;
wire [16-1:0] lcm_out_ref, lcm_out_dut;
wire [8-1:0] mcd_out_ref, mcd_out_dut;
wire vld_out_ref, vld_out_dut;
RefModule  reference(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_ref),.mcd_out(mcd_out_ref),.vld_out(vld_out_ref));
TopModule  dut(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_dut),.mcd_out(mcd_out_dut),.vld_out(vld_out_dut));

task run_gcd(input [7:0] aa,bb);
 integer watchdog;
 begin
 A=aa; B=bb; vld_in=1; tick; vld_in=0; watchdog=0;
 while(!vld_out_ref && watchdog<270) begin
  A=rnd(); B=rnd(); tick; watchdog=watchdog+1;
 end
 if(!vld_out_ref) begin errors=errors+1; $display("GCD reference failed to complete"); end
 tick;
 end
endtask

task check; reg bad; begin bad=0; samples=samples+1;
if((vld_out_ref) && ((^(lcm_out_ref) === 1'bx) || (lcm_out_dut !== lcm_out_ref))) begin bad=1; if(errors<8) $display("t=%0t lcm_out: got=%h expected=%h",$time,lcm_out_dut,lcm_out_ref); end
if((vld_out_ref) && ((^(mcd_out_ref) === 1'bx) || (mcd_out_dut !== mcd_out_ref))) begin bad=1; if(errors<8) $display("t=%0t mcd_out: got=%h expected=%h",$time,mcd_out_dut,mcd_out_ref); end
if((1) && ((^(vld_out_ref) === 1'bx) || (vld_out_dut !== vld_out_ref))) begin bad=1; if(errors<8) $display("t=%0t vld_out: got=%h expected=%h",$time,vld_out_dut,vld_out_ref); end
if(bad) errors=errors+1; end endtask
task tick; begin #2; check; clk=1; #1; check; #2; clk=0; #1; check; end endtask
task reset_dut; begin rst_n=0; #1; check; tick; rst_n=1; #1; check; end endtask
task pulse_reset; begin rst_n=0; #1; check; rst_n=1; #1; check; end endtask
initial begin
rst_n=1; #1;  reset_dut;
for(i=1;i<=24;i=i+1) for(j=1;j<=24;j=j+1) begin run_gcd(i,j); end
run_gcd(255,1); run_gcd(1,255); run_gcd(255,254); run_gcd(128,255); run_gcd(0,0); run_gcd(0,255); run_gcd(255,0);
 repeat(250) begin run_gcd(rnd()%256,rnd()%256); end
A=255; B=1; vld_in=1; tick; vld_in=0; repeat(7) tick; reset_dut; repeat(5) tick; run_gcd(12,18);

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
