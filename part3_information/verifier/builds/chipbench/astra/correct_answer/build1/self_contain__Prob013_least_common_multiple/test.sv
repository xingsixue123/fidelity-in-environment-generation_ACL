`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst_n=0;
reg [7:0] A=0;
reg [7:0] B=0;
reg vld_in=0;
wire [15:0] lcm_out_ref,lcm_out_dut;
wire [7:0] mcd_out_ref,mcd_out_dut;
wire vld_out_ref,vld_out_dut;
RefModule oracle(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_ref),.mcd_out(mcd_out_ref),.vld_out(vld_out_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_dut),.mcd_out(mcd_out_dut),.vld_out(vld_out_dut));
reg watching=0,seen_ref=0,seen_dut=0;reg prev_valid=0;integer age=0;
 reg [15:0] captured_lcm;reg [7:0] captured_gcd;
 task transact;begin
 watching=1;seen_ref=0;seen_dut=0;age=0;vld_in=1;tick;vld_in=0;
 while((!seen_ref||!seen_dut)&&age<1024)begin tick;end
 if(!seen_dut||!seen_ref)begin errors=errors+1;$display("Missing GCD/LCM completion");end
 else if({captured_lcm,captured_gcd}!=={lcm_out_ref,mcd_out_ref})begin errors=errors+1;$display("GCD/LCM result mismatch");end
 watching=0;repeat(3)tick;
 end endtask
 always @(posedge clk)begin #0.5;if(!rst_n)begin prev_valid=0;end else begin
 if(watching)age=age+1;
 if(vld_out_dut===1'b1)begin
 if(prev_valid || !watching || seen_dut || age<3)errors=errors+1;
 captured_lcm=lcm_out_dut;captured_gcd=mcd_out_dut;seen_dut=1;end
 if(vld_out_ref)seen_ref=1;
 prev_valid=(vld_out_dut===1'b1);end end
task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if(vld_out_dut!==1'b0&&vld_out_dut!==1'b1)bad=1;
 if(!rst_n && {lcm_out_dut,mcd_out_dut,vld_out_dut}!==0)bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{lcm_out_ref,mcd_out_ref,vld_out_ref},{lcm_out_dut,mcd_out_dut,vld_out_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst_n=0;#1;checking=1;check;tick;tick;#2;rst_n=1;#1;check;end endtask
 task pulse_reset;begin #2;rst_n=0;#1;check;rst_n=1;#1;check;end endtask
initial begin
rst_n=1;#1;reset_all;
for(i=0;i<280;i=i+1)begin
 case(i%8)0:begin A=255;B=1;end 1:begin A=i%255+1;B=A;end 2:begin A=0;B=i;end
 3:begin A=i;B=0;end 4:begin A=255;B=254;end default:begin A=rng()%256;B=rng()%256;end endcase
 transact; if(i%37==0)pulse_reset;end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
