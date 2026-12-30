`timescale 1ns/1ps
module tb;
parameter WIDTH=8, DEPTH=16;
reg  wclk;
reg  rclk;
reg  wrstn;
reg  rrstn;
reg  winc;
reg  rinc;
reg [WIDTH-1:0] wdata;
wire  wfull_ref, wfull_dut;
wire  rempty_ref, rempty_dut;
wire [WIDTH-1:0] rdata_ref, rdata_dut;
initial begin wclk=0; forever #5 wclk=~wclk; end
initial begin rclk=0; #2; forever #7 rclk=~rclk; end
RefModule ref_i(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule dut_i(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
wire wfull_ref_small,wfull_dut_small,rempty_ref_small,rempty_dut_small; wire [4:0] rdata_ref_small,rdata_dut_small;
RefModule #(.WIDTH(5),.DEPTH(8)) ref_small(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata[4:0]),.wfull(wfull_ref_small),.rempty(rempty_ref_small),.rdata(rdata_ref_small));
TopModule #(.WIDTH(5),.DEPTH(8)) dut_small(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata[4:0]),.wfull(wfull_dut_small),.rempty(rempty_dut_small),.rdata(rdata_dut_small));
reg rdata_seen=0, rdata_seen_small=0;
 always @(negedge rrstn) begin rdata_seen=0; rdata_seen_small=0; end
 always @(posedge rclk) if (rrstn && rinc) begin
   if (!rempty_ref) rdata_seen=1;
   if (!rempty_ref_small) rdata_seen_small=1;
 end
 integer errors=0,samples=0;
task check; begin samples=samples+1;
if (wfull_dut !== wfull_ref) begin errors=errors+1; if (errors<8) $display("Mismatch wfull at %0t: ref=%h dut=%h",$time,wfull_ref,wfull_dut); end
if (rempty_dut !== rempty_ref) begin errors=errors+1; if (errors<8) $display("Mismatch rempty at %0t: ref=%h dut=%h",$time,rempty_ref,rempty_dut); end
if (rdata_seen && rdata_dut !== rdata_ref) begin errors=errors+1; if (errors<8) $display("Mismatch rdata at %0t: ref=%h dut=%h",$time,rdata_ref,rdata_dut); end
if (wfull_dut_small !== wfull_ref_small) begin errors=errors+1; if(errors<8) $display("Mismatch small wfull at %0t",$time); end
if (rempty_dut_small !== rempty_ref_small) begin errors=errors+1; if(errors<8) $display("Mismatch small rempty at %0t",$time); end
if (rdata_seen_small && rdata_dut_small !== rdata_ref_small) begin errors=errors+1; if(errors<8) $display("Mismatch small rdata at %0t",$time); end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
always @(posedge rclk) begin #1; check(); end
initial begin #200000; $display("TIMEOUT"); $finish; end
integer k; initial begin
winc=0;
rinc=0;
wdata=0;
wrstn=1;
rrstn=1;
#1;
wrstn=0;
rrstn=0;
#1; check();
repeat(3) @(posedge wclk); #1; check();
@(negedge wclk);
wrstn=1;
rrstn=1;
for(k=0;k<600;k=k+1) begin
@(negedge wclk);
winc=(k%100<65);
rinc=(k%100>=35);
wdata=$urandom;
#1; check();
if (k==300) begin wrstn=0;rrstn=0; #1; check(); end
if (k==301) begin wrstn=1;rrstn=1; end
@(posedge wclk); #1; check();
#3; check();
end $finish; end
endmodule

module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(
 input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
 input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
 always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
 always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule

