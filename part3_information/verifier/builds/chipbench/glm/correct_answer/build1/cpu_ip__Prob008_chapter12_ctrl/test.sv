`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic rst;
    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic stallreq_from_if;
    logic stallreq_from_id;
    logic stallreq_from_ex;
    logic stallreq_from_mem;
    wire [31:0] ref_new_pc;
    wire [31:0] cand_new_pc;
    wire  ref_flush;
    wire  cand_flush;
    wire [5:0] ref_stall;
    wire [5:0] cand_stall;

    RefModule reference (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(ref_new_pc),
        .flush(ref_flush),
        .stall(ref_stall)
    );

    TopModule candidate (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(cand_new_pc),
        .flush(cand_flush),
        .stall(cand_stall)
    );

    initial rst = 1'b1;
    initial excepttype_i = '0;
    initial cp0_epc_i = '0;
    initial stallreq_from_if = '0;
    initial stallreq_from_id = '0;
    initial stallreq_from_ex = '0;
    initial stallreq_from_mem = '0;

    task automatic randomize_inputs(input integer step);
        begin
            excepttype_i = $urandom % (2 ** (31 + 1));
            cp0_epc_i = $urandom % (2 ** (31 + 1));
            stallreq_from_if = $urandom & 1;
            stallreq_from_id = $urandom & 1;
            stallreq_from_ex = $urandom & 1;
            stallreq_from_mem = $urandom & 1;
        end
    endtask


    initial begin
        #49;
        samples = samples + 1;
        if (ref_new_pc !== cand_new_pc || ref_flush !== cand_flush || ref_stall !== cand_stall) errors = errors + 1;
        #1;
        rst = 1'b0;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            #10;
            #1;
            randomize_inputs(cycle);
            if (cycle % 97 == 96) rst = 1'b1;
            if (cycle % 97 == 0 && cycle != 0) rst = 1'b0;
            #8;
            samples = samples + 1;
            if (ref_new_pc !== cand_new_pc || ref_flush !== cand_flush || ref_stall !== cand_stall) errors = errors + 1;
        end
        #20;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
