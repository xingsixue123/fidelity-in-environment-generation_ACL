`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg wclk=0;
reg rclk=0;
reg wrstn=0;
reg rrstn=0;
reg winc=0;
reg rinc=0;
reg [7:0] wdata=0;
wire wfull_r,wfull_d;
wire rempty_r,rempty_d;
wire [7:0] rdata_r,rdata_d;
RefModule ref_inst(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_r),.rempty(rempty_r),.rdata(rdata_r));
TopModule dut_inst(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_d),.rempty(rempty_d),.rdata(rdata_d));
always #5 wclk=~wclk;
always #7 rclk=~rclk;
reg rdata_seen=0;
always @(posedge rclk or negedge rrstn) if(!rrstn) rdata_seen<=0; else if(rinc&&!rempty_r) rdata_seen<=1;
task check; begin samples=samples+1; if((wfull_r !== wfull_d) || (rempty_r !== rempty_d) || (rdata_seen && rdata_r !== rdata_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "not_self_contain__Prob003_asynchronous_FIFO",$time);end end endtask
initial wrstn=0;
initial rrstn=0;
integer k; initial begin
#2; check; #18;
wrstn=1;
rrstn=1;
winc=0;
rinc=0;
wdata=0;
for(k=0;k<700;k=k+1) begin @(negedge wclk); #1;
winc=(k%100<70 && k%5!=0);
rinc=(k%100>=30 && k%4!=0);
wdata=$random;
if(k%137==136) wrstn=0; else wrstn=1;
if(k%137==136) rrstn=0; else rrstn=1;
#2; check; @(posedge wclk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
