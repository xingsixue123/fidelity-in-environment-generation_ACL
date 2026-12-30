`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
    reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
    always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
    always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
module tb;localparam WIDTH=8,DEPTH=4;logic clk=0;always #5 clk=~clk;logic rst_n,winc,rinc;logic [WIDTH-1:0] wdata;wire wfull,rempty,rwfull,rrempty;wire [WIDTH-1:0] rdata,rrdata;logic check_rdata=0;integer errors=0,samples=0,i;
    RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) refm(.*,.wfull(rwfull),.rempty(rrempty),.rdata(rrdata));TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) dut(.*);
    initial begin rst_n=0;winc=0;rinc=0;wdata=0;#2;@(negedge clk);rst_n=1;
        for(i=0;i<6;i=i+1)begin @(negedge clk);winc=1;wdata=i+8'h40;rinc=0;end
        for(i=0;i<6;i=i+1)begin @(negedge clk);winc=0;rinc=1;end
        repeat(1000)begin @(negedge clk);winc=$urandom;rinc=$urandom;wdata=$urandom;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin if(rinc&&!rrempty)check_rdata=1;#1;samples=samples+1;if(({wfull,rempty}!=={rwfull,rrempty})||(check_rdata&&rdata!==rrdata))errors=errors+1;end
    always @(negedge rst_n)check_rdata=0;
    always @(negedge rst_n)begin #1;samples=samples+1;if(({wfull,rempty}!=={rwfull,rrempty})||(check_rdata&&rdata!==rrdata))errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
