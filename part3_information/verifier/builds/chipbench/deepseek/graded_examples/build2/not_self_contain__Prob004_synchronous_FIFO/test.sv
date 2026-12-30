`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic winc, rinc,
    output logic [7:0] wdata
);
    integer k;
    initial begin
        rst_n = 0; winc = 0; rinc = 0; wdata = 0;
        repeat (4) @(posedge clk);
        rst_n <= 1;
        // fill
        repeat (20) @(posedge clk) begin winc <= 1; rinc <= 0; wdata <= wdata + 8'h11; end
        @(posedge clk) winc <= 0;
        // drain
        repeat (20) @(posedge clk) rinc <= 1;
        @(posedge clk) rinc <= 0;
        // simultaneous and random
        repeat (3000) @(posedge clk) begin
            winc <= (($urandom % 4) != 0);
            rinc <= (($urandom % 3) != 0);
            wdata <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n, winc, rinc;
    logic [7:0] wdata;
    logic wf_r, wf_d, re_r, re_d;
    logic [7:0] rd_r, rd_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata));
    RefModule r(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                .wfull(wf_r), .rempty(re_r), .rdata(rd_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                .wfull(wf_d), .rempty(re_d), .rdata(rd_d));
    always @(posedge clk or negedge clk) begin #1; samples=samples+1; if ({wf_r,re_r,rd_r} !== {wf_d,re_d,rd_d}) errors=errors+1; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #5000000; $display("TIMEOUT"); $finish; end
endmodule
