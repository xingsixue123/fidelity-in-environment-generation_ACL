`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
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
initial wclk=0;
always #5 wclk=~wclk;
initial rclk=0;
always #7 rclk=~rclk;
RefModule u_ref (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
TopModule u_dut (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));
task check; begin
samples=samples+1;
if ((wfull_dut !== wfull_ref) || (rempty_dut !== rempty_ref) || (rdata_dut !== rdata_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
wrstn = 1'b1;
rrstn = 1'b1;
winc=0;
rinc=0;
wdata=0;
#2;
wrstn = 1'b0;
rrstn = 1'b0;
repeat (4) @(negedge wclk);
#1; check();
wrstn = 1'b1;
rrstn = 1'b1;
for(i=0;i<260;i=i+1) begin
@(negedge wclk);
winc=(i%3!=0);
rinc=(i%4!=0);
wdata=$urandom;
#1; check();
@(posedge wclk);
#2; check();
if (i==130) begin
wrstn = 1'b0;
rrstn = 1'b0;
#1; check();
@(posedge wclk); #2; check();
wrstn = 1'b1;
rrstn = 1'b1;
end
end
#10; $finish;
end
endmodule
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule

