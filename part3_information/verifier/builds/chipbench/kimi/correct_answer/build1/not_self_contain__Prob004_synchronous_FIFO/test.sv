`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg winc;
    reg rinc;
    reg [7:0] wdata;
    wire wfull;
    wire rempty;
    wire [7:0] rdata;
    wire wfull_ref;
    wire wfull_dut;
    wire rempty_ref;
    wire rempty_dut;
    wire [7:0] rdata_ref;
    wire [7:0] rdata_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_ref),
        .rempty(rempty_ref),
        .rdata(rdata_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_dut),
        .rempty(rempty_dut),
        .rdata(rdata_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({wfull_ref, rempty_ref, rdata_ref} !== {wfull_dut, rempty_dut, rdata_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;winc=0;rinc=0;wdata=0;check;tick;rst_n=1;
repeat(6)begin winc=1;rinc=0;wdata=$urandom;tick;end
winc=0;rinc=1;repeat(6)tick;
repeat(700)begin @(negedge clk);winc=$urandom;rinc=$urandom;wdata=$urandom;if($urandom%150==0)rst_n=0;else rst_n=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(
 input wclk,input wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
 input rclk,input renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
 always @(posedge wclk) if(wenc) RAM_MEM[waddr] <= wdata;
 always @(posedge rclk) if(renc) rdata <= RAM_MEM[raddr];
endmodule
