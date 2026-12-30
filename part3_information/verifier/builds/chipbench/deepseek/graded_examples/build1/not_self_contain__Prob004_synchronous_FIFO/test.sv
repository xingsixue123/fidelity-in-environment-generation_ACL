`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH=16, parameter WIDTH=8)(
    input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
    input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata
);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
    always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
    always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule

module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, winc, rinc;
    reg [7:0] wdata;
    wire wfull_r, rempty_r, wfull_d, rempty_d;
    wire [7:0] rdata_r, rdata_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),
        .wfull(wfull_r),.rempty(rempty_r),.rdata(rdata_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),
        .wfull(wfull_d),.rempty(rempty_d),.rdata(rdata_d));
    task check; begin
        samples=samples+1;
        if({wfull_d,rempty_d,rdata_d}!=={wfull_r,rempty_r,rdata_r}) begin
            if(errors<5) $display("MISMATCH at %0t: wi=%b ri=%b ref=%b/%b/%h dut=%b/%b/%h",$time,winc,rinc,wfull_r,rempty_r,rdata_r,wfull_d,rempty_d,rdata_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; winc=0; rinc=0; wdata=0;
        repeat(3) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<24;i=i+1) begin @(negedge clk); winc=1; wdata=i; end
        @(negedge clk); winc=0;
        repeat(3) @(negedge clk);
        for(i=0;i<24;i=i+1) begin @(negedge clk); rinc=1; end
        @(negedge clk); rinc=0;
        repeat(3) @(negedge clk);
        for(i=0;i<2000;i=i+1) begin
            @(negedge clk);
            winc=$urandom; rinc=$urandom; wdata=$urandom;
        end
        @(negedge clk); rst_n=0; #1; check;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
