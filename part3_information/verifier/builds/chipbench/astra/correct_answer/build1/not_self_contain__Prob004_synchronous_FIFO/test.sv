`timescale 1ns/1ps
module tb;wire [2:0] done;wire [31:0] e0,e1,e2,n0,n1,n2;
 Ref_FIFO_case #(.WIDTH(8),.DEPTH(16)) c0(done[0],e0,n0);
 Ref_FIFO_case #(.WIDTH(13),.DEPTH(5)) c1(done[1],e1,n1);
 Ref_FIFO_case #(.WIDTH(3),.DEPTH(4)) c2(done[2],e2,n2);
 initial begin wait(&done);#2;$finish;end
 final $display("Mismatches: %0d in %0d samples",e0+e1+e2,n0+n1+n2);
 initial begin #2000000;$display("TIMEOUT");$finish;end
 endmodule
module Ref_FIFO_case #(parameter WIDTH=8,DEPTH=16)(output reg done,output reg [31:0] errors,samples);
reg clk=0,rst_n=1;
reg winc=0,rinc=0;reg [WIDTH-1:0] wdata=0;
 wire wfull_ref,wfull_dut,rempty_ref,rempty_dut;wire [WIDTH-1:0] rdata_ref,rdata_dut;reg known=0,enabled=0;
 integer i,j;reg [31:0] random_state=32'h8bcdef03+WIDTH+DEPTH;
 function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
 task check;reg bad;begin if(enabled)begin samples=samples+1;bad=0;
 if({wfull_dut,rempty_dut}!=={wfull_ref,rempty_ref})bad=1;
 if(known&&rdata_dut!==rdata_ref)bad=1;
 if(bad)begin errors=errors+1;if(errors<=5)$display("FIFO %0dx%0d mismatch at %0t flags=%b/%b read=%h/%h",WIDTH,DEPTH,$time,{wfull_dut,rempty_dut},{wfull_ref,rempty_ref},rdata_dut,rdata_ref);end
 end end endtask
RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) ref_inst(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) dut_inst(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
always @(posedge clk or negedge rst_n)if(!rst_n)known<=0;else if(rinc&&!rempty_ref)known<=1;
 task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin winc=0;rinc=0;#2;rst_n=0;#1;known=0;enabled=1;check;tick;tick;#2;rst_n=1;#1;check;end endtask
 task pulse_reset;begin winc=0;rinc=0;#2;rst_n=0;#1;check;rst_n=1;#1;check;end endtask
 initial begin done=0;errors=0;samples=0;#1;reset_all;
 rinc=1;repeat(5)tick;rinc=0;winc=1;for(i=0;i<DEPTH+4;i=i+1)begin wdata=rng();tick;end
 rinc=1;repeat(DEPTH*3)begin wdata=rng();tick;end
 winc=0;repeat(DEPTH+4)tick;
 for(j=0;j<12;j=j+1)begin rinc=0;winc=1;repeat(DEPTH+2)begin wdata=rng();tick;end
 winc=0;rinc=1;repeat(DEPTH+2)tick;end
 for(i=0;i<2500;i=i+1)begin winc=rng();rinc=rng();wdata=rng();tick;if(i%397==0)pulse_reset;end
 winc=0;rinc=1;repeat(DEPTH+5)tick;done=1;end
endmodule
// The helper explicitly promised to candidates by both FIFO specifications.
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
 always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
 always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
