`timescale 1ns/1ps
module Ref_AF_case #(parameter WIDTH=8,DEPTH=16,WH=5,RH=7)(output reg done=0);
reg wclk=0,rclk=0,wrstn=1,rrstn=1,winc=0,rinc=0;
reg [WIDTH-1:0] wdata=0;
wire wfull_ref,rempty_ref,wfull_dut,rempty_dut;
wire [WIDTH-1:0] rdata_ref,rdata_dut;
RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) oracle(wclk,rclk,wrstn,rrstn,winc,rinc,wdata,wfull_ref,rempty_ref,rdata_ref);
TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) dut(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
always #(WH)wclk=~wclk;
initial begin #0.3;forever #(RH)rclk=~rclk;end
integer errors=0,samples=0,mode=0,i,wcycle=0,rcycle=0;
reg [31:0] wrng=32'hadd123,rrng=32'h456fed;
bit checking=0,known=0;
always @(posedge rclk or negedge rrstn)if(!rrstn)known<=0;else if(rinc && !rempty_ref)known<=1;
always @(negedge wclk)begin
wrng=wrng^(wrng<<13);wrng=wrng^(wrng>>17);wrng=wrng^(wrng<<5);
wcycle=wcycle+1;wdata=wrng;
case(mode)1:winc=1;2:winc=0;3:winc=wrng[0];4:winc=1;default:winc=0;endcase
end
always @(negedge rclk)begin
rrng=rrng^(rrng<<13);rrng=rrng^(rrng>>17);rrng=rrng^(rrng<<5);
rcycle=rcycle+1;
case(mode)1:rinc=0;2:rinc=1;3:rinc=rrng[0];4:rinc=1;default:rinc=0;endcase
end
task check;reg bad;begin if(checking)begin samples=samples+1;bad=0;
if(wfull_ref!==wfull_dut || rempty_ref!==rempty_dut)bad=1;
if(known && rdata_ref!==rdata_dut)bad=1;
if(bad)begin errors=errors+1;if(errors<5)$display("Async FIFO mismatch W=%d D=%d t=%t",WIDTH,DEPTH,$time);end
end end endtask
always @(wclk or rclk)begin #0.1;check();end
task reset_both;begin
mode=0;winc=0;rinc=0;#1.1;wrstn=0;rrstn=0;#0.1;checking=1;check();
repeat(3)@(negedge wclk);#1.1;wrstn=1;
repeat(2)@(negedge rclk);#1.1;rrstn=1;
repeat(5)@(negedge wclk);
end endtask
initial begin
reset_both();
for(i=0;i<6;i=i+1)begin
mode=1;repeat(DEPTH+8)@(negedge wclk);
mode=0;repeat(5)@(negedge rclk);
mode=2;repeat(DEPTH+8)@(negedge rclk);
mode=0;repeat(5)@(negedge wclk);
end
mode=4;repeat(500)@(negedge wclk);
mode=3;repeat(1500)@(negedge wclk);
reset_both();mode=3;repeat(800)@(negedge wclk);
mode=2;repeat(DEPTH+12)@(negedge rclk);mode=0;#2;done=1;
end
endmodule
module tb;
wire d0,d1,d2;
Ref_AF_case c0(d0);
Ref_AF_case #(.WIDTH(5),.DEPTH(4),.WH(7),.RH(3)) c1(d1);
Ref_AF_case #(.WIDTH(13),.DEPTH(32),.WH(3),.RH(11)) c2(d2);
initial begin wait(d0 && d1 && d2);#1;$finish;end
initial begin #2000000;$display("TIMEOUT");$finish;end
final begin
if(!(d0 && d1 && d2))$display("TIMEOUT: unfinished asynchronous FIFO tests");
$display("Mismatches: %0d in %0d samples",c0.errors+c1.errors+c2.errors,c0.samples+c1.samples+c2.samples);end
endmodule

// The prompt promises this unreset, registered-read RAM to submitted designs.
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(
input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
