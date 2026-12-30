`timescale 1ns/1ps
module tb;
wire f0,f1,f2; wire [31:0] e0,e1,e2,s0,s1,s2;
Tb_FifoCase #(8,16) c0(f0,e0,s0);
Tb_FifoCase #(13,8) c1(f1,e1,s1);
Tb_FifoCase #(5,4) c2(f2,e2,s2);
reg done=0;
initial begin wait(f0 && f1 && f2); #2; done=1; $finish; end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", e0+e1+e2+(!done),s0+s1+s2);
endmodule
module Tb_FifoCase #(parameter WIDTH=8,DEPTH=16)(output reg finished=0, output integer errors=0,output integer samples=0);
reg wclk=0,rclk=0,wrstn=0,rrstn=0;
always #5 wclk=~wclk;
initial begin #1; forever #7 rclk=~rclk; end

reg winc=0,rinc=0; reg [WIDTH-1:0] wdata=0;
wire wfull_ref,rempty_ref,wfull_dut,rempty_dut;
wire [WIDTH-1:0] rdata_ref,rdata_dut;
RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) reference (.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) candidate (.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
reg enabled=0, seen_read=0;
reg [31:0] rng=32'h716251ab+WIDTH;
integer i,j;
function [31:0] rnd(input dummy);
begin rng=rng^(rng<<13);rng=rng^(rng>>17);rng=rng^(rng<<5);rnd=rng;end endfunction
always @(posedge rclk or negedge rrstn)
 if(!rrstn) seen_read<=0; else if(rinc && !rempty_ref) seen_read<=1;
task check;
begin if(enabled) begin
 samples=samples+1;
 if({wfull_ref,rempty_ref}!=={wfull_dut,rempty_dut} || (seen_read && rrstn && rdata_ref!==rdata_dut)) begin
  errors=errors+1;
  if(errors<6) $display("FIFO WIDTH=%0d DEPTH=%0d mismatch at %0t flags ref=%b%b dut=%b%b",WIDTH,DEPTH,$time,wfull_ref,rempty_ref,wfull_dut,rempty_dut);
 end
end end endtask
always @(posedge wclk or negedge wclk or posedge rclk or negedge rclk) begin #1; check(); end
task step; begin @(negedge wclk); #1; end endtask
initial begin
wrstn=0; rrstn=0; repeat(4) step(); enabled=1; check(); wrstn=1; repeat(3) step(); rrstn=1; repeat(4) step();
// Empty underflow, exact fill, overflow, exact drain, and wraparound.
rinc=1; repeat(DEPTH+5) step(); rinc=0;
for(j=0;j<6;j=j+1) begin
 winc=1; for(i=0;i<DEPTH+8;i=i+1) begin wdata=rnd(0); step(); end
 winc=0; repeat(7) step(); rinc=1; repeat(DEPTH*2+12) step(); rinc=0; repeat(8) step();
end
// Both operations at empty and at full, with repeated pointer wraps.
winc=1; rinc=1; for(i=0;i<300;i=i+1) begin wdata=rnd(0); step(); end
rinc=0; repeat(DEPTH+8) step(); rinc=1; repeat(DEPTH*3) step();
for(i=0;i<1800;i=i+1) begin
 winc=(rnd(0)%4!=0); rinc=(rnd(0)%4!=0); wdata=rnd(0); step();
end
winc=0; rinc=0;
wrstn=0; rrstn=0; #1; check(); repeat(3) step(); rrstn=1; repeat(2) step(); wrstn=1;
winc=1; for(i=0;i<DEPTH+8;i=i+1) begin wdata=rnd(0); step(); end
winc=0; repeat(8) step(); rinc=1; repeat(DEPTH*2+12) step(); rinc=0; repeat(5) step();
finished=1;
end
endmodule

// This module is supplied by the prompt and belongs to the test environment.
module dual_port_RAM #(parameter DEPTH=16, parameter WIDTH=8)(
 input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr,
 input [WIDTH-1:0] wdata, input rclk, input renc,
 input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule
