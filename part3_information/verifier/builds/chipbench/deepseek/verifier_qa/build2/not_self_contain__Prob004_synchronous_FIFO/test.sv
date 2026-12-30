`timescale 1 ps/1 ps

module TbFifoChannel #(
    parameter WIDTH = 8,
    parameter DEPTH = 16,
    parameter PASS_PARAMS = 0
) (
    input wire clk,
    output [31:0] err_out,
    output [31:0] samp_out
);
    logic rst_n, winc, rinc;
    logic [WIDTH-1:0] wdata;
    logic wfull_r, rempty_r, wfull_d, rempty_d;
    logic [WIDTH-1:0] rdata_r, rdata_d;
    integer errors = 0, samples = 0;

    generate
        if (PASS_PARAMS) begin : g_param
            RefModule #(.WIDTH(WIDTH), .DEPTH(DEPTH)) r(
                .clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
            TopModule #(.WIDTH(WIDTH), .DEPTH(DEPTH)) d(
                .clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));
        end else begin : g_default
            RefModule r(
                .clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
            TopModule d(
                .clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));
        end
    endgenerate

    wire [2*WIDTH+1:0] refv = {wfull_r, rempty_r, rdata_r};
    wire [2*WIDTH+1:0] dutv = {wfull_d, rempty_d, rdata_d};

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    assign err_out = errors;
    assign samp_out = samples;

    integer i;
    initial begin
        rst_n = 0; winc = 0; rinc = 0; wdata = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        for (i = 0; i < DEPTH + 3; i = i + 1) begin
            @(posedge clk); winc <= 1; rinc <= 0; wdata <= i[WIDTH-1:0];
        end
        @(posedge clk); winc <= 1; rinc <= 1;
        @(posedge clk); winc <= 1; rinc <= 0;
        @(posedge clk); winc <= 0; rinc <= 0;
        repeat (3) @(posedge clk);
        for (i = 0; i < DEPTH + 3; i = i + 1) begin
            @(posedge clk); winc <= 0; rinc <= 1;
        end
        @(posedge clk); winc <= 1; rinc <= 1;
        @(posedge clk); winc <= 0; rinc <= 1;
        @(posedge clk); winc <= 0; rinc <= 0;
        repeat (5) @(posedge clk);
        for (i = 0; i < 800; i = i + 1) begin
            @(posedge clk);
            winc <= $urandom;
            rinc <= $urandom;
            wdata <= $urandom;
        end
        @(negedge clk); rst_n = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        for (i = 0; i < 250; i = i + 1) begin
            @(posedge clk);
            winc <= $urandom;
            rinc <= $urandom;
            wdata <= $urandom;
        end
    end
endmodule

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    wire [31:0] e0, e1, e2, s0, s1, s2;

    TbFifoChannel #(.WIDTH(8), .DEPTH(16), .PASS_PARAMS(0)) c0(
        .clk(clk), .err_out(e0), .samp_out(s0));
    TbFifoChannel #(.WIDTH(8), .DEPTH(4), .PASS_PARAMS(1)) c1(
        .clk(clk), .err_out(e1), .samp_out(s1));
    TbFifoChannel #(.WIDTH(8), .DEPTH(32), .PASS_PARAMS(1)) c2(
        .clk(clk), .err_out(e2), .samp_out(s2));

    initial begin
        #25000;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", e0+e1+e2, s0+s1+s2);
endmodule
