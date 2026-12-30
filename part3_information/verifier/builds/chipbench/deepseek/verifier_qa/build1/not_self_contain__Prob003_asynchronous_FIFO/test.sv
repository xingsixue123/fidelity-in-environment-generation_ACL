`timescale 1ns/1ps
module tb;
    reg wclk=0, rclk=0;
    always #5 wclk=~wclk;
    always #7 rclk=~rclk;
    reg wrstn, rrstn, winc, rinc; reg [7:0] wdata;
    wire wfr, red_r, rdr, wfd, red_d, rdd;
    wire [7:0] rdr_bus, rdd_bus;
    integer errors=0,samples=0,k;
    reg run;
    RefModule r(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfr),.rempty(red_r),.rdata(rdr_bus));
    TopModule d(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfd),.rempty(red_d),.rdata(rdd_bus));
    task chk; begin
        samples=samples+1;
        if(wfr !== (wfr ^ wfd ^ wfr)) begin if(errors==0) $display("wfull mismatch at %0t ref=%b dut=%b",$time,wfr,wfd); errors=errors+1; end
        if(red_r !== (red_r ^ red_d ^ red_r)) begin if(errors==0) $display("rempty mismatch at %0t ref=%b dut=%b",$time,red_r,red_d); errors=errors+1; end
        if(rdr_bus !== (rdr_bus ^ rdd_bus ^ rdr_bus)) begin if(errors==0) $display("rdata mismatch at %0t ref=%h dut=%h",$time,rdr_bus,rdd_bus); errors=errors+1; end
    end endtask
    always @(posedge wclk) #1 chk;
    always @(posedge rclk) #1 chk;
    initial begin
        run=0; wrstn=0; rrstn=0; winc=0; rinc=0; wdata=0;
        repeat(4) @(negedge wclk);
        repeat(4) @(negedge rclk);
        wrstn=1; rrstn=1;
        @(negedge wclk); winc=1; rinc=0; wdata=8'h10;
        for(k=0;k<20;k=k+1) begin @(negedge wclk); wdata=wdata+1'b1; end
        @(negedge wclk); winc=0;
        @(negedge rclk); rinc=1;
        for(k=0;k<24;k=k+1) @(negedge rclk);
        @(negedge rclk); rinc=0;
        run=1;
        repeat(1500) @(negedge wclk);
        run=0;
        @(negedge wclk); winc=0;
        @(negedge rclk); rinc=0;
        repeat(4) @(negedge wclk);
        #3; wrstn=0; rrstn=0; #1; chk;
        @(posedge wclk); #1; chk;
        $finish;
    end
    always @(negedge wclk) if(run) begin winc <= ($urandom%4)!=0; wdata <= $urandom; end
    always @(negedge rclk) if(run) rinc <= ($urandom%4)!=0;
    initial begin #500000; $display("TIMEOUT"); $finish; end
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
