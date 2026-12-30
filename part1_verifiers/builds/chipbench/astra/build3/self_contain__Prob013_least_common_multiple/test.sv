`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg [7:0] A = '0;
reg [7:0] B = '0;
reg vld_in = '0;
wire [15:0] lcm_out_ref, lcm_out_dut;
wire [7:0] mcd_out_ref, mcd_out_dut;
wire vld_out_ref, vld_out_dut;
integer errors=0, samples=0;
integer i,j,k,t;
reg checking=0;
reg [31:0] random_state=32'h7139ac4d;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
RefModule  ref_model (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
TopModule  dut (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if(!rst_n && vld_out_dut !== 0) bad=1;
if(rst_n && !transaction_active && vld_out_dut !== 0) bad=1;
 samples=samples+1;
 if(bad) begin
 errors=errors+1;
 if(errors<=8) $display("Mismatch at %0t", $time);
 end
 end
 end
endtask
task tick;
 begin
 #4; check; clk=1; #1; check;
 #4; clk=0; #1; check;
 end
endtask

task reset_dut;
 begin
 rst_n=1; #1; rst_n=0; #1; checking=1; check;
 tick; tick; rst_n=1;
 end
endtask

reg transaction_active=0;
integer elapsed,gcd_expected,lcm_expected,u,v,swap;
reg got;
task transact(input [7:0] aa,input [7:0] bb);
begin
u=aa;v=bb;while(v!=0) begin swap=u%v;u=v;v=swap;end
gcd_expected=u;lcm_expected=(u==0)?0:aa*bb/u;
transaction_active=1;A=aa;B=bb;vld_in=1;tick;vld_in=0;got=0;
if(vld_out_dut !== 0) begin errors=errors+1;got=1;end
for(elapsed=1;elapsed<=600 && !got;elapsed=elapsed+1) begin
tick;
if(vld_out_dut===1) begin
got=1;samples=samples+1;
if(elapsed<2 || mcd_out_dut !== gcd_expected[7:0] || lcm_out_dut !== lcm_expected[15:0]) errors=errors+1;
end else if(vld_out_dut !== 0) begin errors=errors+1;got=1;end
end
if(!got) errors=errors+1;
tick;if(vld_out_dut !== 0) errors=errors+1;transaction_active=0;tick;
end
endtask
initial begin
 
 reset_dut;
 for(i=1;i<=32;i=i+1) for(j=1;j<=32;j=j+1) transact(i,j);
transact(255,1);transact(1,255);transact(255,254);transact(128,255);transact(255,255);
transact(0,0);transact(0,255);transact(255,0);transact(0,1);transact(1,0);
repeat(200) transact(1+rnd()%255,1+rnd()%255);
// Reset cancels an unfinished long reduction; next transaction is independent.
transaction_active=1;A=255;B=1;vld_in=1;tick;vld_in=0;reset_dut;transaction_active=0;transact(13,17);
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
