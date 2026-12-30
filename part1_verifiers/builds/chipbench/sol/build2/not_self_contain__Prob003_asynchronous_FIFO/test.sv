`timescale 1ns/1ps
module tb;
reg wclk=0; always #5 wclk=~wclk;
reg rclk=0; always #7 rclk=~rclk;
reg wrstn=0;
reg rrstn=0;
reg winc=0;
reg rinc=0;
reg [7:0] wdata=0;
wire wfull_r,wfull_c;
wire rempty_r,rempty_c;
wire [7:0] rdata_r,rdata_c;
integer errors=0,samples=0;
RefModule r(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_r),.rempty(rempty_r),.rdata(rdata_r));
TopModule dut(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_c),.rempty(rempty_c),.rdata(rdata_c));
task check;begin samples=samples+1;if((wfull_r !== wfull_c) || (rempty_r !== rempty_c) || (rdata_r !== rdata_c)) errors=errors+1;end endtask
always @(posedge wclk) begin #1; if(testing) check();end
always @(negedge wclk) begin #1; if(testing) check();end
always @(posedge rclk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge wclk);
wrstn=1;
rrstn=1;
testing=1;
for(i=0;i<800;i=i+1) begin
@(negedge wclk);
winc=$urandom;
rinc=$urandom;
wdata=$urandom;
winc=(i%64)<22; rinc=(i%64)>=20;
if(i==400) begin wrstn=0;rrstn=0;#1;check();#1;wrstn=1;rrstn=1; end
end
repeat(3) @(negedge wclk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule
