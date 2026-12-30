`timescale 1ns/1ps
module tb;
 localparam WIDTH=8,DEPTH=4;reg wclk=0,rclk=0,wrstn,rrstn,winc,rinc;reg [WIDTH-1:0] wdata;
 wire wfull,rempty,rwfull,rrempty;wire [WIDTH-1:0] rdata,rrdata;integer errors=0,samples=0;
 always #5 wclk=~wclk;always #7 rclk=~rclk;
 RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) refd(wclk,rclk,wrstn,rrstn,winc,rinc,wdata,rwfull,rrempty,rrdata);
 TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) dut(wclk,rclk,wrstn,rrstn,winc,rinc,wdata,wfull,rempty,rdata);
 always @(posedge wclk or posedge rclk)begin #1;samples=samples+1;if({wfull,rempty,rdata}!=={rwfull,rrempty,rrdata})errors=errors+1;end
 always @(negedge wclk)begin winc<=($urandom%4!=0);wdata<=$urandom;end
 always @(negedge rclk)rinc<=($urandom%3!=0);
 initial begin wrstn=0;rrstn=0;winc=0;rinc=0;wdata=0;#37;wrstn=1;rrstn=1;#900;wrstn=0;rrstn=0;#20;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
