`timescale 1ns/1ps
module tb;wire [2:0] done;wire [31:0] e0,e1,e2,n0,n1,n2;
 Ref_FIFO_case #(.WIDTH(8),.DEPTH(16)) c0(done[0],e0,n0);
 Ref_FIFO_case #(.WIDTH(13),.DEPTH(8)) c1(done[1],e1,n1);
 Ref_FIFO_case #(.WIDTH(3),.DEPTH(4)) c2(done[2],e2,n2);
 initial begin wait(&done);#2;$finish;end
 final $display("Mismatches: %0d in %0d samples",e0+e1+e2,n0+n1+n2);
 initial begin #2000000;$display("TIMEOUT");$finish;end
 endmodule
module Ref_FIFO_case #(parameter WIDTH=8,DEPTH=16)(output reg done,output reg [31:0] errors,samples);
reg wclk=0,rclk=0;always #5 wclk=~wclk;initial begin #2;forever #7 rclk=~rclk;end
reg wrstn=1,rrstn=1;
reg winc=0,rinc=0;reg [WIDTH-1:0] wdata=0;
 wire wfull_ref,wfull_dut,rempty_ref,rempty_dut;wire [WIDTH-1:0] rdata_ref,rdata_dut;reg known=0,enabled=0;
 integer i,j;reg [31:0] random_state=32'h8bcdef03+WIDTH+DEPTH;
 function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
 task check;reg bad;begin if(enabled)begin samples=samples+1;bad=0;
 if({wfull_dut,rempty_dut}!=={wfull_ref,rempty_ref})bad=1;
 if(known&&rdata_dut!==rdata_ref)bad=1;
 if(bad)begin errors=errors+1;if(errors<=5)$display("FIFO %0dx%0d mismatch at %0t flags=%b/%b read=%h/%h",WIDTH,DEPTH,$time,{wfull_dut,rempty_dut},{wfull_ref,rempty_ref},rdata_dut,rdata_ref);end
 end end endtask
RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) ref_inst(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) dut_inst(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
always @(posedge rclk or negedge rrstn)if(!rrstn)known<=0;else if(rinc&&!rempty_ref)known<=1;
 always @(wclk or rclk)begin #1;check;end
 task reset_all;begin winc=0;rinc=0;#2;wrstn=0;rrstn=0;#1;known=0;enabled=1;check;
 repeat(4)@(negedge wclk);#1;wrstn=1;repeat(3)@(negedge rclk);#1;rrstn=1;end endtask
 task pulse_reset;begin winc=0;rinc=0;@(negedge wclk);#0.1;wrstn=0;rrstn=0;#0.1;check;wrstn=1;rrstn=1;#0.1;check;end endtask
 task writes(input integer n,input integer style);integer a;begin for(a=0;a<n;a=a+1)begin @(negedge wclk);#1;winc=style==0?0:(style==1?1:(rng()%4!=0));wdata=rng();end @(negedge wclk);#1;winc=0;end endtask
 task reads(input integer n,input integer style);integer a;begin for(a=0;a<n;a=a+1)begin @(negedge rclk);#1;rinc=style==0?0:(style==1?1:(rng()%4!=0));end @(negedge rclk);#1;rinc=0;end endtask
 initial begin done=0;errors=0;samples=0;#1;reset_all;
 reads(6,1);writes(DEPTH+6,1);reads(DEPTH+10,1);
 for(j=0;j<8;j=j+1)begin writes(DEPTH+3,1);reads(DEPTH+5,1);end
 fork writes(1700,2);reads(1200,2);join
 writes(DEPTH+3,1);pulse_reset;reads(10,1);
 fork writes(1400,2);reads(1000,2);join
 reads(DEPTH+12,1);#2;check;done=1;end
endmodule
// The helper explicitly promised to candidates by both FIFO specifications.
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
 always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
 always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
