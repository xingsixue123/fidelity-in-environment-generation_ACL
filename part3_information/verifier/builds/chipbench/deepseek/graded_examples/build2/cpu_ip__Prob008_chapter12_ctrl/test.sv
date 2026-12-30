`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst,
    output logic [31:0] excepttype_i, cp0_epc_i,
    output logic stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem
);
    integer i;
    initial begin
        rst = 1; excepttype_i = 0; cp0_epc_i = 0;
        stallreq_from_if = 0; stallreq_from_id = 0; stallreq_from_ex = 0; stallreq_from_mem = 0;
        @(posedge clk); @(posedge clk);
        rst <= 0;
        for (i = 0; i < 16; i = i + 1) begin
            @(posedge clk);
            stallreq_from_if <= $urandom;
            stallreq_from_id <= $urandom;
            stallreq_from_ex <= $urandom;
            stallreq_from_mem <= $urandom;
            excepttype_i <= 0;
        end
        for (i = 0; i < 64; i = i + 1) begin
            @(posedge clk);
            case (i % 8)
                0: excepttype_i <= 32'h1;
                1: excepttype_i <= 32'h8;
                2: excepttype_i <= 32'ha;
                3: excepttype_i <= 32'hc;
                4: excepttype_i <= 32'hd;
                5: excepttype_i <= 32'he;
                6: excepttype_i <= 0;
                default: excepttype_i <= $urandom;
            endcase
            cp0_epc_i <= $urandom;
            stallreq_from_if <= $urandom;
            stallreq_from_id <= $urandom;
            stallreq_from_ex <= $urandom;
            stallreq_from_mem <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst;
    logic [31:0] excepttype_i, cp0_epc_i;
    logic stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem;
    logic [31:0] np_r, np_d;
    logic fl_r, fl_d;
    logic [5:0] st_r, st_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
                      .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
                      .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem));
    RefModule r(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
                .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
                .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
                .new_pc(np_r), .flush(fl_r), .stall(st_r));
    TopModule d(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
                .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
                .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
                .new_pc(np_d), .flush(fl_d), .stall(st_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({np_r, fl_r, st_r} !== {np_d, fl_d, st_d}) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
