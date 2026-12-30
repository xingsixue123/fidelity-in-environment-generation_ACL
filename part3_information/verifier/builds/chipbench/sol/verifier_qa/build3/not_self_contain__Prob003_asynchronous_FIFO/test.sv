`timescale 1ns/1ps
module tb;
logic wclk;
logic rclk;
logic wrstn;
logic rrstn;
logic winc;
logic rinc;
logic [7:0] wdata;
logic wfull_ref;
logic rempty_ref;
logic [7:0] rdata_ref;
logic wfull_dut;
logic rempty_dut;
logic [7:0] rdata_dut;
initial wclk=0; always #5 wclk=~wclk;
initial rclk=0; always #7 rclk=~rclk;
RefModule good(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule dut(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(wfull_ref !== 1'bx && wfull_ref !== wfull_dut) bad=1;
if(rempty_ref !== 1'bx && rempty_ref !== rempty_dut) bad=1;
for(int k=0;k<8;k=k+1) if(rdata_ref[k] !== 1'bx && rdata_ref[k] !== rdata_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge wclk or negedge wclk) begin #1; sample(); end
always @(posedge rclk or negedge rclk) begin #1; sample(); end
initial begin
wrstn=0; rrstn=0;
winc=0; rinc=0; wdata=0;
for(integer i=0;i<800;i=i+1) begin
  @(negedge wclk);
  winc=$urandom;
rinc=$urandom;
wdata=$urandom;
  wrstn=(i<2 || (i>=400 && i<402)) ? 0 : 1;
rrstn=(i<2 || (i>=400 && i<402)) ? 0 : 1;
  
if(i<25) begin winc=1;rinc=0;end else if(i<50) begin winc=0;rinc=1;end
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
