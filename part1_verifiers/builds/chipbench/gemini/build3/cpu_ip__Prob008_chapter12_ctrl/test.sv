`timescale 1ps/1ps

module tb;

    logic        rst;
    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic        stallreq_from_if;
    logic        stallreq_from_id;
    logic        stallreq_from_ex;
    logic        stallreq_from_mem;

    wire [31:0] new_pc_ref, new_pc_dut;
    wire        flush_ref,  flush_dut;
    wire [5:0]  stall_ref,  stall_dut;

    RefModule good1 (
        .rst               (rst),
        .excepttype_i      (excepttype_i),
        .cp0_epc_i         (cp0_epc_i),
        .stallreq_from_if  (stallreq_from_if),
        .stallreq_from_id  (stallreq_from_id),
        .stallreq_from_ex  (stallreq_from_ex),
        .stallreq_from_mem (stallreq_from_mem),
        .new_pc            (new_pc_ref),
        .flush             (flush_ref),
        .stall             (stall_ref)
    );

    TopModule top_module1 (
        .rst               (rst),
        .excepttype_i      (excepttype_i),
        .cp0_epc_i         (cp0_epc_i),
        .stallreq_from_if  (stallreq_from_if),
        .stallreq_from_id  (stallreq_from_id),
        .stallreq_from_ex  (stallreq_from_ex),
        .stallreq_from_mem (stallreq_from_mem),
        .new_pc            (new_pc_dut),
        .flush             (flush_dut),
        .stall             (stall_dut)
    );

    int errors = 0;
    int samples = 0;

    wire [38:0] ref_vec = {new_pc_ref, flush_ref, stall_ref};
    wire [38:0] dut_vec = {new_pc_dut, flush_dut, stall_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    logic [31:0] exc_list [0:6];
    integer r, e, s, i, seed;

    task automatic apply_and_check(
        input logic        in_rst,
        input logic [31:0] in_exc,
        input logic [31:0] in_epc,
        input logic [3:0]  stalls
    );
        begin
            rst               = in_rst;
            excepttype_i      = in_exc;
            cp0_epc_i         = in_epc;
            {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = stalls;
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst=%b exc=%h epc=%h stalls=%b | ref=(%h,%b,%b) dut=(%h,%b,%b)",
                             $time, rst, excepttype_i, cp0_epc_i, stalls,
                             new_pc_ref, flush_ref, stall_ref,
                             new_pc_dut, flush_dut, stall_dut);
                errors++;
            end
            #5;
        end
    endtask

    initial begin
        exc_list[0] = 32'h00000000;
        exc_list[1] = 32'h00000001;
        exc_list[2] = 32'h00000008;
        exc_list[3] = 32'h0000000a;
        exc_list[4] = 32'h0000000c;
        exc_list[5] = 32'h0000000d;
        exc_list[6] = 32'h0000000e;

        // Exhaustive over rst x 7 valid exception codes x all 16 stall combinations
        for (r = 0; r < 2; r = r + 1) begin
            for (e = 0; e < 7; e = e + 1) begin
                for (s = 0; s < 16; s = s + 1) begin
                    apply_and_check(r[0], exc_list[e], 32'h1234_5678 ^ (s * 32'h0101_0101), s[3:0]);
                end
            end
        end

        // Extra randomized tests with varied cp0_epc_i
        seed = 32'h9876_5432;
        for (i = 0; i < 200; i = i + 1) begin
            e = ({$random(seed)} % 7);
            apply_and_check((({$random(seed)} % 8) == 0), exc_list[e], $random(seed), $random(seed));
        end

        #1 $finish;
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
