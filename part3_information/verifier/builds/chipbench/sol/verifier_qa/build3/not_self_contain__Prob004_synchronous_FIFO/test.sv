`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic winc;
logic rinc;
logic [7:0] wdata;
logic wfull_ref;
logic rempty_ref;
logic [7:0] rdata_ref;
logic wfull_dut;
logic rempty_dut;
logic [7:0] rdata_dut;
initial clk=0; always #5 clk=~clk;
logic wfull_ref4;
logic rempty_ref4;
logic [7:0] rdata_ref4;
logic wfull_dut4;
logic rempty_dut4;
logic [7:0] rdata_dut4;
logic wfull_ref32;
logic rempty_ref32;
logic [7:0] rdata_ref32;
logic wfull_dut32;
logic rempty_dut32;
logic [7:0] rdata_dut32;
RefModule good(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
RefModule #(.WIDTH(8),.DEPTH(4)) good4(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref4),.rempty(rempty_ref4),.rdata(rdata_ref4));
TopModule #(.WIDTH(8),.DEPTH(4)) dut4(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut4),.rempty(rempty_dut4),.rdata(rdata_dut4));
RefModule #(.WIDTH(8),.DEPTH(32)) good32(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref32),.rempty(rempty_ref32),.rdata(rdata_ref32));
TopModule #(.WIDTH(8),.DEPTH(32)) dut32(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut32),.rempty(rempty_dut32),.rdata(rdata_dut32));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(wfull_ref !== 1'bx && wfull_ref !== wfull_dut) bad=1;
if(rempty_ref !== 1'bx && rempty_ref !== rempty_dut) bad=1;
for(int k=0;k<8;k=k+1) if(rdata_ref[k] !== 1'bx && rdata_ref[k] !== rdata_dut[k]) bad=1;
if(wfull_ref4 !== 1'bx && wfull_ref4 !== wfull_dut4) bad=1;
if(rempty_ref4 !== 1'bx && rempty_ref4 !== rempty_dut4) bad=1;
for(int k=0;k<8;k=k+1) if(rdata_ref4[k] !== 1'bx && rdata_ref4[k] !== rdata_dut4[k]) bad=1;
if(wfull_ref32 !== 1'bx && wfull_ref32 !== wfull_dut32) bad=1;
if(rempty_ref32 !== 1'bx && rempty_ref32 !== rempty_dut32) bad=1;
for(int k=0;k<8;k=k+1) if(rdata_ref32[k] !== 1'bx && rdata_ref32[k] !== rdata_dut32[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
winc=0; rinc=0; wdata=0;
for(integer i=0;i<650;i=i+1) begin
  @(negedge clk);
  winc=$urandom;
rinc=$urandom;
wdata=$urandom;
  rst_n=(i<2 || (i>=325 && i<327)) ? 0 : 1;
  
if(i<40) begin winc=1;rinc=0;end else if(i==40)begin winc=1;rinc=1;end else if(i<80) begin winc=0;rinc=1;end else if(i==80)begin winc=1;rinc=1;end
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
