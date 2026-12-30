`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg winc=0;
reg rinc=0;
reg [7:0] wdata=0;
wire wfull_r,wfull_d;
wire rempty_r,rempty_d;
wire [7:0] rdata_r,rdata_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_r),.rempty(rempty_r),.rdata(rdata_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_d),.rempty(rempty_d),.rdata(rdata_d));
always #5 clk=~clk;
reg rdata_seen=0;
always @(posedge clk or negedge rst_n) if(!rst_n) rdata_seen<=0; else if(rinc&&!rempty_r) rdata_seen<=1;
task check; begin samples=samples+1; if((wfull_r !== wfull_d) || (rempty_r !== rempty_d) || (rdata_seen && rdata_r !== rdata_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "not_self_contain__Prob004_synchronous_FIFO",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
winc=0;
rinc=0;
wdata=0;
for(k=0;k<700;k=k+1) begin @(negedge clk); #1;
winc=(k%100<70 && k%5!=0);
rinc=(k%100>=30 && k%4!=0);
wdata=$random;
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
