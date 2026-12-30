`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg wclk;
reg rclk;
reg wrstn;
reg rrstn;
reg winc;
reg rinc;
reg [7:0] wdata;
wire wfull_ref, wfull_dut;
wire rempty_ref, rempty_dut;
wire [7:0] rdata_ref, rdata_dut;
initial wclk=0; always #5 wclk=~wclk;
initial rclk=0; always #7 rclk=~rclk;
RefModule good(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule dut(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
task check; begin samples=samples+1;
if (wfull_ref!==1'bx && wfull_ref !== wfull_dut) errors=errors+1;
if (rempty_ref!==1'bx && rempty_ref !== rempty_dut) errors=errors+1;
for(j=0;j<8;j=j+1) if(rdata_ref[j]!==1'bx && rdata_ref[j]!==rdata_dut[j]) errors=errors+1;
end endtask
initial begin
wrstn=0;
rrstn=0;
winc=0;
rinc=0;
wdata=0;
#1; check; repeat(3) @(negedge wclk);
wrstn=1;
rrstn=1;
for(i=0;i<1000;i=i+1) begin
@(negedge wclk);
winc=i<80?1:i<160?0:($urandom%2);
rinc=i<80?0:i<160?1:($urandom%2);
wdata=$urandom;
#1; check; @(posedge wclk); #1; check;
if(i==500) begin
wrstn=0;
rrstn=0;
#1;check;
wrstn=1;
rrstn=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
