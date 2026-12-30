`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst,
    output logic [31:0] excepttype_i,
    output logic [31:0] cp0_epc_i,
    output logic stallreq_from_if,
    output logic stallreq_from_id,
    output logic stallreq_from_ex,
    output logic stallreq_from_mem
);
    initial begin

        logic [31:0] ex [0:6];
        ex[0] = 32'h0; ex[1] = 32'h1; ex[2] = 32'h8; ex[3] = 32'ha;
        ex[4] = 32'hc; ex[5] = 32'hd; ex[6] = 32'he;
        rst <= 1'b1; excepttype_i <= 0; cp0_epc_i <= 0;
        {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= 4'b0;
        @(posedge clk);
        // every stall-request combination with each exception value, reset on and off
        for (int r = 0; r < 2; r++)
            for (int e = 0; e < 7; e++)
                for (int s = 0; s < 16; s++) begin
                    @(posedge clk);
                    rst <= (r == 0);
                    excepttype_i <= ex[e];
                    cp0_epc_i <= $urandom;
                    {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= s[3:0];
                end
        repeat (600) begin
            @(posedge clk);
            rst <= ($urandom % 10 == 0);
            excepttype_i <= ($urandom % 2) ? 32'h0 : ex[$urandom % 7];
            cp0_epc_i <= $urandom;
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= $urandom;
        end
        @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_new_pc;
        int errortime_new_pc;
        int errors_flush;
        int errortime_flush;
        int errors_stall;
        int errortime_stall;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst;
    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic stallreq_from_if;
    logic stallreq_from_id;
    logic stallreq_from_ex;
    logic stallreq_from_mem;
    logic [31:0] new_pc_ref;
    logic [31:0] new_pc_dut;
    logic flush_ref;
    logic flush_dut;
    logic [5:0] stall_ref;
    logic [5:0] stall_dut;

    wire match_new_pc = (new_pc_ref === (new_pc_ref ^ new_pc_dut ^ new_pc_ref));
    wire match_flush = (flush_ref === (flush_ref ^ flush_dut ^ flush_ref));
    wire match_stall = (stall_ref === (stall_ref ^ stall_dut ^ stall_ref));
    wire tb_match = match_new_pc & match_flush & match_stall;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst,
        .excepttype_i,
        .cp0_epc_i,
        .stallreq_from_if,
        .stallreq_from_id,
        .stallreq_from_ex,
        .stallreq_from_mem );

    RefModule good1 (
        .rst,
        .excepttype_i,
        .cp0_epc_i,
        .stallreq_from_if,
        .stallreq_from_id,
        .stallreq_from_ex,
        .stallreq_from_mem,
        .new_pc(new_pc_ref),
        .flush(flush_ref),
        .stall(stall_ref) );

    TopModule top_module1 (
        .rst,
        .excepttype_i,
        .cp0_epc_i,
        .stallreq_from_if,
        .stallreq_from_id,
        .stallreq_from_ex,
        .stallreq_from_mem,
        .new_pc(new_pc_dut),
        .flush(flush_dut),
        .stall(stall_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_new_pc) begin
            if (stats1.errors_new_pc == 0) stats1.errortime_new_pc = $time;
            stats1.errors_new_pc = stats1.errors_new_pc + 1'b1;
        end
        if (!match_flush) begin
            if (stats1.errors_flush == 0) stats1.errortime_flush = $time;
            stats1.errors_flush = stats1.errors_flush + 1'b1;
        end
        if (!match_stall) begin
            if (stats1.errors_stall == 0) stats1.errortime_stall = $time;
            stats1.errors_stall = stats1.errors_stall + 1'b1;
        end
    end

    final begin
        if (stats1.errors_new_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "new_pc", stats1.errors_new_pc, stats1.errortime_new_pc);
        else $display("Hint: Output '%s' has no mismatches.", "new_pc");
        if (stats1.errors_flush) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flush", stats1.errors_flush, stats1.errortime_flush);
        else $display("Hint: Output '%s' has no mismatches.", "flush");
        if (stats1.errors_stall) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "stall", stats1.errors_stall, stats1.errortime_stall);
        else $display("Hint: Output '%s' has no mismatches.", "stall");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
