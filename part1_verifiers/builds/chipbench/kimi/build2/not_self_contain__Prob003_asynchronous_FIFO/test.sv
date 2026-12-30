`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
    reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
    always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
    always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
module tb;localparam WIDTH=8,DEPTH=4;logic wclk=0,rclk=0;always #5 wclk=~wclk;always #7 rclk=~rclk;logic wrstn,rrstn,winc,rinc;logic [WIDTH-1:0] wdata;wire wfull,rempty,rwfull,rrempty;wire [WIDTH-1:0] rdata,rrdata;logic check_rdata=0;integer errors=0,samples=0,i;
    RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) refm(.*,.wfull(rwfull),.rempty(rrempty),.rdata(rrdata));TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) dut(.*);
    initial begin wrstn=0;rrstn=0;winc=0;rinc=0;wdata=0;#3;@(negedge wclk);wrstn=1;@(negedge rclk);rrstn=1;
        for(i=0;i<8;i=i+1)begin @(negedge wclk);winc=1;wdata=8'h80+i;end @(negedge wclk);winc=0;
        repeat(3)@(negedge rclk);for(i=0;i<8;i=i+1)begin @(negedge rclk);rinc=1;end @(negedge rclk);rinc=0;
        repeat(1000)begin @(negedge wclk);winc=$urandom;wdata=$urandom;@(negedge rclk);rinc=$urandom;end
        #1 wrstn=0;rrstn=0;#2;@(negedge wclk);$finish;end
    always @(posedge rclk)if(rinc&&!rrempty)check_rdata=1;
    always @(negedge rrstn)check_rdata=0;
    always @(posedge wclk or posedge rclk)begin #1;samples=samples+1;if(({wfull,rempty}!=={rwfull,rrempty})||(check_rdata&&rdata!==rrdata))errors=errors+1;end
    always @(negedge wrstn or negedge rrstn)begin #1;samples=samples+1;if(({wfull,rempty}!=={rwfull,rrempty})||(check_rdata&&rdata!==rrdata))errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #50000;$display("TIMEOUT");$finish;end
endmodule
