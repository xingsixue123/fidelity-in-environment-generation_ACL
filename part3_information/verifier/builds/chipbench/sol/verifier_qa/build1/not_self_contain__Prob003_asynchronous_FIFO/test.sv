`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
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
RefModule u_ref(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule u_dut(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(wfull_ref !== 1'bx && wfull_ref !== wfull_dut) bad=1;
if(1) if(rempty_ref !== 1'bx && rempty_ref !== rempty_dut) bad=1;
if(1) for(j=0;j<8;j=j+1) if(rdata_ref[j] !== 1'bx && rdata_ref[j] !== rdata_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #3 wclk=1;#1;check;#2 wclk=0;#1;check;#3 rclk=1;#1;check;#2 rclk=0;#1;check;end endtask
initial begin
wclk=0;
rclk=0;
wrstn=0;
rrstn=0;
winc=0;
rinc=0;
wdata=0;
step;step;
wrstn=1;
rrstn=1;
#1;check;
winc=1;rinc=0;repeat(25) begin wdata=$urandom;step;end winc=0;rinc=1;repeat(27) step;
repeat(400) begin
winc=$urandom;
rinc=$urandom;
wdata=$urandom;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
