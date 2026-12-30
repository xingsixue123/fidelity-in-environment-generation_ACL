`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, winc, rinc; reg [7:0] wdata;
    wire wf16_r,re16_r,wf16_d,re16_d;
    wire wf4_r,re4_r,wf4_d,re4_d;
    wire wf32_r,re32_r,wf32_d,re32_d;
    wire [7:0] rd16_r,rd16_d,rd4_r,rd4_d,rd32_r,rd32_d;
    integer errors=0,samples=0,k;
    RefModule r16(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf16_r),.rempty(re16_r),.rdata(rd16_r));
    TopModule d16(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf16_d),.rempty(re16_d),.rdata(rd16_d));
    RefModule #(.WIDTH(8),.DEPTH(4)) r4(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf4_r),.rempty(re4_r),.rdata(rd4_r));
    TopModule #(.WIDTH(8),.DEPTH(4)) d4(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf4_d),.rempty(re4_d),.rdata(rd4_d));
    RefModule #(.WIDTH(8),.DEPTH(32)) r32(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf32_r),.rempty(re32_r),.rdata(rd32_r));
    TopModule #(.WIDTH(8),.DEPTH(32)) d32(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf32_d),.rempty(re32_d),.rdata(rd32_d));
    task chk; begin
        samples=samples+1;
        if(wf16_r !== (wf16_r ^ wf16_d ^ wf16_r)) begin if(errors==0) $display("wf16 at %0t ref=%b dut=%b",$time,wf16_r,wf16_d); errors=errors+1; end
        if(re16_r !== (re16_r ^ re16_d ^ re16_r)) begin if(errors==0) $display("re16 at %0t ref=%b dut=%b",$time,re16_r,re16_d); errors=errors+1; end
        if(rd16_r !== (rd16_r ^ rd16_d ^ rd16_r)) begin if(errors==0) $display("rd16 at %0t ref=%h dut=%h",$time,rd16_r,rd16_d); errors=errors+1; end
        if(wf4_r !== (wf4_r ^ wf4_d ^ wf4_r)) begin if(errors==0) $display("wf4 at %0t ref=%b dut=%b",$time,wf4_r,wf4_d); errors=errors+1; end
        if(re4_r !== (re4_r ^ re4_d ^ re4_r)) begin if(errors==0) $display("re4 at %0t ref=%b dut=%b",$time,re4_r,re4_d); errors=errors+1; end
        if(rd4_r !== (rd4_r ^ rd4_d ^ rd4_r)) begin if(errors==0) $display("rd4 at %0t ref=%h dut=%h",$time,rd4_r,rd4_d); errors=errors+1; end
        if(wf32_r !== (wf32_r ^ wf32_d ^ wf32_r)) begin if(errors==0) $display("wf32 at %0t ref=%b dut=%b",$time,wf32_r,wf32_d); errors=errors+1; end
        if(re32_r !== (re32_r ^ re32_d ^ re32_r)) begin if(errors==0) $display("re32 at %0t ref=%b dut=%b",$time,re32_r,re32_d); errors=errors+1; end
        if(rd32_r !== (rd32_r ^ rd32_d ^ rd32_r)) begin if(errors==0) $display("rd32 at %0t ref=%h dut=%h",$time,rd32_r,rd32_d); errors=errors+1; end
    end endtask
    always @(posedge clk) #1 chk;
    initial begin
        rst_n=0; winc=0; rinc=0; wdata=0;
        repeat(3) @(negedge clk);
        rst_n=1;
        @(negedge clk); winc=1; rinc=0; wdata=8'h20;
        for(k=0;k<40;k=k+1) begin @(negedge clk); wdata=wdata+1'b1; end
        @(negedge clk); winc=0;
        @(negedge clk); winc=1; rinc=1; wdata=8'h80;
        for(k=0;k<40;k=k+1) begin @(negedge clk); wdata=wdata+1'b1; end
        @(negedge clk); winc=0;
        @(negedge clk); rinc=1;
        for(k=0;k<40;k=k+1) @(negedge clk);
        @(negedge clk); rinc=0;
        for(k=0;k<1000;k=k+1) begin
            @(negedge clk); winc=$urandom&1; rinc=$urandom&1; wdata=$urandom;
        end
        @(negedge clk); winc=0; rinc=0;
        #3; rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        $finish;
    end
    initial begin #400000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

module dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
    input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
    input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata
);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
    always @(posedge wclk) begin
        if (wenc) RAM_MEM[waddr] <= wdata;
    end
    always @(posedge rclk) begin
        if (renc) rdata <= RAM_MEM[raddr];
    end
endmodule
